import csv
import json
from itertools import combinations
from pathlib import Path

import pytest
import yaml

from anylabeling.services.inspection.calibration import write_calibration_report
from anylabeling.services.inspection.configuration import RuleConfiguration
from anylabeling.services.inspection.engine import RuleCatalog, RuleStatus
from anylabeling.services.inspection.rules import Annotation


REPO = Path(__file__).resolve().parents[2]
DECLARATIONS = REPO / "anylabeling/configs/inspector_rules.yaml"
MIGRATION = (
    REPO
    / "openspec/changes/archive/2026-11-26-inspector-rule-templates/rule-migration.csv"
)
PROJECTS = MIGRATION.parent / "project-configs"


def test_current_manifest_and_declarations_account_for_all_52_rules():
    from scripts.validate_inspector_rule_migration import validate_migration

    assert validate_migration(DECLARATIONS, MIGRATION) == []


def test_validation_reports_all_dangling_targets_and_duplicate_split_parts(
    tmp_path,
):
    from scripts.validate_inspector_rule_migration import validate_migration

    data = yaml.safe_load(DECLARATIONS.read_text(encoding="utf-8"))
    split = data["split_sources"]["pose_groups"]
    split[0]["target"] = "missing_split_target"
    split[1]["part"] = split[0]["part"]
    data["presets"][0]["rules"]["missing_preset_rule"] = {}
    declarations = tmp_path / "rules.yaml"
    declarations.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    errors = "\n".join(validate_migration(declarations, MIGRATION))
    assert "missing_split_target" in errors
    assert "missing_preset_rule" in errors
    assert "pose_groups" in errors and "拆分部分重复" in errors


def test_same_old_id_cannot_be_both_superseded_and_excluded(tmp_path):
    from scripts.validate_inspector_rule_migration import validate_migration

    data = yaml.safe_load(DECLARATIONS.read_text(encoding="utf-8"))
    data["rules"][0]["supersedes"].append("L2-09")
    declarations = tmp_path / "rules.yaml"
    declarations.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    errors = "\n".join(validate_migration(declarations, MIGRATION))
    assert "L2-09" in errors and "重复登记" in errors


def test_migration_requires_unique_rows_and_the_declared_disposition(tmp_path):
    from scripts.validate_inspector_rule_migration import validate_migration

    with MIGRATION.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    rows[1]["旧编号"] = rows[0]["旧编号"]
    rows[2]["新规则"] = "missing_csv_rule"
    next(row for row in rows if row["旧编号"] == "L2-09")["迁移说明"] = ""
    target = tmp_path / "rules.csv"
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    errors = "\n".join(validate_migration(DECLARATIONS, target))
    for expected in (
        "label_in_allowlist", "group_label_uniqueness",
        "missing_csv_rule", "L2-09",
    ):
        assert expected in errors


def test_cli_uses_tracked_defaults_and_nonzero_status_for_dangling_targets(
    tmp_path, capsys,
):
    from scripts.validate_inspector_rule_migration import main

    assert main([]) == 0
    assert "52" in capsys.readouterr().out
    data = yaml.safe_load(DECLARATIONS.read_text(encoding="utf-8"))
    data["split_sources"]["L1-04"][0]["target"] = "dangling_target"
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert main(["--declarations", str(path)]) == 1
    assert "dangling_target" in capsys.readouterr().err


def create_external_sample(tmp_path, *, image="images/1.png"):
    root = tmp_path / "project"
    (root / "images").mkdir(parents=True)
    (root / "annotations").mkdir()
    (root / "images/1.png").touch()
    (root / "images/2.png").touch()
    box = {"shape_type": "rectangle", "label": "student", "points": [[1, 1], [7, 9]]}
    annotation = {"imagePath": "../images/1.png", "shapes": [box, box]}
    (root / "annotations/1.json").write_text(json.dumps(annotation), encoding="utf-8")
    manifest = tmp_path / "samples.json"
    manifest.write_text(json.dumps({"samples": [{
        "case": "near_coordinates",
        "annotation": "annotations/1.json",
        "image": image,
        "shape_indices": [0, 1],
    }]}), encoding="utf-8")
    return root, manifest


def test_external_sample_checks_image_path_against_annotation(tmp_path):
    root, manifest = create_external_sample(tmp_path)
    output = write_calibration_report(
        manifest, tmp_path / "report.json", dataset_root=root
    )
    samples = json.loads(output.read_text(encoding="utf-8"))["samples"]
    assert samples[0]["annotation"] == "annotations/1.json"
    assert samples[0]["image"] == "images/1.png"
    assert samples[0]["metrics"]["iou"] == 1.0


@pytest.mark.parametrize("image", ["images/2.png", "images/missing.png", "../1.png"])
def test_external_manifest_rejects_unmatched_or_outside_images(tmp_path, image):
    root, manifest = create_external_sample(tmp_path, image=image)
    output = tmp_path / "report.json"
    with pytest.raises(ValueError, match=image.replace(".", r"\.")):
        write_calibration_report(manifest, output, dataset_root=root)
    assert not output.exists()


@pytest.mark.parametrize(("image_dir", "image", "error"), [
    ("images", "images/1.png", None),
    ("images", "images/2.png", "imagePath 不一致"),
    ("..", "images/1.png", "项目根目录"),
])
def test_sample_can_resolve_an_original_image_in_a_separate_directory(
    tmp_path, image_dir, image, error,
):
    root, manifest = create_external_sample(tmp_path, image=image)
    label = root / "annotations/1.json"
    annotation = json.loads(label.read_text(encoding="utf-8"))
    annotation["imagePath"] = "1.png"
    label.write_text(json.dumps(annotation), encoding="utf-8")
    content = json.loads(manifest.read_text(encoding="utf-8"))
    content["samples"][0]["image_dir"] = image_dir
    manifest.write_text(json.dumps(content), encoding="utf-8")
    output = tmp_path / "report.json"
    if error:
        with pytest.raises(ValueError, match=error):
            write_calibration_report(manifest, output, dataset_root=root)
        assert not output.exists()
    else:
        write_calibration_report(manifest, output, dataset_root=root)
        assert json.loads(output.read_text(encoding="utf-8"))["samples"][0]["image"] == image


def load_project(name):
    catalog = RuleCatalog.load()
    text = (PROJECTS / name).read_text(encoding="utf-8")
    return RuleConfiguration.from_yaml(catalog, text).engine(catalog)


def pose_object(label, *, group=0, kind="rectangle"):
    return {
        "label": label, "group_id": group, "shape_type": kind,
        "points": [[4, 4]] if kind == "point" else [[1, 1], [10, 10]],
    }


def test_a0_grouped_profile_distinguishes_group_limits_and_optional_keypoints():
    engine = load_project("a0-part1-grouped.yaml")
    rules = {rule.id: rule for rule in engine.rules}
    allowlist = set(rules["label_allowlist"].params["allowlist"])
    assert len(allowlist) == 20
    assert allowlist == set(rules["shape_type_binding"].params["bindings"])
    assert allowlist == set(rules["group_id_required"].params["labels"])
    point = pose_object("nose", kind="point")
    shapes = [pose_object("person"), pose_object("person", group=1), point]
    relevant = ("group_member_unique", "count_constraint", "group_orphan")
    clean = {result.rule_id: result for result in engine.evaluate(
        Annotation({"shapes": shapes})
    )}
    assert all(clean[key].status is RuleStatus.PASS for key in relevant)
    findings = {result.rule_id: result for result in engine.evaluate(
        Annotation({"shapes": [*shapes, pose_object("person"), point]})
    )}
    assert findings["group_member_unique"].status is RuleStatus.HIT
    assert findings["count_constraint"].status is RuleStatus.HIT
    assert findings["group_orphan"].status is RuleStatus.PASS


def test_pen_profile_uses_the_exact_legacy_label():
    engine = load_project("pen-containment.yaml")
    annotation = Annotation({"shapes": [
        pose_object("Pen"), pose_object("Pen"),
        pose_object("pen"), pose_object("pen"),
    ]})
    result = next(
        item for item in engine.evaluate(annotation) if item.rule_id == "pen_containment"
    )
    assert result.status is RuleStatus.HIT
    assert len(result.issues) == 1
    assert [ref.shape_index for ref in result.issues[0].related_shapes] == [0, 1]


def test_classroom_profile_imports_one_shared_mutex_policy():
    catalog = RuleCatalog.load()
    path = PROJECTS / "classroom-action-group1.yaml"
    config = RuleConfiguration.from_yaml(catalog, path.read_text(encoding="utf-8"))
    assert RuleConfiguration.from_yaml(catalog, config.to_yaml()) == config

    engine = config.engine(catalog)
    rules = {rule.id: rule for rule in engine.rules}
    labels = set(rules["label_allowlist"].params["allowlist"])
    assert labels == {
        "bowing the head", "leaning on the desk", "listening",
        "reading", "turning the head", "writing",
    }
    assert rules["shape_type_binding"].params["bindings"] == dict.fromkeys(
        labels, "rectangle"
    )
    expected_pairs = set(combinations(sorted(labels), 2))
    for rule_id in ("duplicate_boxes", "category_relation"):
        assert set(rules[rule_id].params["mutex_pairs"]) == expected_pairs

    shapes = [
        pose_object("listening", group=None),
        pose_object("turning the head", group=None),
    ]
    detected = {
        row.rule_id: row.status
        for row in engine.evaluate(Annotation({"shapes": shapes}))
    }
    assert detected["label_allowlist"] is RuleStatus.PASS
    assert detected["shape_type_binding"] is RuleStatus.PASS
    assert detected["group_id_required"] is RuleStatus.NOT_EXECUTED
    assert detected["count_constraint"] is RuleStatus.NOT_EXECUTED
    assert detected["duplicate_boxes"] is RuleStatus.HIT
    assert detected["category_relation"] is RuleStatus.HIT

    deletion_marker = pose_object("dele", group=None)
    bad_shape = pose_object("listening", group=None, kind="point")
    shapes = [deletion_marker, bad_shape]
    detected = {
        row.rule_id: row.status
        for row in engine.evaluate(Annotation({"shapes": shapes}))
    }
    assert detected["label_allowlist"] is RuleStatus.HIT
    assert detected["shape_type_binding"] is RuleStatus.HIT

    lower_box = pose_object("listening", group=None)
    lower_box["points"] = [[1, 1], [10, 19]]
    top_box = pose_object("listening", group=None)
    annotation = Annotation({"shapes": [lower_box, top_box]})
    duplicate = next(
        row for row in engine.evaluate(annotation)
        if row.rule_id == "duplicate_boxes"
    )
    issue, = duplicate.issues
    branch, = issue.branches
    assert branch.name == "top_aligned_downward"
    assert dict(branch.thresholds)["max_horizontal_center_offset_ratio"] == 0.05


@pytest.mark.parametrize(("shift", "expected"), [
    (3.6643, RuleStatus.PASS),
    (3.0, RuleStatus.HIT),
    (0.9922, RuleStatus.HIT),
])
def test_classroom_profile_filters_occlusion_below_calibrated_cut(shift, expected):
    engine = load_project("classroom-action-group1.yaml")
    shapes = [
        pose_object("listening", group=None) | {"points": [[0, 0], [100, 100]]},
        pose_object("reading", group=None) | {"points": [[shift, 0], [100 + shift, 100]]},
    ]
    result = next(
        item for item in engine.evaluate(Annotation({"shapes": shapes}))
        if item.rule_id == "category_relation"
    )
    assert result.status is expected
