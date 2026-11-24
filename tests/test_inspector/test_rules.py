import json
from dataclasses import replace

import pytest

from anylabeling.services.inspection.engine import (
    Annotation,
    RuleCatalog,
    RuleEngine,
    RuleStatus,
)


RULE_IDS = (
    "json_structure",
    "required_fields",
    "points_count",
    "coordinate_format",
    "bbox_geometry_valid",
    "image_bounds",
)


def annotation(shapes, **fields):
    data = {"imageWidth": 100, "imageHeight": 50, "shapes": shapes}
    data.update(fields)
    return Annotation.from_json(json.dumps(data))


def shape(points=None, **fields):
    data = {
        "shape_type": "rectangle",
        "label": "student",
        "points": [[0, 0], [100, 50]] if points is None else points,
        "xanylabeling_shape_id": "student-1",
    }
    data.update(fields)
    return data


@pytest.fixture
def catalog():
    return RuleCatalog.load()


def evaluate(catalog, rule_id, document, params=None):
    engine = RuleEngine(catalog, {rule_id: params or {}})
    return next(result for result in engine.evaluate(document)
                if result.rule_id == rule_id)


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("{broken", RuleStatus.HIT),
        ("[]", RuleStatus.HIT),
        ("{}", RuleStatus.HIT),
        ('{"shapes": {}}', RuleStatus.HIT),
        ('{"shapes": [false]}', RuleStatus.HIT),
        ('{"shapes": []}', RuleStatus.PASS),
        (None, RuleStatus.NOT_EXECUTED),
    ],
)
def test_json_structure(catalog, text, status):
    result = evaluate(catalog, "json_structure", Annotation.from_json(text))
    assert result.status is status
    if status is RuleStatus.HIT:
        assert result.issues[0].shape_index is None
        assert result.issues[0].reason
    if status is RuleStatus.NOT_EXECUTED:
        assert result.reason


@pytest.mark.parametrize(
    ("fields", "status"),
    [
        ({}, RuleStatus.PASS),
        ({"label": " "}, RuleStatus.HIT),
        ({"points": []}, RuleStatus.HIT),
        ({"points": None}, RuleStatus.HIT),
    ],
)
def test_required_fields(catalog, fields, status):
    result = evaluate(catalog, "required_fields", annotation([shape() | fields]))
    assert result.status is status
    if status is RuleStatus.HIT:
        assert result.issues[0].shape_id == "student-1"


@pytest.mark.parametrize(
    ("group_id", "status"),
    [(0, RuleStatus.PASS), ("3", RuleStatus.PASS), (False, RuleStatus.PASS),
     (None, RuleStatus.HIT)],
)
def test_required_fields_does_not_validate_group_id_type(catalog, group_id, status):
    result = evaluate(catalog, "required_fields", annotation([shape(group_id=group_id)]),
                      {"fields": ["group_id", "points"]})
    assert result.status is status


def test_required_fields_can_disallow_empty_images(catalog):
    result = evaluate(catalog, "required_fields", annotation([]),
                      {"allow_empty_image": False})
    assert result.status is RuleStatus.HIT
    assert result.issues[0].shape_index is None


@pytest.mark.parametrize(
    ("kind", "count", "status"),
    [
        ("rectangle", 2, RuleStatus.PASS),
        ("rectangle", 3, RuleStatus.HIT),
        ("rectangle", 4, RuleStatus.PASS),
        ("rotation", 2, RuleStatus.HIT),
        ("polygon", 2, RuleStatus.HIT),
        ("polygon", 3, RuleStatus.PASS),
        ("point", 1, RuleStatus.PASS),
        ("custom", 1, RuleStatus.NOT_APPLICABLE),
    ],
)
def test_points_count(catalog, kind, count, status):
    document = annotation([shape([[0, 0]] * count, shape_type=kind)])
    assert evaluate(catalog, "points_count", document).status is status


@pytest.mark.parametrize(
    ("points", "status"),
    [
        ([[0, 0.5], [2.25, 3]], RuleStatus.PASS),
        ([[0, 1, 2]], RuleStatus.HIT),
        ("not a list", RuleStatus.HIT),
        ([[0, "2"]], RuleStatus.HIT),
        ([[0, True]], RuleStatus.HIT),
        ([[0, float("nan")]], RuleStatus.HIT),
        ([[0, float("inf")]], RuleStatus.HIT),
    ],
)
def test_coordinate_format(catalog, points, status):
    assert evaluate(catalog, "coordinate_format", annotation([shape(points)])).status is status


@pytest.mark.parametrize(
    ("points", "params", "status"),
    [
        ([[3, 4], [1, 2]], {}, RuleStatus.PASS),
        ([[1, 2], [1, 4]], {}, RuleStatus.HIT),
        ([[1, 1], [0, 0], [1, 0], [0, 1]], {}, RuleStatus.PASS),
        ([[1, 1], [0, 0], [1, 0], [0, 1]], {"min_area": 1.1}, RuleStatus.HIT),
        ([[0, 0], [1, 4]], {"min_side": 2.0}, RuleStatus.HIT),
        ([[0, 0], [1, 4], [4, 4]], {}, RuleStatus.NOT_APPLICABLE),
    ],
)
def test_bbox_geometry(catalog, points, params, status):
    assert evaluate(catalog, "bbox_geometry_valid", annotation([shape(points)]), params).status is status


@pytest.mark.parametrize(
    ("points", "tolerance", "status"),
    [
        ([[0, 0], [100, 50]], 0, RuleStatus.PASS),
        ([[-1, 0], [101, 51]], 0, RuleStatus.HIT),
        ([[-1, 0], [101, 51]], 1, RuleStatus.PASS),
        ([[0, 0], [10, 51.1]], 1, RuleStatus.HIT),
    ],
)
def test_image_bounds(catalog, points, tolerance, status):
    result = evaluate(catalog, "image_bounds", annotation([shape(points)]),
                      {"tolerance_px": tolerance})
    assert result.status is status


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("imageWidth", None),
        ("imageHeight", 0),
        ("imageWidth", True),
        ("imageHeight", "50"),
    ],
)
def test_image_bounds_requires_image_dimensions(catalog, field, value):
    result = evaluate(catalog, "image_bounds", annotation([shape()], **{field: value}))
    assert result.status is RuleStatus.NOT_EXECUTED
    assert field in result.reason


@pytest.mark.parametrize("rule_id", RULE_IDS[1:])
def test_shape_rules_do_not_pass_missing_sources_or_empty_shapes(catalog, rule_id):
    no_shapes_field = evaluate(catalog, rule_id, Annotation.from_json("{}"))
    empty_shapes = evaluate(catalog, rule_id, annotation([]))
    assert no_shapes_field.status is RuleStatus.NOT_EXECUTED
    assert no_shapes_field.reason
    assert empty_shapes.status is RuleStatus.NOT_APPLICABLE
    assert empty_shapes.reason


def test_engine_uses_declared_data_requirement_for_file_rule(catalog):
    # By default every available JSON file is applicable to json_structure.
    declaration = replace(catalog.rules[0], requires_data=("shapes",))
    test_catalog = replace(catalog, rules=(declaration,))
    result = evaluate(test_catalog, "json_structure", annotation([]))
    assert result.status is RuleStatus.NOT_APPLICABLE
    assert result.reason


def test_engine_checks_required_config_before_running_unimplemented_rule(catalog):
    result = evaluate(catalog, "label_allowlist", annotation([shape()]))
    assert result.status is RuleStatus.NOT_EXECUTED
    assert "allowlist" in result.reason


def test_catalog_reads_utf8_yaml_and_rejects_duplicate_rules(tmp_path):
    path = tmp_path / "rules.yaml"
    path.write_text(
        "schema_version: 1\nrules:\n"
        "  - &rule\n    id: json_structure\n    title: 标注结构\n"
        "    scope: file\n    severity: red\n    default_enabled: true\n"
        "    requires_config: []\n    requires_source: []\n"
        "    requires_data: []\n    params: {}\n",
        encoding="utf-8",
    )
    assert RuleCatalog.load(path).rules[0].title == "标注结构"
    with path.open("a", encoding="utf-8") as stream:
        stream.write("  - *rule\n")
    with pytest.raises(ValueError, match="json_structure"):
        RuleCatalog.load(path)


def test_configuration_selects_rules_and_exceptions_are_isolated(catalog, monkeypatch):
    from anylabeling.services.inspection import engine

    def fail(*args):
        raise RuntimeError("unexpected failure")

    monkeypatch.setitem(engine.CHECKS, "required_fields", fail)
    results = {item.rule_id: item for item in RuleEngine(
        catalog, {"json_structure": {"enabled": False}, "required_fields": {},
                  "points_count": {}}
    ).evaluate(annotation([shape()]))}
    assert results["json_structure"].status is RuleStatus.NOT_EXECUTED
    assert results["required_fields"].status is RuleStatus.ERROR
    assert "unexpected failure" in results["required_fields"].reason
    assert results["points_count"].status is RuleStatus.PASS
    assert results["image_bounds"].status is RuleStatus.NOT_EXECUTED
