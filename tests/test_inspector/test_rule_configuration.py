import json

import pytest
from PyQt6 import QtCore, QtWidgets

from anylabeling.services.inspection.engine import RuleCatalog, RuleEngine, RuleStatus
from anylabeling.services.inspection.scan import ScanSession

from tests.test_inspector.test_window import (
    inspector_labeling,
    shape,
    wait_for,
    write_annotation,
)


@pytest.fixture(scope="module")
def catalog():
    return RuleCatalog.load()


def test_configuration_button_opens_declaration_driven_rule_panel(
    labeling, qt_application, tmp_path,
):
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(tmp_path)
    assert inspector.config_button.isEnabled()
    inspector.config_button.click()
    panel = inspector.rule_dialog
    assert panel.isVisible()
    assert panel.rule_list.count() == 19
    panel.select_rule("image_bounds")
    assert "image_size" in panel.rule_info.toPlainText()
    assert "shape_list" in panel.rule_info.toPlainText()
    assert "坐标落在" in panel.rule_info.toPlainText()
    panel.select_rule("duplicate_boxes")
    assert "mutex_pairs" not in panel.form.editors
    panel.select_rule("category_relation")
    assert "mutex_pairs" not in panel.form.editors
    assert "mutex_pairs" in panel.shared_form.editors
    panel.reject()


def test_dynamic_controls_round_trip_by_parameter_name_not_form_order(catalog):
    from anylabeling.views.labeling.inspector.rule_controls import ParameterForm

    spec = next(rule for rule in catalog.rules if rule.id == "required_fields").params
    reversed_specs = dict(reversed(tuple(spec.items())))
    form = ParameterForm(reversed_specs, {
        "fields": ["label", "group_id"],
        "allow_empty_image": False,
    })
    assert isinstance(form.editors["allow_empty_image"], QtWidgets.QCheckBox)
    form.editors["fields"].setPlainText("label\npoints\nshape_type")
    form.editors["allow_empty_image"].setChecked(True)
    assert form.values() == {
        "fields": ["label", "points", "shape_type"], "allow_empty_image": True,
    }


def test_collection_and_threshold_controls_preserve_declared_values(catalog):
    from anylabeling.views.labeling.inspector.rule_controls import ParameterForm

    rules = {rule.id: rule.params for rule in catalog.rules}
    forms = [
        (rules["points_count"], {"exact_counts": {"rectangle": [2, 4]}, "min_counts": {"polygon": 3}}),
        (rules["shape_type_binding"], {"bindings": {"nose": "point"}}),
        (rules["count_constraint"], {"counts": [{"label": "学生", "scope": "group", "min": 1}], "warn_only": True}),
        ({"mutex_pairs": rules["duplicate_boxes"]["mutex_pairs"]}, {"mutex_pairs": [["a", "b"]]}),
        ({"thresholds": rules["duplicate_boxes"]["thresholds"]}, {"thresholds": {"preset": "high", "red_iou": 0.99}}),
    ]
    for specs, values in forms:
        assert ParameterForm(specs, values).values() == values


@pytest.mark.parametrize("content", [
    "schema_version: 2\nrules: {}",
    "schema_version: 1\nrules: {unknown: {enabled: true}}",
    "schema_version: 1\nrules: {image_bounds: {tolerance_px: -1}}",
    "schema_version: 1\nrules: {image_bounds: {enabled: 'false'}}",
    "schema_version: 1\nrules: {count_constraint: {counts: [{label: a, min: 3, max: 2}]}}",
    "schema_version: 1\nrules: {duplicate_boxes: {mutex_pairs: [[a, b]]}}",
    "schema_version: 1\nshared_settings: {mutex_pairs: [[a, a]]}",
    "schema_version: 1\nrules: {duplicate_boxes: {thresholds: {red_iou: .nan}}}",
])
def test_import_invalid_configurations_are_rejected(catalog, content):
    from anylabeling.services.inspection.configuration import RuleConfiguration

    with pytest.raises(ValueError):
        RuleConfiguration.from_yaml(catalog, content)


def test_yaml_round_trip_and_preset_sets_initial_selection(catalog):
    from anylabeling.services.inspection.configuration import RuleConfiguration

    configured = RuleConfiguration.from_yaml(catalog, """
schema_version: 1
rules:
  label_allowlist: {enabled: true, allowlist: [学生, 鼻尖]}
  image_bounds: {enabled: false, tolerance_px: 1.25}
shared_settings:
  mutex_pairs: [[学生, 鼻尖]]
""")
    assert RuleConfiguration.from_yaml(catalog, configured.to_yaml()) == configured
    preset = configured.apply_preset(catalog, "pose_group")
    assert not preset.rules["count_constraint"]["enabled"]
    assert preset.rules["group_orphan"]["enabled"]
    assert preset.rules["duplicate_boxes"]["compare_scope"] == "same_label"
    assert preset.rules["label_allowlist"]["allowlist"] == ["学生", "鼻尖"]
    assert preset.shared_settings == configured.shared_settings
    assert "pose_group" not in preset.to_yaml()


def test_project_configuration_save_export_import_and_isolation(
    labeling, qt_application, tmp_path,
):
    from anylabeling.views.labeling.inspector.dialog import InspectorWindow

    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    inspector = InspectorWindow(labeling)
    labeling.inspector_window = inspector
    inspector.set_dataset(first)
    inspector.open_rule_configuration()
    panel = inspector.rule_dialog
    panel.select_rule("label_allowlist")
    panel.form.editors["allowlist"].setPlainText("person\nstudent")
    panel.select_rule("image_bounds")
    panel.form.editors["tolerance_px"].setText("2.5")
    panel.rule_list.currentItem().setCheckState(QtCore.Qt.CheckState.Unchecked)
    exported = tmp_path / "rules.yaml"
    assert panel.export_configuration(exported)
    panel.save_button.click()
    wait_for(qt_application, lambda: not panel.isVisible())
    assert inspector.configuration.rules["image_bounds"]["tolerance_px"] == 2.5
    inspector.set_dataset(second)
    assert inspector.configuration.rules["label_allowlist"]["allowlist"] == []
    inspector.open_rule_configuration()
    second_panel = inspector.rule_dialog
    assert second_panel.import_configuration(exported)
    bad = tmp_path / "invalid.yaml"
    bad.write_text("schema_version: 1\nshared_settings: {mutex_pairs: [[a]]}", encoding="utf-8")
    assert not second_panel.import_configuration(bad)
    second_panel.select_rule("label_allowlist")
    assert second_panel.form.editors["allowlist"].toPlainText() == "person\nstudent"
    second_panel.reject()
    assert inspector.configuration.rules["label_allowlist"]["allowlist"] == []
    inspector.set_dataset(first)
    assert inspector.configuration.rules["label_allowlist"]["allowlist"] == ["person", "student"]
    reopened = InspectorWindow(labeling)
    try:
        assert reopened.dataset == first
        assert reopened.configuration.rules["image_bounds"]["tolerance_px"] == 2.5
        assert not reopened.configuration.rules["image_bounds"]["enabled"]
    finally:
        reopened.close()


def test_configuration_save_compiles_the_rules_once(
    labeling, qt_application, tmp_path, monkeypatch,
):
    from anylabeling.services.inspection import configuration

    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(tmp_path)
    inspector.open_rule_configuration()
    panel = inspector.rule_dialog
    compiled = []
    original = configuration.RuleEngine

    def compile_engine(*args, **kwargs):
        engine = original(*args, **kwargs)
        compiled.append(engine)
        return engine

    monkeypatch.setattr(configuration, "RuleEngine", compile_engine)
    panel.save_button.click()
    wait_for(qt_application, lambda: inspector.rule_dialog is None)
    assert compiled == [inspector.engine]


def test_first_n_scan_only_checks_requested_annotation_paths(tmp_path, monkeypatch):
    from anylabeling.services.inspection import scan

    paths = ("a/1.json", "a/2.json", "b/3.json")
    for path in paths:
        annotation = tmp_path / path
        annotation.parent.mkdir(parents=True, exist_ok=True)
        annotation.write_text(json.dumps({"shapes": []}), encoding="utf-8")
    checked = []
    load = scan._load_annotation

    def record(path):
        checked.append(path.relative_to(tmp_path).as_posix())
        return load(path)

    monkeypatch.setattr(scan, "_load_annotation", record)
    session = ScanSession(tmp_path)
    engine = RuleEngine(settings={"json_structure": {}})
    sample = session.scan(engine, limit=2)
    assert [file.relative_path for file in sample.files] == list(paths[:2])
    assert sample.files_total == 2 and not sample.cancelled
    assert sorted(checked) == list(paths[:2])
    assert len(session.scan(engine).files) == 3
    assert sorted(checked) == list(paths)


def test_trials_use_draft_and_keep_disk_and_full_results_intact(
    labeling, qt_application, tmp_path,
):
    first, _ = write_annotation(tmp_path, "a.json", [shape("one", label="student")])
    second, label = write_annotation(tmp_path, "b.json", [shape("two", label="student")])
    write_annotation(tmp_path, "c.json", [shape("three", label="student")])
    assert labeling.load_file(str(second))
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(tmp_path)
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    old_results = tuple(inspector.problem_model.rows)
    inspector.open_rule_configuration()
    panel = inspector.rule_dialog
    panel.select_rule("label_allowlist")
    assert "缺少配置" in panel.rule_info.toPlainText()
    assert "allowlist" in panel.rule_info.toPlainText()
    panel.form.editors["allowlist"].setPlainText("student")
    labeling.canvas.shapes[0].label = "unsaved-label"
    labeling.dirty = True
    original = label.read_bytes()
    panel.trial_current_button.click()
    wait_for(qt_application, lambda: not panel.is_running)
    assert panel.last_trial.files[0].relative_path == "b.json"
    actual = {result.rule_id: result for result in panel.last_trial.files[0].results}
    assert actual["label_allowlist"].status is RuleStatus.HIT
    assert actual["image_bounds"].status is RuleStatus.PASS
    assert "unsaved-label" in panel.trial_output.toPlainText()
    assert label.read_bytes() == original
    assert tuple(inspector.problem_model.rows) == old_results
    panel.sample_count.setValue(1)
    panel.trial_first_button.click()
    wait_for(qt_application, lambda: not panel.is_running)
    assert [file.relative_path for file in panel.last_trial.files] == [
        first.with_suffix(".json").name,
    ]
    actual = {result.rule_id: result for result in panel.last_trial.files[0].results}
    assert actual["label_allowlist"].status is RuleStatus.PASS
    assert inspector.configuration.rules["label_allowlist"]["allowlist"] == []
    assert tuple(inspector.problem_model.rows) == old_results
    panel.reject()
