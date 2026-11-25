import json

import pytest

from anylabeling.services.inspection.engine import (
    Annotation,
    RuleCatalog,
    RuleEngine,
    RuleStatus,
)
from anylabeling.services.inspection.scan import ScanSession


@pytest.fixture(scope="module")
def catalog():
    return RuleCatalog.load()


def rectangle(label, box, identity=None, four_points=False):
    left, top, right, bottom = box
    points = [[right, bottom], [left, top]]
    if four_points:
        points = [[right, top], [left, bottom], [left, top], [right, bottom]]
    return {
        "label": label,
        "shape_type": "rectangle",
        "points": points,
        "xanylabeling_shape_id": identity,
    }


def results(catalog, shapes, *, settings=None, shared=None):
    if settings is None:
        settings = {"duplicate_boxes": {}}
    options = {} if shared is None else {"shared_settings": shared}
    engine = RuleEngine(catalog, settings, **options)
    return {
        item.rule_id: item for item in engine.evaluate(Annotation({"shapes": shapes}))
    }


@pytest.mark.parametrize(("offset", "status"), [
    (0, RuleStatus.HIT),
    (2, RuleStatus.HIT),
    (2.01, RuleStatus.PASS),
])
def test_exact_edges_normalize_points_and_use_pixel_tolerance(catalog, offset, status):
    shapes = [
        rectangle("student", (20, 0, 120, 90), "first", four_points=True),
        rectangle("student", (20 - offset, 0, 120, 90), "second"),
    ]
    result = results(catalog, shapes)["duplicate_boxes"]
    assert result.status is status
    if status is RuleStatus.HIT:
        issue, = result.issues
        assert result.severity == issue.severity == "red"
        assert [ref.shape_id for ref in issue.related_shapes] == ["first", "second"]
        evidence, = issue.branches
        assert evidence.name == "exact_coordinates"
        assert dict(evidence.metrics)["edge_delta_px"] == pytest.approx(offset)
        assert dict(evidence.thresholds)["edge_tolerance_px"] == 2


def test_exact_edges_can_match_small_boxes_without_intersection(catalog):
    shapes = [
        rectangle("student", (0, 0, 1, 1)),
        rectangle("student", (2, 0, 3, 1)),
    ]
    assert results(catalog, shapes)["duplicate_boxes"].status is RuleStatus.HIT


def test_one_unordered_mutex_configuration_drives_both_rules(catalog):
    shapes = [
        rectangle("listening", (0, 0, 100, 100), "listening"),
        rectangle("turning", (1, 2, 101, 102), "turning"),
    ]
    settings = {"duplicate_boxes": {}, "category_relation": {}}
    unconfigured = results(catalog, shapes, settings=settings)
    assert unconfigured["duplicate_boxes"].status is RuleStatus.NOT_APPLICABLE
    assert unconfigured["category_relation"].status is RuleStatus.NOT_EXECUTED
    assert "mutex_pairs" in unconfigured["category_relation"].reason
    configured = results(catalog, shapes, settings=settings, shared={
        "mutex_pairs": [["turning", "listening"], ["listening", "turning"]],
    })
    duplicate, = configured["duplicate_boxes"].issues
    assert duplicate.severity == "red"
    assert [branch.name for branch in duplicate.branches] == ["mutex_conflict"]
    relation, = configured["category_relation"].issues
    assert relation.severity == "yellow"
    assert [ref.shape_id for ref in relation.related_shapes] == ["listening", "turning"]


def test_shared_mutex_setting_rejects_rule_specific_copy(catalog):
    with pytest.raises(ValueError, match="mutex_pairs"):
        RuleEngine(catalog, {"duplicate_boxes": {"mutex_pairs": [["a", "b"]]}})


@pytest.mark.parametrize(("scope", "label_pairs"), [
    ("same_label", [("a", "a")]),
    ("mutex_pairs", [("a", "b"), ("a", "b")]),
    ("same_and_mutex", [("a", "a"), ("a", "b"), ("a", "b")]),
])
def test_comparison_scope_selects_only_authorized_pairs(catalog, scope, label_pairs):
    shapes = [rectangle(label, (0, 0, 100, 100)) for label in ("a", "a", "b", "c")]
    output = results(
        catalog, shapes, settings={"duplicate_boxes": {"compare_scope": scope}},
        shared={"mutex_pairs": [["b", "a"]]},
    )["duplicate_boxes"]
    assert [tuple(ref.label for ref in issue.related_shapes)
            for issue in output.issues] == label_pairs


def test_mutex_only_without_config_is_not_executed(catalog):
    result = results(
        catalog, [rectangle("a", (0, 0, 100, 100)), rectangle("b", (0, 0, 100, 100))],
        settings={"duplicate_boxes": {"compare_scope": "mutex_pairs"}},
    )["duplicate_boxes"]
    assert result.status is RuleStatus.NOT_EXECUTED
    assert "mutex_pairs" in result.reason


@pytest.mark.parametrize(("shift", "status"), [
    (80, RuleStatus.HIT),
    (81, RuleStatus.PASS),
    (100, RuleStatus.PASS),
])
def test_category_relation_uses_coverage_cutpoint(catalog, shift, status):
    shapes = [
        rectangle("a", (0, 0, 100, 100)),
        rectangle("b", (shift, 0, 100 + shift, 100)),
    ]
    result = results(
        catalog, shapes, settings={"category_relation": {}},
        shared={"mutex_pairs": [["a", "b"]]},
    )["category_relation"]
    assert result.status is status
    if status is RuleStatus.HIT:
        evidence, = result.issues[0].branches
        assert dict(evidence.metrics)["smaller_coverage"] == pytest.approx(0.2)
        assert dict(evidence.thresholds)["min_overlap"] == 0.2


@pytest.mark.parametrize(("second_box", "branches", "severity"), [
    ((7, 0, 107, 100), {"near_overlap"}, "yellow"),
    ((10, 10, 60, 60), {"nested"}, "yellow"),
    ((1, 1, 99, 99), {"exact_coordinates", "near_overlap", "nested"}, "red"),
])
def test_medium_branches_merge_evidence_and_take_highest_severity(
    catalog, second_box, branches, severity,
):
    shapes = [rectangle("a", (0, 0, 100, 100)), rectangle("a", second_box)]
    result = results(
        catalog, shapes, settings={"duplicate_boxes": {"geometry_mode": "provisional"}}
    )["duplicate_boxes"]
    assert result.status is RuleStatus.HIT
    issue, = result.issues
    assert issue.severity == result.severity == severity
    assert {branch.name for branch in issue.branches} == branches
    assert all(branch.metrics and branch.thresholds for branch in issue.branches)
    assert "top_aligned_downward" not in branches


def test_formal_mode_keeps_uncalibrated_overlap_out_of_results(catalog):
    shapes = [
        rectangle("a", (0, 0, 100, 130)),
        rectangle("a", (5, 0, 94, 80)),
    ]
    assert results(catalog, shapes)["duplicate_boxes"].status is RuleStatus.PASS
    trial = results(catalog, shapes, settings={
        "duplicate_boxes": {"geometry_mode": "provisional"},
    })["duplicate_boxes"]
    assert [branch.name for branch in trial.issues[0].branches] == ["nested"]


def test_provisional_run_applies_preset_overrides(catalog):
    shapes = [
        rectangle("a", (0, 0, 100, 100)),
        rectangle("a", (7, 0, 107, 100)),
    ]
    result = results(catalog, shapes, settings={"duplicate_boxes": {
        "geometry_mode": "provisional",
        "thresholds": {
            "preset": "medium", "yellow_iou": 0.94, "red_iou": 0.99,
            "yellow_center": 0.0, "red_center": 0.0,
        },
    }})["duplicate_boxes"]
    assert result.status is RuleStatus.PASS


def test_formal_top_alignment_requires_explicit_opt_in(catalog):
    # Classroom calibration pair 20250923_145501__000066, translated and rounded.
    shapes = [
        rectangle("listening", (0, 0, 220.872, 279.531)),
        rectangle("listening", (25.231, 0.225, 201.060, 142.854)),
    ]
    assert results(catalog, shapes)["duplicate_boxes"].status is RuleStatus.PASS

    settings = top_alignment_settings(
        geometry_mode="formal", max_horizontal_center_offset_ratio=0.05
    )
    for order in (shapes, shapes[::-1]):
        result = results(catalog, order, settings=settings)["duplicate_boxes"]
        match, = result.issues
        assert match.severity == "red"
        assert [item.name for item in match.branches] == ["top_aligned_downward"]

    # The other legacy candidate had ambiguous ownership and wider horizontal offset.
    ambiguous = [
        rectangle("listening", (0, 0, 169.943, 208.627)),
        rectangle("listening", (35.786, 0.031, 167.391, 114.247)),
    ]
    result = results(catalog, ambiguous, settings=settings)["duplicate_boxes"]
    assert result.status is RuleStatus.PASS


def top_alignment_settings(*, only=False, **overrides):
    branches = [{"name": "top_aligned_downward", "enabled": True}]
    if only:
        branches += [
            {"name": name, "enabled": False}
            for name in ("exact_coordinates", "mutex_conflict", "near_overlap", "nested")
        ]
    return {"duplicate_boxes": {
        "geometry_mode": "provisional", "branches": branches, **overrides,
    }}


def test_top_alignment_trial_adds_red_evidence_to_one_same_label_issue(catalog):
    small = rectangle("student", (5, 0, 95, 100), "small", four_points=True)
    large = rectangle("student", (0, 0, 100, 190), "large")
    for shapes in ([small, large], [large, small]):
        outcome = results(catalog, shapes, settings=top_alignment_settings())
        issue, = outcome["duplicate_boxes"].issues
        assert issue.severity == "red"
        assert {ref.shape_id for ref in issue.related_shapes} == {"small", "large"}
        branches = {branch.name: branch for branch in issue.branches}
        assert set(branches) == {"nested", "top_aligned_downward"}
        top = branches["top_aligned_downward"]
        assert "向下延伸" in issue.reason
        assert dict(top.metrics)["top_delta_ratio"] == 0
        assert dict(top.metrics)["bottom_extension_ratio"] == pytest.approx(0.90)
        assert dict(top.thresholds)["min_larger_box_height_ratio"] == 1.80


@pytest.mark.parametrize(("larger", "expected"), [
    ((0, 10, 100, 190), RuleStatus.HIT),  # At the top and height cut points.
    ((0, 10.01, 100, 190), RuleStatus.PASS),
    ((16, 0, 116, 190), RuleStatus.PASS),  # Centers too far apart.
    ((21, 0, 101, 190), RuleStatus.PASS),  # Horizontal coverage below 80%.
    ((-31, 0, 131, 190), RuleStatus.PASS),  # Width ratio above 1.60.
    ((0, 0, 100, 179), RuleStatus.PASS),  # Height ratio below 1.80.
    ((0, -150, 100, 100), RuleStatus.PASS),  # Extends upward.
])
def test_top_alignment_trial_uses_legacy_inclusive_limits(
    catalog, larger, expected,
):
    shapes = [
        rectangle("student", (0, 0, 100, 100)),
        rectangle("student", larger),
    ]
    output = results(catalog, shapes, settings=top_alignment_settings(only=True))
    assert output["duplicate_boxes"].status is expected


def test_top_alignment_respects_project_overrides_and_never_applies_to_mutex(catalog):
    small = rectangle("listening", (0, 0, 100, 100))
    large = rectangle("listening", (0, 0, 100, 190))
    settings = top_alignment_settings(only=True, min_bottom_extension_ratio=1.0)
    assert results(catalog, [small, large], settings=settings)["duplicate_boxes"].status is RuleStatus.PASS
    mutex = results(
        catalog, [small, large | {"label": "turning"}],
        settings=top_alignment_settings(only=True),
        shared={"mutex_pairs": [["listening", "turning"]]},
    )
    assert mutex["duplicate_boxes"].status is RuleStatus.PASS
    assert not mutex["duplicate_boxes"].issues


@pytest.mark.parametrize(("overrides", "field"), [
    ({"max_top_delta_ratio": float("nan")}, "max_top_delta_ratio"),
    ({"min_smaller_box_width_coverage": 1.1}, "min_smaller_box_width_coverage"),
    ({"min_larger_box_width_ratio": 2.0}, "min_larger_box_width_ratio"),
])
def test_top_alignment_rejects_invalid_cut_points(catalog, overrides, field):
    with pytest.raises(ValueError, match=field):
        RuleEngine(catalog, top_alignment_settings(**overrides))


def test_project_yaml_accepts_trial_cut_points_without_changing_formal_default(catalog):
    from anylabeling.services.inspection.configuration import RuleConfiguration

    text = """schema_version: 1
rules:
  duplicate_boxes:
    geometry_mode: provisional
    min_bottom_extension_ratio: 0.9
    branches: [{name: top_aligned_downward, enabled: true}]
"""
    rule_config = RuleConfiguration.from_yaml(catalog, text)
    assert RuleConfiguration.from_yaml(catalog, rule_config.to_yaml()) == rule_config
    default = RuleConfiguration.defaults(catalog)
    assert default.rules["duplicate_boxes"]["geometry_mode"] == "formal"
    branch = next(
        row for row in default.rules["duplicate_boxes"]["branches"]
        if row["name"] == "top_aligned_downward"
    )
    assert branch["enabled"] is False


def test_legal_cross_label_containment_is_not_a_conflict(catalog):
    shapes = [
        rectangle("person", (0, 0, 100, 170)),
        rectangle("face", (35, 10, 60, 50)),
    ]
    output = results(catalog, shapes, settings={
        "duplicate_boxes": {"geometry_mode": "provisional"}, "category_relation": {},
    }, shared={"mutex_pairs": [["listening", "turning"]]})
    assert output["duplicate_boxes"].status is RuleStatus.NOT_APPLICABLE
    assert output["category_relation"].status is RuleStatus.NOT_APPLICABLE
    assert not output["duplicate_boxes"].issues and not output["category_relation"].issues


def test_ordinary_occlusion_geometry_is_not_a_duplicate(catalog):
    # Synthetic analogue of two overlapping student rectangles.
    shapes = [
        rectangle("listening", (0, 0, 100, 170)),
        rectangle("listening", (63, 23, 163, 193)),
    ]
    result = results(
        catalog, shapes, settings=top_alignment_settings()
    )["duplicate_boxes"]
    assert result.status is RuleStatus.PASS
    assert not result.issues


@pytest.mark.parametrize(("first", "second"), [
    ((0, 0, 132.494, 149.935), (3.561, 44.130, 131.056, 229.712)),
    ((0, 0, 91.107, 99.498), (0.308, 34.449, 96.719, 140.051)),
], ids=["145501__000028", "152647__000147"])
@pytest.mark.parametrize("mode", ["formal", "provisional"])
def test_verified_classroom_occlusion_is_not_a_duplicate(
    catalog, first, second, mode,
):
    # Relative rectangle bounds from the two reviewed real student pairs.
    shapes = [rectangle("listening", first), rectangle("listening", second)]
    settings = top_alignment_settings(
        geometry_mode=mode, max_horizontal_center_offset_ratio=0.05
    ) | {"category_relation": {}}
    for order in (shapes, shapes[::-1]):
        outcome = results(
            catalog, order, settings=settings,
            shared={"mutex_pairs": [["listening", "turning the head"]]},
        )
        assert outcome["duplicate_boxes"].status is RuleStatus.PASS
        assert outcome["category_relation"].status is RuleStatus.NOT_APPLICABLE
        assert not any(result.issues for result in outcome.values())


def test_pair_rule_distinguishes_invalid_input_from_nonmatching_pair(catalog):
    shape = rectangle("a", (0, 0, 100, 100))
    result = results(
        catalog, [shape, shape | {"points": [[0, 0], [1, float("inf")]]}]
    )["duplicate_boxes"]
    assert result.status is RuleStatus.NOT_APPLICABLE
    assert "矩形" in result.reason


def test_hit_limit_reports_incomplete_coverage(catalog):
    shapes = [rectangle("a", (0, 0, 100, 100)) for _ in range(3)]
    result = results(
        catalog, shapes, settings={"duplicate_boxes": {"max_pairs": 1}}
    )["duplicate_boxes"]
    assert result.status is RuleStatus.HIT
    assert len(result.issues) == 1
    assert "上限" in result.reason


def test_shared_mutex_change_invalidates_both_cached_rule_results(catalog, tmp_path):
    shapes = [
        rectangle("a", (0, 0, 100, 100)), rectangle("b", (0, 0, 100, 100)),
    ]
    (tmp_path / "labels.json").write_text(json.dumps({"shapes": shapes}), encoding="utf-8")
    session = ScanSession(tmp_path)
    settings = {"duplicate_boxes": {}, "category_relation": {}}

    def scan(shared_settings):
        engine = RuleEngine(catalog, settings, shared_settings=shared_settings)
        return {rule.rule_id: rule for rule in session.scan(engine).files[0].results}

    assert scan({})["category_relation"].status is RuleStatus.NOT_EXECUTED
    configured = scan({"mutex_pairs": [["a", "b"]]})
    assert configured["duplicate_boxes"].status is RuleStatus.HIT
    assert configured["category_relation"].status is RuleStatus.HIT


def test_calibration_reports_samples_distributions_and_current_cutpoints(tmp_path):
    from anylabeling.services.inspection.calibration import write_calibration_report

    cases = {
        "top_aligned_downward": [
            rectangle("a", (0, 0, 100, 130)),
            rectangle("a", (5, 0, 94, 80)),
        ],
        "cross_label_near_exact": [
            rectangle("a", (0, 0, 100, 100)),
            rectangle("b", (1, 0, 101, 100)),
        ],
        "separate_students_occluded": [
            rectangle("a", (0, 0, 100, 170)),
            rectangle("a", (63, 23, 163, 193)),
        ],
    }
    entries = []
    for case, shapes in cases.items():
        filename = f"{case}.json"
        (tmp_path / filename).write_text(json.dumps({"shapes": shapes}), encoding="utf-8")
        entries.append({"case": case, "annotation": filename, "shape_indices": [0, 1]})
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "samples": entries, "shared_settings": {"mutex_pairs": [["a", "b"]]},
    }), encoding="utf-8")
    output = tmp_path / "reports" / "calibration.json"
    write_calibration_report(manifest, output)
    report = json.loads(output.read_text(encoding="utf-8"))
    rows = {row["case"]: row for row in report["samples"]}
    assert set(rows) == set(cases)
    top = rows["top_aligned_downward"]
    assert top["metrics"]["top_delta_px"] == 0
    assert top["metrics"]["downward_extension_ratio"] > 0
    assert "top_aligned_downward" not in top["provisional_branches"]
    assert rows["cross_label_near_exact"]["formal_branches"] == ["mutex_conflict"]
    assert rows["separate_students_occluded"]["provisional_branches"] == []
    assert report["cut_points"]["iou"]["red_iou"] == 0.95
    assert report["cut_points"]["edge_delta_px"]["edge_tolerance_px"] == 2
    distribution = report["distributions"]["separate_students_occluded"]["iou"]
    assert distribution["count"] == 1 and distribution["median"] < 0.8


def test_calibration_reports_top_alignment_when_explicitly_enabled(tmp_path):
    from anylabeling.services.inspection.calibration import write_calibration_report

    shapes = [
        rectangle("student", (5, 0, 95, 100)),
        rectangle("student", (0, 0, 100, 190)),
    ]
    (tmp_path / "frame.json").write_text(json.dumps({"shapes": shapes}), encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "settings": top_alignment_settings(only=True),
        "samples": [{
            "case": "top_aligned_downward",
            "annotation": "frame.json",
            "shape_indices": [0, 1],
        }],
    }), encoding="utf-8")
    report = json.loads(write_calibration_report(
        manifest, tmp_path / "report.json"
    ).read_text(encoding="utf-8"))
    sample, = report["samples"]
    assert sample["formal_branches"] == ["top_aligned_downward"]
    assert sample["provisional_branches"] == sample["formal_branches"]
    assert report["cut_points"]["top_delta_ratio"]["max_top_delta_ratio"] == 0.10
    assert report["distributions"]["top_aligned_downward"]["bottom_extension_ratio"]["median"] == pytest.approx(0.9)


def test_calibration_rejects_invalid_sample_pair_without_overwriting_report(tmp_path):
    from anylabeling.services.inspection.calibration import write_calibration_report

    (tmp_path / "labels.json").write_text('{"shapes": []}', encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"samples": [
        {"case": "bad", "annotation": "labels.json", "shape_indices": [0, 1]},
    ]}), encoding="utf-8")
    output = tmp_path / "calibration.json"
    output.write_text("previous report", encoding="utf-8")
    with pytest.raises(ValueError, match="labels.json"):
        write_calibration_report(manifest, output)
    assert output.read_text(encoding="utf-8") == "previous report"
