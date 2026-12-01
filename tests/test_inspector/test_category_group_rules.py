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


def shape(label, kind="rectangle", group_id=None, *, identity=None, **fields):
    record = {"label": label, "shape_type": kind, "group_id": group_id}
    if identity is not None:
        record["xanylabeling_shape_id"] = identity
    return record | fields


def evaluate(catalog, rule_id, shapes, **params):
    engine = RuleEngine(catalog, {rule_id: params})
    annotation = Annotation({"shapes": shapes})
    return next(
        result for result in engine.evaluate(annotation)
        if result.rule_id == rule_id
    )


@pytest.mark.parametrize(
    ("rule_id", "params", "param", "display"),
    [
        ("label_allowlist", {}, "allowlist", "类别名单"),
        ("shape_type_binding", {}, "bindings", "类别与形状绑定"),
        ("attribute_consistency", {"keypoint_attributes": []},
         "keypoint_attributes", "关键点属性名单"),
        ("group_id_required", {}, "labels", "必须分组的类别"),
        ("group_member_unique", {}, "unique_labels", "组内唯一类别"),
        ("group_completeness", {}, "required_members", "组内必备成员"),
        ("group_orphan", {"owner_labels": []}, "owner_labels", "宿主类别"),
    ],
)
def test_missing_config_names_the_parameter(catalog, rule_id, params, param, display):
    result = evaluate(catalog, rule_id, [shape("nose", "point")], **params)
    assert result.status is RuleStatus.NOT_EXECUTED
    assert param in result.reason and display in result.reason
    assert not result.issues


@pytest.mark.parametrize(
    ("label", "allow_empty", "status"),
    [
        ("person", False, RuleStatus.PASS),
        ("Person", False, RuleStatus.HIT),
        (" ", False, RuleStatus.HIT),
        (" ", True, RuleStatus.PASS),
        ([], True, RuleStatus.HIT),
    ],
)
def test_allowlist(catalog, label, allow_empty, status):
    result = evaluate(
        catalog, "label_allowlist", [shape(label)],
        allowlist=["person"], allow_empty_label=allow_empty,
    )
    assert result.status is status


@pytest.mark.parametrize(
    ("label", "kind", "status"),
    [
        ("nose", "point", RuleStatus.PASS),
        ("nose", "rectangle", RuleStatus.HIT),
        ("nose", None, RuleStatus.HIT),
        ("head", "point", RuleStatus.NOT_APPLICABLE),
        (["nose"], "point", RuleStatus.NOT_APPLICABLE),
    ],
)
def test_shape_binding(catalog, label, kind, status):
    result = evaluate(
        catalog, "shape_type_binding", [shape(label, kind)],
        bindings={"nose": "point"},
    )
    assert result.status is status
    if status is RuleStatus.HIT:
        assert "point" in result.issues[0].reason
    if status is RuleStatus.NOT_APPLICABLE:
        assert "绑定" in result.reason


def test_attributes_flag_only_active_values_on_relevant_shapes(catalog):
    shapes = [
        shape("nose", "point", identity="point", difficult=True),
        shape("eye", "point", difficult=False),
        shape("head", flags={"orphan_head": True}),
        shape("person", difficult=True, flags={"orphan_head": False}),
        shape("person", identity="person", flags={"orphan_head": True}),
        shape("ear", "point", attributes={"difficult": True}),
    ]
    result = evaluate(catalog, "attribute_consistency", shapes)
    assert result.status is RuleStatus.HIT
    assert result.severity == "yellow"
    assert [issue.shape_index for issue in result.issues] == [0, 4, 5]
    assert result.issues[0].shape_id == "point"
    assert result.issues[1].shape_id == "person"
    assert evaluate(catalog, "attribute_consistency", shapes[1:4]).status is RuleStatus.PASS
    default = RuleEngine(catalog).evaluate(Annotation({"shapes": shapes}))
    assert next(item for item in default if item.rule_id == "attribute_consistency").status is RuleStatus.NOT_EXECUTED


@pytest.mark.parametrize(
    ("value", "allow_zero", "status"),
    [
        (0, True, RuleStatus.PASS),
        (0, False, RuleStatus.HIT),
        (2, False, RuleStatus.PASS),
        (-1, True, RuleStatus.HIT),
        ("0", True, RuleStatus.HIT),
        (False, True, RuleStatus.HIT),
        (True, True, RuleStatus.HIT),
        (1.0, True, RuleStatus.HIT),
        ([], True, RuleStatus.HIT),
        (None, True, RuleStatus.NOT_APPLICABLE),
    ],
)
def test_group_id_type(catalog, value, allow_zero, status):
    result = evaluate(
        catalog, "group_id_valid", [shape("person", group_id=value)],
        allow_zero=allow_zero,
    )
    assert result.status is status
    if status is RuleStatus.NOT_APPLICABLE:
        assert "分组号" in result.reason


@pytest.mark.parametrize(
    ("label", "value", "status"),
    [
        ("person", 0, RuleStatus.PASS),
        ("person", None, RuleStatus.HIT),
        ("person", "1", RuleStatus.HIT),
        ("person", True, RuleStatus.HIT),
        ("head", None, RuleStatus.NOT_APPLICABLE),
    ],
)
def test_required_group_id(catalog, label, value, status):
    result = evaluate(
        catalog, "group_id_required", [shape(label, group_id=value)],
        labels=["person"],
    )
    assert result.status is status


def test_group_member_unique_uses_only_valid_group_ids(catalog):
    records = [
        shape("nose", "point", 0, identity="a"),
        shape("nose", "point", False),
        shape("nose", "point", "0"),
        shape("nose", "point", 1),
        shape("head", group_id=0),
        shape("nose", "point", 0, identity="b"),
    ]
    settings = {"unique_labels": ["nose"]}
    clean = evaluate(catalog, "group_member_unique", records[:-1], **settings)
    assert clean.status is RuleStatus.PASS
    result = evaluate(catalog, "group_member_unique", records, **settings)
    assert result.status is RuleStatus.HIT
    issue, = result.issues
    assert issue.group_id == 0
    assert [item.shape_id for item in issue.related_shapes] == ["a", "b"]
    invalid = evaluate(catalog, "group_member_unique", records[1:3], **settings)
    assert invalid.status is RuleStatus.NOT_APPLICABLE
    assert "合法分组号" in invalid.reason


@pytest.mark.parametrize("exactly_once", [True, False])
def test_group_completeness_reports_missing_and_optional_duplicate(catalog, exactly_once):
    records = [
        shape("person", group_id=0, identity="person"),
        shape("nose", "point", 0, identity="first"),
        shape("nose", "point", 0, identity="second"),
        shape("eye", "point", False),
    ]
    result = evaluate(
        catalog, "group_completeness", records,
        required_members=["eye", "nose"], exactly_once=exactly_once,
    )
    assert result.status is RuleStatus.HIT
    missing = result.issues[0]
    assert missing.group_id == 0 and "eye" in missing.reason and "缺少" in missing.reason
    assert missing.related_shapes[0].shape_id == "person"
    assert len(result.issues) == (2 if exactly_once else 1)
    if exactly_once:
        assert [item.shape_id for item in result.issues[1].related_shapes] == ["first", "second"]
    complete = evaluate(
        catalog, "group_completeness", records[:2], required_members=["person", "nose"],
    )
    assert complete.status is RuleStatus.PASS


@pytest.mark.parametrize("group_id", [None, "0", False, 7])
def test_orphan_suggests_only_containing_grouped_rectangles(catalog, group_id):
    records = [
        shape("nose", "point", group_id, identity="point", points=[[2, 2]]),
        shape("person", group_id=0, identity="near", points=[[5, 5], [0, 0]]),
        shape("person", group_id=4, identity="far", points=[[7, 7], [10, 10]]),
        shape("person", group_id=None, identity="ungrouped", points=[[0, 0], [3, 3]]),
        shape("person", group_id=6, identity="degenerate", points=[[2, 2], [2, 3]]),
    ]
    result = evaluate(catalog, "group_orphan", records)
    assert result.status is RuleStatus.HIT
    issue, = result.issues
    assert issue.shape_id == "point"
    assert [(item.shape_id, item.group_id) for item in issue.suggested_owners] == [("near", 0)]
    assert "建议" in issue.reason and records[0]["group_id"] == group_id
    result = evaluate(catalog, "group_orphan", records, suggest_owner=False)
    assert not result.issues[0].suggested_owners


def test_orphan_handles_zero_all_ungrouped_and_no_keypoints(catalog):
    owner = shape("person", group_id=0, points=[[0, 0], [3, 3]])
    point = shape("nose", "point", 0, points=[[2, 2]])
    assert evaluate(catalog, "group_orphan", [owner, point]).status is RuleStatus.PASS
    missing = evaluate(catalog, "group_orphan", [point | {"group_id": None}])
    assert missing.status is RuleStatus.HIT
    assert "未填写" in missing.issues[0].reason
    result = evaluate(catalog, "group_orphan", [owner, point], keypoint_labels=["eye"])
    assert result.status is RuleStatus.NOT_APPLICABLE
    assert "eye" in result.reason
    result = evaluate(catalog, "group_orphan", [owner])
    assert result.status is RuleStatus.NOT_APPLICABLE and "关键点" in result.reason


def test_group_rules_scan_each_image_independently(catalog, tmp_path):
    person = shape("person", group_id=0, points=[[0, 0], [4, 4]])
    nose = shape("nose", "point", 0, points=[[1, 1]])
    file_shapes = {
        "a.json": [person, nose],
        "b.json": [person, nose],
        "c.json": [nose],
    }
    for filename, records in file_shapes.items():
        (tmp_path / filename).write_text(
            json.dumps({"shapes": records}), encoding="utf-8"
        )
    engine = RuleEngine(catalog, {
        "group_member_unique": {"unique_labels": ["person", "nose"]},
        "group_completeness": {"required_members": ["person", "nose"]},
        "group_orphan": {},
    })
    batch = ScanSession(tmp_path).scan(engine)
    for file in batch.files:
        results = {result.rule_id: result for result in file.results}
        assert results["group_member_unique"].status is RuleStatus.PASS
        status = RuleStatus.HIT if file.relative_path == "c.json" else RuleStatus.PASS
        assert results["group_completeness"].status is status
        assert results["group_orphan"].status is status
    assert not results["group_orphan"].issues[0].suggested_owners
