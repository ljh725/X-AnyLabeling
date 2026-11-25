"""Inspector rules for duplicate rectangles and incompatible labels."""

import math
from collections import Counter
from collections.abc import Mapping
from operator import ge, le

from .pair_geometry import (
    candidate_pairs,
    edge_delta,
    overlap,
    pair_metrics,
    rectangles,
    smaller_coverage,
    top_alignment_metrics,
)
from .rules import BranchEvidence, CheckOutcome, Issue

SEVERITY_ORDER = {"hint": 0, "yellow": 1, "red": 2}
NEAR_CONDITIONS = (
    ("red", (("iou", "red_iou", ge), ("area_ratio", "red_area_ratio", ge))),
    (
        "red",
        (
            ("smaller_coverage", "red_containment", ge),
            ("center_distance", "red_center", le),
            ("area_ratio", "red_area_ratio", ge),
        ),
    ),
    (
        "yellow",
        (("iou", "yellow_iou", ge), ("area_ratio", "yellow_area_ratio", ge)),
    ),
    (
        "yellow",
        (
            ("smaller_coverage", "yellow_containment", ge),
            ("center_distance", "yellow_center", le),
            ("area_ratio", "yellow_area_ratio", ge),
        ),
    ),
    (
        "yellow",
        (
            ("center_distance", "yellow_center", le),
            ("area_ratio", "yellow_area_ratio", ge),
            ("aspect_ratio", "yellow_aspect_ratio", ge),
            ("edge_delta", "yellow_edge_delta", le),
        ),
    ),
)
_FORMAL_BRANCHES = ("exact_coordinates", "mutex_conflict")
_RELATION_FIELDS = (("smaller_coverage", "min_overlap"),)
_TOP_ALIGNMENT = "top_aligned_downward"
_TOP_ALIGNMENT_CONDITIONS = (
    ("top_delta_ratio", "max_top_delta_ratio", le),
    (
        "horizontal_center_offset_ratio",
        "max_horizontal_center_offset_ratio",
        le,
    ),
    ("smaller_box_width_coverage", "min_smaller_box_width_coverage", ge),
    ("larger_box_width_ratio", "min_larger_box_width_ratio", ge),
    ("larger_box_width_ratio", "max_larger_box_width_ratio", le),
    ("larger_box_height_ratio", "min_larger_box_height_ratio", ge),
    ("bottom_extension_ratio", "min_bottom_extension_ratio", ge),
)


def normalize_mutex_pairs(value):
    """Validate and deduplicate the shared unordered label pairs."""
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValueError("mutex_pairs 必须为类别对列表")
    pairs = set()
    for row in value:
        if (
            not isinstance(row, (list, tuple))
            or len(row) != 2
            or not all(
                isinstance(label, str) and label.strip() for label in row
            )
            or row[0] == row[1]
        ):
            raise ValueError("mutex_pairs 的每一行须包含两个不同的非空类别")
        pairs.add(tuple(sorted(row)))
    return tuple(sorted(pairs))


def _number(name, value, maximum=math.inf):
    if (
        type(value) not in (int, float)
        or not 0 <= value <= maximum
        or value == math.inf
    ):
        raise ValueError(f"{name} 的数值超出有效范围")
    return value


def _resolve_thresholds(spec, choice):
    presets = spec["presets"]
    if isinstance(choice, str) and choice in presets:
        return presets[choice].copy()
    if not isinstance(choice, Mapping):
        raise ValueError("thresholds 须指定已声明的预置或逐项覆盖")
    overrides = dict(choice)
    preset = overrides.pop("preset", spec["default"])
    if not isinstance(preset, str) or preset not in presets:
        raise ValueError(f"未知重框阈值预置 {preset!r}")
    thresholds = presets[preset].copy()
    unknown = overrides.keys() - thresholds.keys()
    if unknown:
        raise ValueError(f"未知重框阈值 {', '.join(sorted(unknown))}")
    thresholds.update(
        {name: _number(name, value, 1) for name, value in overrides.items()}
    )
    return thresholds


def _resolve_branches(defaults, selected):
    branches = {row["name"]: dict(row) for row in defaults}
    for row in selected:
        name = row["name"]
        if name not in branches:
            raise ValueError(f"未知重框分支 {name!r}")
        branches[name].update(row)
    for name, config in branches.items():
        if config["severity"] not in SEVERITY_ORDER:
            raise ValueError(f"{name} 的严重度无效")
        if type(config["enabled"]) is not bool:
            raise ValueError(f"{name} 的 enabled 必须为布尔值")
    _number("nested.containment", branches["nested"]["containment"], 1)
    return branches


def prepare_duplicate_params(params, declarations):
    """Resolve declared thresholds and branch settings before scanning."""
    params["thresholds"] = _resolve_thresholds(
        declarations["thresholds"], params["thresholds"]
    )
    params["branches"] = _resolve_branches(
        declarations["branches"]["default"], params["branches"]
    )
    for name in ("compare_scope", "geometry_mode"):
        if params[name] not in declarations[name]["values"]:
            raise ValueError(f"{name} 的取值无效")
    if (
        params["branches"][_TOP_ALIGNMENT]["enabled"]
        and params["geometry_mode"] != "provisional"
    ):
        raise ValueError(
            "top_aligned_downward 仅可在 provisional 校准模式下启用"
        )
    for _, name, _ in _TOP_ALIGNMENT_CONDITIONS:
        _number(name, params[name], declarations[name].get("max", math.inf))
    if (
        params["min_larger_box_width_ratio"]
        > params["max_larger_box_width_ratio"]
    ):
        raise ValueError(
            "min_larger_box_width_ratio 不得大于 max_larger_box_width_ratio"
        )
    _number("edge_tolerance_px", params["edge_tolerance_px"])
    if type(params["max_pairs"]) is not int or params["max_pairs"] < 1:
        raise ValueError("max_pairs 必须为正整数")


def pair_kind(first, second, scope, relations):
    """Identify a same-label or configured mutex pair allowed by the scope."""
    a, b = first.ref.label, second.ref.label
    if a == b:
        return "same" if scope != "mutex_pairs" else None
    if scope != "same_label" and tuple(sorted((a, b))) in relations:
        return "mutex"
    return None


def _has_selected_pair(boxes, scope, relations):
    labels = Counter(box.ref.label for box in boxes)
    return (
        scope != "mutex_pairs" and any(count > 1 for count in labels.values())
    ) or (
        scope != "same_label"
        and any(a in labels and b in labels for a, b in relations)
    )


def _active_branches(params, mode):
    return {
        name: branch
        for name, branch in params["branches"].items()
        if branch["enabled"]
        and (mode == "provisional" or name in _FORMAL_BRANCHES)
    }


def _evidence(name, severity, metrics, thresholds, fields):
    return BranchEvidence(
        name,
        severity,
        tuple(
            (metric, metrics[metric])
            for metric in dict.fromkeys(metric for metric, _ in fields)
        ),
        tuple((threshold, thresholds[threshold]) for _, threshold in fields),
    )


def _near_evidence(metrics, thresholds, severity):
    matches = {}
    for level, condition in NEAR_CONDITIONS:
        if all(
            compare(metrics[metric], thresholds[cut])
            for metric, cut, compare in condition
        ):
            matches.setdefault(level, {}).update(
                {(metric, cut): None for metric, cut, _ in condition}
            )
    if not matches:
        return None
    level = "red" if "red" in matches else "yellow"
    return _evidence(
        "near_overlap",
        "red" if level == "red" else severity,
        metrics,
        thresholds,
        matches[level],
    )


def _top_alignment_evidence(first, second, params, severity):
    if first.area == second.area or not all(overlap(first, second)):
        return None
    metrics = top_alignment_metrics(first, second)
    if metrics["bottom_extension_ratio"] > 0 and all(
        compare(metrics[metric], params[cut])
        for metric, cut, compare in _TOP_ALIGNMENT_CONDITIONS
    ):
        return _evidence(
            _TOP_ALIGNMENT,
            severity,
            metrics,
            params,
            tuple(
                (metric, cut) for metric, cut, _ in _TOP_ALIGNMENT_CONDITIONS
            ),
        )
    return None


def duplicate_evidence(
    first, second, params, kind, *, mode=None, metrics=None
):
    """Return all enabled duplicate conditions matched by one eligible pair."""
    if kind is None:
        return ()
    active = _active_branches(params, mode or params["geometry_mode"])
    exact = "exact_coordinates" if kind == "same" else "mutex_conflict"
    evidence = []
    if exact in active:
        distance = (
            edge_delta(first, second)
            if metrics is None
            else metrics["edge_delta_px"]
        )
        if distance <= params["edge_tolerance_px"]:
            evidence.append(
                _evidence(
                    exact,
                    active[exact]["severity"],
                    {"edge_delta_px": distance},
                    params,
                    (("edge_delta_px", "edge_tolerance_px"),),
                )
            )
    if kind == "same" and _TOP_ALIGNMENT in active:
        downward = _top_alignment_evidence(
            first, second, params, active[_TOP_ALIGNMENT]["severity"]
        )
        if downward:
            evidence.append(downward)
    if "near_overlap" not in active and "nested" not in active:
        return tuple(evidence)
    if metrics is None:
        metrics = pair_metrics(first, second)
    if metrics["smaller_coverage"] <= 0:
        return tuple(evidence)
    if "near_overlap" in active:
        near = _near_evidence(
            metrics, params["thresholds"], active["near_overlap"]["severity"]
        )
        if near:
            evidence.append(near)
    if (
        "nested" in active
        and metrics["smaller_coverage"] >= active["nested"]["containment"]
    ):
        branch = active["nested"]
        evidence.append(
            _evidence(
                "nested",
                branch["severity"],
                metrics,
                branch,
                (("smaller_coverage", "containment"),),
            )
        )
    return tuple(evidence)


def relation_evidence(coverage, params):
    """Return the evidence for a configured mutex pair with enough overlap."""
    if coverage > 0 and coverage >= _number(
        "min_overlap", params["min_overlap"], 1
    ):
        return (
            _evidence(
                "mutex_overlap",
                "yellow",
                {"smaller_coverage": coverage},
                params,
                _RELATION_FIELDS,
            ),
        )
    return ()


def pair_issue(first, second, evidence):
    """Build one review issue with evidence and both rectangle references."""
    refs = tuple(
        sorted((first.ref, second.ref), key=lambda ref: ref.shape_index)
    )
    descriptions = {
        "exact_coordinates": "同类矩形四边坐标相同或在容差内",
        "mutex_conflict": "互斥类别矩形四边坐标相同或在容差内",
        "near_overlap": "矩形近重合",
        "nested": "小框几乎被大框包含",
        _TOP_ALIGNMENT: "同类框顶边接近，其中一个明显向下延伸",
        "mutex_overlap": "互斥类别的矩形重叠达到阈值",
        "pen_containment": "小框被同类矩形覆盖达到阈值",
    }
    reason = f"{refs[0].label} / {refs[1].label} " + "，".join(
        descriptions[item.name] for item in evidence
    )
    severity = max(
        (item.severity for item in evidence), key=SEVERITY_ORDER.__getitem__
    )
    return Issue(
        reason, related_shapes=refs, severity=severity, branches=evidence
    )


def duplicate_boxes(annotation, params, *, involving=None):
    """Check each eligible pair once and merge evidence on the pair."""
    scope = params["compare_scope"]
    relations = set(params["mutex_pairs"])
    if scope == "mutex_pairs" and not relations:
        return CheckOutcome(
            not_executed_reason="缺少互斥类别对配置（mutex_pairs）"
        )
    if not _active_branches(params, params["geometry_mode"]):
        return CheckOutcome(not_executed_reason="当前模式下没有启用的重框分支")
    boxes = list(rectangles(annotation))
    if len(boxes) < 2:
        return CheckOutcome(inapplicable_reason="图中不足两个可比较的矩形")
    if not _has_selected_pair(boxes, scope, relations):
        return CheckOutcome(inapplicable_reason="图中没有符合比较范围的矩形对")
    issues = []
    for first, second in candidate_pairs(
        boxes, params["edge_tolerance_px"], involving=involving
    ):
        kind = pair_kind(first, second, scope, relations)
        evidence = duplicate_evidence(first, second, params, kind)
        if evidence:
            if len(issues) == params["max_pairs"]:
                return CheckOutcome(
                    tuple(issues), note="命中数量超过上限，已截断该图的结果"
                )
            issues.append(pair_issue(first, second, evidence))
    return CheckOutcome(tuple(issues))


def category_relation(annotation, params, *, involving=None):
    """Check smaller-box coverage for the same configured mutex pairs."""
    relations = set(params["mutex_pairs"])
    boxes = list(rectangles(annotation))
    if not _has_selected_pair(boxes, "mutex_pairs", relations):
        return CheckOutcome(
            inapplicable_reason="图中没有配置为互斥类别的矩形对"
        )
    issues = []
    for first, second in candidate_pairs(boxes, involving=involving):
        if pair_kind(first, second, "mutex_pairs", relations) is None:
            continue
        coverage = smaller_coverage(first, second)
        evidence = relation_evidence(coverage, params)
        if evidence:
            issues.append(pair_issue(first, second, evidence))
    return CheckOutcome(tuple(issues))


def calibration_cut_points(duplicate, relation):
    """Describe the thresholds associated with each reported metric."""
    result = {
        "edge_delta_px": {"edge_tolerance_px": duplicate["edge_tolerance_px"]},
        "smaller_coverage": {
            "nested_containment": duplicate["branches"]["nested"][
                "containment"
            ],
            "min_overlap": relation["min_overlap"],
        },
    }
    for _, condition in NEAR_CONDITIONS:
        for name, threshold, _ in condition:
            result.setdefault(name, {})[threshold] = duplicate["thresholds"][
                threshold
            ]
    for name, threshold, _ in _TOP_ALIGNMENT_CONDITIONS:
        result.setdefault(name, {})[threshold] = duplicate[threshold]
    return result
