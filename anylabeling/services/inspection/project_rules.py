"""Inspector checks for project-specific quantities, corners and containment."""

from collections.abc import Mapping

from .group_rules import (
    group_issue,
    groups,
    is_valid_group_id,
    members_by_label,
)
from .pair_geometry import candidate_pairs, rectangles, smaller_coverage
from .pair_rules import pair_issue
from .rules import BranchEvidence, CheckOutcome


def constraints(rows):
    """Validate quantity rows and yield their labels, scopes and bounds."""
    if not isinstance(rows, (list, tuple)):
        raise ValueError("counts 须为数量约束行列表")
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, Mapping) or row.keys() - {
            "label",
            "scope",
            "min",
            "max",
        }:
            raise ValueError(
                f"counts 第 {index} 行须包含类别、范围和数量上下限"
            )
        label, scope = row.get("label"), row.get("scope", "image")
        if (
            not isinstance(label, str)
            or not label.strip()
            or scope not in ("image", "group")
        ):
            raise ValueError(f"counts 第 {index} 行须指定有效类别和检查范围")
        bounds = {
            name: row[name]
            for name in ("min", "max")
            if row.get(name) is not None
        }
        if not bounds or any(
            type(value) is not int or value < 0 for value in bounds.values()
        ):
            raise ValueError(
                f"counts 第 {index} 行须设置至少一个非负整数上下限"
            )
        if len(bounds) == 2 and bounds["min"] > bounds["max"]:
            raise ValueError(f"counts 第 {index} 行的下限不能高于上限")
        yield label, scope, bounds


def _quantity_issue(
    reason, group_id, members, *, kind, severity, count, bounds
):
    evidence = BranchEvidence(
        kind, severity, (("count", count),), tuple(bounds.items())
    )
    return group_issue(
        reason, group_id, members, severity=severity, branches=(evidence,)
    )


def count_constraint(annotation, params):
    """Check inclusive limits for a configured label per image or group."""
    if type(params["warn_only"]) is not bool:
        raise ValueError("warn_only 须为布尔值")
    checks = list(constraints(params["counts"]))
    scopes = {scope for _, scope, _ in checks}
    buckets = {}
    if "image" in scopes:
        buckets["image"] = {None: list(annotation.objects())}
    if "group" in scopes:
        buckets["group"] = groups(annotation)
    skipped_groups = "group" in buckets and not buckets["group"]
    note = "图中没有合法分组，按组数量约束未核对" if skipped_groups else None
    if not any(buckets.values()):
        return CheckOutcome(inapplicable_reason=note)
    indexes = {
        scope: {
            group_id: members_by_label(members)
            for group_id, members in records.items()
        }
        for scope, records in buckets.items()
    }
    severity = "yellow" if params["warn_only"] else "red"
    issues = []
    for label, scope, bounds in checks:
        lower, upper = bounds.get("min", 0), bounds.get("max", float("inf"))
        for group_id, by_label in indexes[scope].items():
            matching = by_label.get(label, ())
            count = len(matching)
            if lower <= count <= upper:
                continue
            where = "整图" if group_id is None else f"分组 {group_id}"
            limit = (
                f"少于下限 {lower}" if count < lower else f"超过上限 {upper}"
            )
            related = matching or (
                buckets[scope][group_id] if group_id is not None else ()
            )
            issues.append(
                _quantity_issue(
                    f"{where}的 {label} 有 {count} 个，{limit}",
                    group_id,
                    related,
                    kind="count_constraint",
                    severity=severity,
                    count=count,
                    bounds=bounds,
                )
            )
    return CheckOutcome(tuple(issues), note=note)


def pen_containment(annotation, params, *, involving=None):
    """Report containing pairs of valid rectangles of the selected label."""
    label, threshold = params["label"], params["containment"]
    if not isinstance(label, str) or not label.strip():
        raise ValueError("label 须为非空类别名")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise ValueError("containment 须为 0 到 1 的数值")
    boxes = list(rectangles(annotation, labels={label}))
    if len(boxes) < 2:
        return CheckOutcome(
            inapplicable_reason=f"图中不足两个有效的 {label} 矩形"
        )
    issues = []
    for first, second in candidate_pairs(boxes, involving=involving):
        coverage = smaller_coverage(first, second)
        if coverage > 0 and coverage >= threshold:
            evidence = BranchEvidence(
                "pen_containment",
                "yellow",
                (("smaller_coverage", coverage),),
                (("containment", threshold),),
            )
            issues.append(pair_issue(first, second, (evidence,)))
    return CheckOutcome(tuple(issues))


def _labels(name, value):
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(label, str) or not label.strip() for label in value
    ):
        raise ValueError(f"{name} 须为非空类别名的列表")
    return tuple(dict.fromkeys(value))


def _occlusion_exceptions(params):
    value = params["exceptions"]
    if type(params["allow_occlusion_exception"]) is not bool:
        raise ValueError("allow_occlusion_exception 须为布尔值")
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str)
        or not key.strip()
        or not isinstance(flag, str)
        or not flag.strip()
        for key, flag in value.items()
    ):
        raise ValueError("exceptions 须将角点类别映射到属性或标志名")
    return value if params["allow_occlusion_exception"] else {}


def _has_mark(members, name):
    for _, shape in members:
        for field in ("attributes", "flags"):
            values = shape.get(field)
            if isinstance(values, dict) and values.get(name) is True:
                return True
    return False


def _corner_checks(group_id, members, owners, corners, exceptions):
    by_label = members_by_label(members)
    issues, notes = [], []
    if owners and not any(label in by_label for label in owners):
        issues.append(
            _quantity_issue(
                f"分组 {group_id} 缺少主体（{'、'.join(owners)}）",
                group_id,
                members,
                kind="owner_missing",
                severity="red",
                count=0,
                bounds={"min": 1},
            )
        )
    for label in corners:
        matching = by_label.get(label, ())
        count = len(matching)
        if count == 1:
            continue
        exception = exceptions.get(label)
        if count == 0 and exception and _has_mark(members, exception):
            notes.append(
                f"分组 {group_id} 缺少 {label}，已按 {exception} 遮挡例外计入覆盖"
            )
            continue
        kind = "corner_duplicate" if count else "corner_missing"
        problem = (
            f"重复标注 {label}（{count} 个）" if count else f"缺少角点 {label}"
        )
        issues.append(
            _quantity_issue(
                f"分组 {group_id} {problem}",
                group_id,
                matching or members,
                kind=kind,
                severity="red",
                count=count,
                bounds={"expected": 1},
            )
        )
    return issues, notes


def corner_completeness(annotation, params):
    """Check each relevant group for its owner and each declared corner."""
    owners = _labels("owner_labels", params["owner_labels"])
    corners = _labels("corner_labels", params["corner_labels"])
    exceptions = _occlusion_exceptions(params)
    labels = owners + corners
    issues, notes = [], []
    checked = False
    for group_id, members in groups(annotation).items():
        relevant = [item for item in members if item[1].get("label") in labels]
        if not relevant:
            continue
        checked = True
        problems, coverage = _corner_checks(
            group_id, relevant, owners, corners, exceptions
        )
        issues.extend(problems)
        notes.extend(coverage)
    if not checked:
        return CheckOutcome(
            inapplicable_reason="图中没有包含配置主体或角点的合法分组"
        )
    ungrouped = sum(
        shape.get("label") in labels
        and not is_valid_group_id(shape.get("group_id"))
        for _, shape in annotation.objects()
    )
    if ungrouped:
        notes.append(f"{ungrouped} 个主体或角点没有合法分组号，未核对")
    return CheckOutcome(tuple(issues), note="\n".join(notes) or None)
