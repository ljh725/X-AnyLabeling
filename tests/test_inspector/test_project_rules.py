import copy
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


def shape(label, *, group=None, identity=None, **fields):
    return {
        "label": label,
        "group_id": group,
        "xanylabeling_shape_id": identity,
        "shape_type": "rectangle",
        "points": [[0, 0], [10, 10]],
    } | fields


def check(catalog, rule_id, shapes, **params):
    configured = RuleEngine(catalog, settings={rule_id: params})
    document = Annotation({"shapes": shapes})
    return next(
        result for result in configured.evaluate(document)
        if result.rule_id == rule_id
    )


def test_image_count_checks_zero_and_inclusive_limits(catalog):
    count = {"label": "Pen", "scope": "image", "min": 1, "max": 2}
    result = check(catalog, "count_constraint", [], counts=[count])
    assert result.status is RuleStatus.HIT
    issue, = result.issues
    assert issue.group_id is None
    evidence, = issue.branches
    assert dict(evidence.metrics)["count"] == 0
    assert dict(evidence.thresholds) == {"min": 1, "max": 2}
    assert check(
        catalog, "count_constraint", [shape("Pen"), shape("Pen")], counts=[count]
    ).status is RuleStatus.PASS


def test_group_count_checks_groups_independently_without_invalid_ids(catalog):
    records = [
        shape("screen", group=0, identity="screen"),
        shape("Pen", group=False),
        shape("Pen", group="0"),
        shape("Pen", group=1, identity="one"),
        shape("Pen", group=1, identity="two"),
    ]
    row = {"label": "Pen", "scope": "group", "min": 1, "max": 1}
    result = check(catalog, "count_constraint", records, counts=[row])
    assert result.status is RuleStatus.HIT
    assert [issue.group_id for issue in result.issues] == [0, 1]
    assert [dict(issue.branches[0].metrics)["count"] for issue in result.issues] == [0, 2]
    assert result.issues[0].related_shapes[0].shape_id == "screen"
    assert tuple(item.shape_id for item in result.issues[1].related_shapes) == ("one", "two")


@pytest.mark.parametrize(("warn_only", "severity"), [(True, "yellow"), (False, "red")])
def test_count_warn_only_changes_severity(catalog, warn_only, severity):
    result = check(
        catalog, "count_constraint", [shape("a")],
        counts=[{"label": "a", "max": 0}], warn_only=warn_only,
    )
    assert result.status is RuleStatus.HIT
    assert result.severity == result.issues[0].severity == severity


def test_count_coverage_distinguishes_missing_constraints_and_missing_groups(catalog):
    records = [shape("a")]
    missing = check(catalog, "count_constraint", records)
    assert missing.status is RuleStatus.NOT_EXECUTED and "counts" in missing.reason
    group_check = {"label": "a", "scope": "group", "min": 1}
    skipped = check(catalog, "count_constraint", records, counts=[group_check])
    assert skipped.status is RuleStatus.NOT_APPLICABLE and "分组" in skipped.reason
    result = check(
        catalog, "count_constraint", records,
        counts=[group_check, {"label": "a", "scope": "image", "min": 1}],
    )
    assert result.status is RuleStatus.PASS and "分组" in result.reason
    assert not result.issues


@pytest.mark.parametrize("override", [
    {"min": True}, {"min": -1}, {"min": 2, "max": 1},
    {"scope": "dataset", "min": 1}, {"min": None, "max": None},
])
def test_invalid_count_constraints_are_not_reported_as_pass(catalog, override):
    result = check(
        catalog, "count_constraint", [shape("a")], counts=[{"label": "a"} | override]
    )
    assert result.status is RuleStatus.ERROR
    assert "counts" in result.reason


def test_pen_candidate_includes_both_objects_without_modifying_input(catalog):
    records = [
        shape("Pen", identity="large", points=[[0, 0], [5, 0], [5, 5], [0, 5]]),
        shape("Pen", identity="small", points=[[3, 3], [2, 2]]),
        shape("pen", identity="different-case", points=[[2, 2], [3, 3]]),
        shape("Pen", shape_type="polygon"),
    ]
    original = copy.deepcopy(records)
    result = check(catalog, "pen_containment", records)
    assert result.status is RuleStatus.HIT
    issue, = result.issues
    assert issue.severity == "yellow"
    assert [ref.shape_id for ref in issue.related_shapes] == ["large", "small"]
    evidence, = issue.branches
    assert dict(evidence.metrics)["smaller_coverage"] == 1
    assert dict(evidence.thresholds)["containment"] == 0.98
    assert records == original


@pytest.mark.parametrize(("x", "threshold", "expected"), [
    (0.2, 0.98, RuleStatus.HIT),
    (0.21, 0.98, RuleStatus.PASS),
    (10, 0, RuleStatus.PASS),
])
def test_containment_uses_smaller_box_and_positive_intersection(catalog, x, threshold, expected):
    records = [shape("Tablet"), shape("Tablet", points=[[x, 0], [10 + x, 10]])]
    result = check(catalog, "pen_containment", records, label="Tablet", containment=threshold)
    assert result.status is expected


def test_pen_skips_insufficient_valid_rectangles_and_missing_label_config(catalog):
    records = [shape("Pen"), shape("Pen", points=[[1, 1], [1, 2]])]
    assert check(catalog, "pen_containment", records).status is RuleStatus.NOT_APPLICABLE
    result = check(catalog, "pen_containment", records, label="")
    assert result.status is RuleStatus.NOT_EXECUTED and "label" in result.reason


def test_corner_missing_and_duplicate_issues_use_their_own_group(catalog):
    records = [
        shape("screen", group=0, identity="screen-zero"),
        shape("tl", group=0, identity="first"),
        shape("tl", group=0, identity="second"),
        shape("screen", group=1),
        shape("tl", group=1),
        shape("br", group=1),
        shape("br", group=False),
        shape("person", group=2),
    ]
    result = check(
        catalog, "corner_completeness", records, owner_labels=["screen"], corner_labels=["tl", "br"]
    )
    assert result.status is RuleStatus.HIT
    duplicate, missing = result.issues
    assert "重复" in duplicate.reason and "缺少" in missing.reason
    assert duplicate.group_id == missing.group_id == 0
    assert [ref.shape_id for ref in duplicate.related_shapes] == ["first", "second"]
    assert missing.related_shapes[0].shape_id == "screen-zero"


@pytest.mark.parametrize(("enabled", "value", "source", "expected"), [
    (True, True, "attributes", RuleStatus.PASS),
    (True, True, "flags", RuleStatus.PASS),
    (True, False, "flags", RuleStatus.HIT),
    (True, "false", "attributes", RuleStatus.HIT),
    (False, True, "attributes", RuleStatus.HIT),
])
def test_explicit_occlusion_exceptions_are_coverage_not_issues(
    catalog, enabled, value, source, expected,
):
    records = [
        shape("screen", group=0, **{source: {"hidden_br": value}}),
        shape("tl", group=0),
        shape("screen", group=1, flags={"hidden_br": True}),
        shape("tl", group=1),
        shape("br", group=1),
    ]
    result = check(
        catalog, "corner_completeness", records, owner_labels=["screen"],
        corner_labels=["tl", "br"], allow_occlusion_exception=enabled,
        exceptions={"br": "hidden_br"},
    )
    assert result.status is expected
    if expected is RuleStatus.PASS:
        assert not result.issues
        assert "分组 0" in result.reason and "br" in result.reason and "hidden_br" in result.reason
    else:
        assert len(result.issues) == 1 and result.issues[0].group_id == 0


def test_corner_exception_does_not_skip_duplicates_or_use_another_groups_flag(catalog):
    records = [
        shape("screen", group=0, flags={"hidden": True}),
        shape("br", group=0),
        shape("br", group=0),
        shape("screen", group=1),
        shape("unrelated", group=1, flags={"hidden": True}),
    ]
    result = check(
        catalog, "corner_completeness", records, owner_labels=["screen"],
        corner_labels=["br"], exceptions={"br": "hidden"},
    )
    assert result.status is RuleStatus.HIT
    assert [issue.group_id for issue in result.issues] == [0, 1]
    assert "重复" in result.issues[0].reason and "缺少" in result.issues[1].reason


def test_corner_owner_requirement_and_applicability(catalog):
    corners = [shape("br", group=0)]
    assert check(
        catalog, "corner_completeness", corners, corner_labels=["br"]
    ).status is RuleStatus.PASS
    result = check(
        catalog, "corner_completeness", corners, corner_labels=["br"], owner_labels=["screen"]
    )
    assert result.status is RuleStatus.HIT and "主体" in result.issues[0].reason
    unrelated = check(
        catalog, "corner_completeness", [shape("person", group=0)], corner_labels=["br"]
    )
    assert unrelated.status is RuleStatus.NOT_APPLICABLE
    assert check(catalog, "corner_completeness", corners).status is RuleStatus.NOT_EXECUTED


def test_project_rules_are_read_only_and_corner_coverage_is_cached(catalog, tmp_path):
    data = json.dumps({"shapes": [
        shape("screen", group=0, flags={"occluded": True}),
        shape("tl", group=0),
        shape("Pen", points=[[1, 1], [2, 2]]),
        shape("Pen", points=[[0, 0], [10, 10]]),
    ]})
    source = tmp_path / "sample.json"
    source.write_text(data, encoding="utf-8")
    session = ScanSession(tmp_path)
    settings = {
        "count_constraint": {"counts": [{"label": "Pen", "min": 2}]},
        "pen_containment": {},
        "corner_completeness": {
            "owner_labels": ["screen"], "corner_labels": ["tl", "br"],
            "exceptions": {"br": "occluded"},
        },
    }

    def scan(options):
        batch = session.scan(RuleEngine(catalog, settings=options))
        return {item.rule_id: item for item in batch.files[0].results}

    first = scan(settings)
    repeated = scan(settings)
    assert first == repeated
    assert first["pen_containment"].status is RuleStatus.HIT
    assert first["count_constraint"].status is RuleStatus.PASS
    assert first["corner_completeness"].status is RuleStatus.PASS
    assert "occluded" in first["corner_completeness"].reason
    changed = settings | {"corner_completeness": settings["corner_completeness"] | {
        "allow_occlusion_exception": False,
    }}
    assert scan(changed)["corner_completeness"].status is RuleStatus.HIT
    assert source.read_text(encoding="utf-8") == data
