import base64
import json
import os
from pathlib import Path
from threading import Event
from time import monotonic

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

from anylabeling.config import get_config
from anylabeling.resources import resources
from anylabeling.services.inspection.engine import RuleEngine, RuleStatus
from anylabeling.services.inspection.scan import ScanSession
from anylabeling.views.mainwindow import MainWindow


def shape(identity, label="student", points=None):
    data = {
        "label": label,
        "shape_type": "rectangle",
        "points": points or [[4, 4], [32, 4], [32, 35], [4, 35]],
    }
    if identity is not None:
        data["xanylabeling_shape_id"] = identity
    return data


def write_annotation(root, relative, shapes, *, images=None):
    label = root / relative
    image = (images or root) / Path(relative).with_suffix(".png")
    label.parent.mkdir(parents=True, exist_ok=True)
    image.parent.mkdir(parents=True, exist_ok=True)
    pixels = QtGui.QImage(48, 48, QtGui.QImage.Format.Format_RGB32)
    pixels.fill(QtGui.QColor("#adb7c2"))
    assert pixels.save(str(image))
    label.write_text(json.dumps({
        "version": "4.2.1",
        "imagePath": os.path.relpath(image, label.parent),
        "imageData": None,
        "imageWidth": 48,
        "imageHeight": 48,
        "shapes": shapes,
        "flags": {},
    }), encoding="utf-8")
    return image, label


def wait_for(application, condition, timeout=7):
    end = monotonic() + timeout
    while not condition() and monotonic() < end:
        application.processEvents()
        QtTest.QTest.qWait(5)
    assert condition()


@pytest.fixture(name="labeling")
def inspector_labeling(qt_application, tmp_path):
    config_file = tmp_path / "test-config.yaml"
    config_file.write_text("{}", encoding="utf-8")
    window = MainWindow(qt_application, config=get_config(str(config_file), show_msg=False))
    window.show()
    view = window.labeling_widget.view
    try:
        yield view
    finally:
        if getattr(view, "inspector_window", None) is not None:
            view.inspector_window.stop_scan()
            wait_for(qt_application, lambda: not view.inspector_window.is_scanning)
            view.inspector_window.close()
        view.set_clean()
        window.close()
        qt_application.processEvents()
        window.deleteLater()


def scan(view, application, root, settings=None):
    view.actions.open_inspector.trigger()
    inspector = view.inspector_window
    inspector.set_dataset(root)
    if settings:
        inspector.engine = RuleEngine(settings=settings)
    inspector.start_scan()
    wait_for(application, lambda: not inspector.is_scanning)
    return inspector


def selected_ids(view):
    return [shape.xanylabeling_shape_id for shape in view.canvas.selected_shapes]


def activate_row(inspector, row):
    index = inspector.proxy.index(row, 0)
    assert index.isValid()
    inspector.table.setCurrentIndex(index)
    inspector.table.doubleClicked.emit(index)


def test_saved_batches_reopen_with_scope_findings_and_stage_delta(
    labeling, qt_application, tmp_path,
):
    from anylabeling.views.labeling.inspector.dialog import InspectorWindow

    _, label = write_annotation(tmp_path, "a.json", [shape("x"), shape("y")])
    write_annotation(tmp_path, "b.json", [shape("b")])
    settings = {"duplicate_boxes": {}, "label_allowlist": {}}
    inspector = scan(labeling, qt_application, tmp_path, settings)
    pre = inspector.batch_selector.currentData()
    assert pre
    text = inspector._text
    assert f"{text('Rules checked')} 1/19" in inspector.scan_status.text()
    assert f"{text('Rules not executed')} 18" in inspector.scan_status.text()
    original = inspector.problem_model.rows[0]
    assert original.stable_ids == ("x", "y")

    document = json.loads(label.read_text(encoding="utf-8"))
    document["shapes"][1]["points"] = [[36, 36], [40, 40]]
    label.write_text(json.dumps(document), encoding="utf-8")
    inspector.stage.setCurrentIndex(inspector.stage.findData("post"))
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    post = inspector.batch_selector.currentData()
    assert post != pre
    assert "1 → 0 (-1)" in inspector.scan_status.text()
    assert not inspector.problem_model.rows

    inspector.close()
    reopened = InspectorWindow(labeling)
    labeling.inspector_window = reopened
    reopened.open()
    assert reopened.batch_selector.count() == 2
    assert reopened.batch_selector.currentData() == post
    assert "1 → 0 (-1)" in reopened.scan_status.text()
    reopened.batch_selector.setCurrentIndex(reopened.batch_selector.findData(pre))
    assert reopened.problem_model.rows == [original]
    counts, reasons = reopened.coverage["label_allowlist"]
    assert counts[RuleStatus.NOT_EXECUTED] == 2
    assert any(reason for _, reason in reasons)
    reopened.open_rule_configuration()
    panel = reopened.rule_dialog
    assert panel._coverage["duplicate_boxes"][0][RuleStatus.HIT] == 1
    reopened.batch_selector.setCurrentIndex(reopened.batch_selector.findData(post))
    assert not reopened.problem_model.rows
    assert panel._coverage["duplicate_boxes"][0][RuleStatus.HIT] == 0
    panel.reject()


def test_navigate_sibling_images_outside_current_main_file_list(
    labeling, qt_application, tmp_path,
):
    dataset = tmp_path / "project"
    outside, _ = write_annotation(tmp_path / "outside", "old.json", [shape("old")])
    image, label = write_annotation(
        dataset / "labels", "sub/new.json",
        [shape("new-1"), shape("new-2")], images=dataset / "images",
    )
    doc = json.loads(label.read_text(encoding="utf-8"))
    doc["imagePath"] = image.name
    label.write_text(json.dumps(doc), encoding="utf-8")
    labeling.import_image_folder(str(outside.parent))
    wait_for(qt_application, lambda: labeling.image_path == str(outside))
    assert str(image) not in labeling.fn_to_index

    inspector = scan(labeling, qt_application, dataset, {"duplicate_boxes": {}})
    activate_row(inspector, 0)
    assert inspector.open_annotation_button.isVisible()
    inspector.open_annotation_button.click()
    assert Path(labeling.image_path) == image
    assert Path(labeling.get_label_file()) == label
    assert selected_ids(labeling) == ["new-1", "new-2"]


def test_pre_scan_live_fix_save_and_post_rescan_preserve_batch_evidence(
    labeling, qt_application, tmp_path, monkeypatch,
):
    from anylabeling.services.inspection import scan as inspection_scan

    image, first_label = write_annotation(
        tmp_path, "a.json", [shape("a1"), shape("a2")],
    )
    _, second_label = write_annotation(
        tmp_path, "b.json", [shape("b1"), shape("b2")],
    )
    original_first = first_label.read_bytes()
    original_second = second_label.read_bytes()
    assert labeling.load_file(str(image))
    labeling._config["auto_save"] = False

    loaded_files = []
    original_load = inspection_scan._load_annotation

    def load_annotation(path):
        loaded_files.append(path.name)
        return original_load(path)

    batches = []
    original_scan = ScanSession.scan

    def record_scan(session, *args, **kwargs):
        batch = original_scan(session, *args, **kwargs)
        batches.append(batch)
        return batch

    monkeypatch.setattr(inspection_scan, "_load_annotation", load_annotation)
    monkeypatch.setattr(ScanSession, "scan", record_scan)
    inspector = scan(labeling, qt_application, tmp_path)

    def duplicate_rows():
        return [
            row.annotation for row in inspector.problem_model.rows
            if row.rule_id == "duplicate_boxes"
        ]

    pre, = batches
    assert pre.stage == "pre"
    assert duplicate_rows() == ["a.json", "b.json"]
    assert sum(pre.status_counts.values()) == len(pre.files) * len(pre.rule_ids)
    assert pre.status_counts[RuleStatus.HIT] == 2

    labeling.canvas.select_shapes([labeling.canvas.shapes[1]])
    labeling.delete_selected_shape()
    wait_for(qt_application, lambda: duplicate_rows() == ["b.json"])
    assert inspector.live_status.isVisible()
    assert first_label.read_bytes() == original_first

    labeling.actions.save.trigger()
    wait_for(qt_application, lambda: not inspector.live_status.isVisible())
    assert first_label.read_bytes() != original_first
    assert second_label.read_bytes() == original_second
    inspector.stage.setCurrentIndex(inspector.stage.findData("post"))
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)

    _, post = batches
    assert post.stage == "post" and post.batch_id != pre.batch_id
    assert post.rule_ids == pre.rule_ids
    assert post.status_counts[RuleStatus.HIT] == 1
    assert post.status_counts[RuleStatus.PASS] == pre.status_counts[RuleStatus.PASS]
    assert post.status_counts[RuleStatus.NOT_APPLICABLE] == pre.status_counts[RuleStatus.NOT_APPLICABLE] + 1
    assert pre.status_counts[RuleStatus.HIT] == 2
    assert duplicate_rows() == ["b.json"]
    assert sorted(loaded_files[:2]) == ["a.json", "b.json"]
    assert loaded_files[2:] == ["a.json"]


def test_workflow_action_opens_non_modal_inspector_and_restores_settings(
    labeling, qt_application, tmp_path,
):
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    assert inspector.isVisible() and inspector.isWindow()
    assert inspector.windowModality() is QtCore.Qt.WindowModality.NonModal
    assert not inspector.isModal()
    assert inspector.table.model().columnCount() == 7
    inspector.set_dataset(tmp_path)
    screen = inspector.screen().availableGeometry()
    inspector.resize(screen.width() - 100, screen.height() - 140)
    inspector.move(screen.topLeft() + QtCore.QPoint(40, 50))
    qt_application.processEvents()
    inspector.table.setColumnWidth(2, 240)
    inspector.close()
    assert labeling.window().isVisible()
    assert not inspector.isVisible()

    from anylabeling.views.labeling.inspector.dialog import InspectorWindow

    reopened = InspectorWindow(labeling)
    try:
        reopened.show()
        qt_application.processEvents()
        assert reopened.dataset == tmp_path
        assert reopened.size() == inspector.size()
        assert reopened.pos() == inspector.pos()
        assert reopened.table.columnWidth(2) == 240
    finally:
        reopened.close()


def test_same_named_images_pair_navigation_focus_and_keyboard(
    labeling, qt_application, tmp_path,
):
    a, _ = write_annotation(tmp_path, "left/same.json", [shape("a-1"), shape("a-2")])
    b, _ = write_annotation(tmp_path, "right/same.json", [shape("b-1"), shape("b-2")])
    inspector = scan(labeling, qt_application, tmp_path, {"duplicate_boxes": {}})
    assert inspector.proxy.rowCount() == 2
    inspector.table.sortByColumn(2, QtCore.Qt.SortOrder.AscendingOrder)
    assert [inspector.proxy.index(row, 2).data() for row in range(2)] == [
        "left/same.png", "right/same.png",
    ]
    activate_row(inspector, 0)
    assert Path(labeling.image_path) == a
    assert selected_ids(labeling) == ["a-1", "a-2"]
    inspector.details_toggle.setChecked(True)
    assert "[a-1] / student [a-2]" in inspector.details.toPlainText()
    assert "exact_coordinates" in inspector.details.toPlainText()
    assert "edge_tolerance_px" in inspector.details.toPlainText()

    QtTest.QTest.keyClick(inspector.table, QtCore.Qt.Key.Key_Down)
    QtTest.QTest.keyClick(inspector.table, QtCore.Qt.Key.Key_Return)
    assert Path(labeling.image_path) == b
    assert selected_ids(labeling) == ["b-1", "b-2"]
    wait_for(qt_application, lambda: inspector.table.hasFocus())
    inspector.back_button.click()
    assert Path(labeling.image_path) == a
    assert selected_ids(labeling) == ["a-1", "a-2"]
    assert inspector.table.currentIndex().row() == 0


def test_filters_and_ignore_persist_across_rescans_and_pair_order_changes(
    labeling, qt_application, tmp_path, monkeypatch,
):
    _, first = write_annotation(tmp_path, "left/same.json", [shape("a"), shape("b")])
    write_annotation(tmp_path, "right/same.json", [shape("a"), shape("b")])
    inspector = scan(labeling, qt_application, tmp_path, {"duplicate_boxes": {}})
    inspector.image_filter.setText("left/")
    inspector.object_filter.setText("b")
    inspector.rule_filter.setText("duplicate_boxes")
    inspector.severity_filter.setCurrentIndex(inspector.severity_filter.findData("red"))
    assert inspector.proxy.rowCount() == 1
    inspector.object_filter.setText("missing-id")
    assert inspector.proxy.rowCount() == 0
    inspector.object_filter.setText("b")
    inspector.table.selectRow(0)
    dialogs = []

    def choose(*args, **kwargs):
        dialogs.append(args[3])
        return args[3][0], True

    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", choose)
    inspector.ignore_button.click()
    assert len(dialogs[0]) == 2
    assert inspector.proxy.rowCount() == 0
    saved = json.loads(first.read_text(encoding="utf-8"))
    saved["shapes"].reverse()
    first.write_text(json.dumps(saved), encoding="utf-8")
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    assert inspector.proxy.rowCount() == 0
    inspector.status_filter.setCurrentIndex(inspector.status_filter.findData("ignored"))
    assert inspector.proxy.rowCount() == 1
    assert dialogs[0][0] in inspector.proxy.index(0, 5).data()
    inspector.image_filter.setText("right/")
    assert inspector.proxy.rowCount() == 0
    inspector.status_filter.setCurrentIndex(inspector.status_filter.findData("pending"))
    assert inspector.proxy.rowCount() == 1

    inspector.close()
    from anylabeling.views.labeling.inspector.dialog import InspectorWindow

    new_window = InspectorWindow(labeling, engine=inspector.engine)
    try:
        new_window.set_dataset(tmp_path)
        new_window.start_scan()
        wait_for(qt_application, lambda: not new_window.is_scanning)
        assert new_window.proxy.rowCount() == 1
        new_window.status_filter.setCurrentIndex(new_window.status_filter.findData("ignored"))
        assert new_window.proxy.rowCount() == 1
        assert new_window.proxy.index(0, 2).data() == "left/same.png"
        other_project = tmp_path / "different-project"
        write_annotation(other_project, "left/same.json", [shape("a"), shape("b")])
        new_window.set_dataset(other_project)
        new_window.start_scan()
        wait_for(qt_application, lambda: not new_window.is_scanning)
        assert new_window.proxy.rowCount() == 1
    finally:
        new_window.close()


def test_navigation_uses_normal_save_prompt_and_cancel_keeps_source(
    labeling, qt_application, tmp_path, monkeypatch,
):
    a, a_label = write_annotation(tmp_path, "a.json", [shape("lead"), shape("source")])
    b, _ = write_annotation(tmp_path, "b.json", [shape("b-1"), shape("b-2")])
    labeling.import_image_folder(str(tmp_path))
    wait_for(qt_application, lambda: labeling.image_path and str(b) in labeling.fn_to_index)
    assert Path(labeling.image_path) == a
    labeling._config["auto_save"] = False
    labeling.canvas.select_shapes([labeling.canvas.shapes[0]])
    labeling.delete_selected_shape()
    assert labeling.dirty
    inspector = scan(labeling, qt_application, tmp_path, {"duplicate_boxes": {}})
    inspector.image_filter.setText("b.png")
    choices = iter([
        QtWidgets.QMessageBox.StandardButton.Cancel,
        QtWidgets.QMessageBox.StandardButton.Save,
    ])
    prompts = []

    def answer(*args):
        prompts.append(args[1])
        return next(choices)

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", answer)
    activate_row(inspector, 0)
    assert Path(labeling.image_path) == a and labeling.dirty
    assert labeling.file_list_widget.currentItem().text() == str(a)
    assert len(json.loads(a_label.read_text(encoding="utf-8"))["shapes"]) == 2
    activate_row(inspector, 0)
    assert Path(labeling.image_path) == b and not labeling.dirty
    assert labeling.file_list_widget.currentItem().text() == str(b)
    assert selected_ids(labeling) == ["b-1", "b-2"]
    assert len(json.loads(a_label.read_text(encoding="utf-8"))["shapes"]) == 1
    assert len(prompts) == 2


def test_ignore_survives_an_image_reference_change_and_legacy_settings(
    labeling, tmp_path,
):
    from dataclasses import replace

    from anylabeling.services.inspection.rules import Issue
    from anylabeling.views.labeling.inspector.results import (
        IgnoreStore, IssueRow, ProblemModel, _digest, project_key,
    )

    path = "nested/a.json"
    rule_id = "json_structure"
    row = IssueRow(
        path, "old.png", rule_id, "Structure", "red", Issue("broken"),
        frozenset(),
    )
    settings = labeling.settings
    old_key = _digest(("old.png", rule_id, []))
    prefix = f"inspector/ignored/{project_key(tmp_path)}"
    settings.setValue(f"{prefix}/{old_key}", "normal")
    store = IgnoreStore(settings, tmp_path)
    model = ProblemModel(str)
    model.reset(store)
    model.append([row])
    assert store.reason(row) == "normal"

    changed = replace(row, image="new.png")
    other = replace(row, annotation="elsewhere/a.json", image="new.png")
    reopened = IgnoreStore(settings, tmp_path)
    assert reopened.reason(changed) == "normal"
    assert reopened.reason(other) is None
    assert reopened.set_reason(changed, None)
    assert reopened.reason(row) is None


def test_discard_restores_scan_rows_arriving_during_a_draft(qt_application):
    from anylabeling.services.inspection.rules import Issue
    from anylabeling.views.labeling.inspector.results import IssueRow, ProblemModel

    path = "nested/a.json"
    scanned = IssueRow(
        path, "a.png", "image_bounds", "Bounds", "red", Issue("scanned"), frozenset(),
    )
    draft = IssueRow(
        path, "a.png", "image_bounds", "Bounds", "red", Issue("draft"), frozenset(),
    )
    model = ProblemModel(str)
    model.apply_recheck(path, [draft], unsaved=True)
    model.append([scanned])
    assert model.rows == [draft]
    model.discard_draft()
    assert model.rows == [scanned]


def test_delete_first_shape_then_navigate_100_original_results(
    labeling, qt_application, tmp_path, monkeypatch,
):
    outside = [[-2, 4], [32, 4], [32, 35], [-2, 35]]
    a, label = write_annotation(tmp_path, "a/same.json", [shape("lead")] + [
        shape(f"target-{index:03}", points=outside) for index in range(100)
    ])
    b, _ = write_annotation(tmp_path, "b/same.json", [shape("other", points=outside)])
    assert labeling.load_file(str(a))
    labeling._config["auto_save"] = True
    inspector = scan(labeling, qt_application, tmp_path, {"image_bounds": {}})
    inspector.image_filter.setText("a/")
    inspector.table.sortByColumn(3, QtCore.Qt.SortOrder.AscendingOrder)
    assert inspector.proxy.rowCount() == 100
    labeling.canvas.select_shapes([labeling.canvas.shapes[0]])
    labeling.delete_selected_shape()
    assert not labeling.dirty
    stored = json.loads(label.read_text(encoding="utf-8"))
    assert len(stored["shapes"]) == 100
    assert stored["shapes"][0]["xanylabeling_shape_id"] == "target-000"

    def unexpected_prompt(*args):
        pytest.fail("Navigation prompted after automatic save")

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", unexpected_prompt)
    assert labeling.load_file(str(b))
    for index in range(100):
        activate_row(inspector, index)
        assert Path(labeling.image_path) == a
        assert selected_ids(labeling) == [f"target-{index:03}"]


def test_navigation_with_separate_image_and_output_directories(
    labeling, qt_application, tmp_path,
):
    annotations, images = tmp_path / "labels", tmp_path / "images"
    image, _ = write_annotation(annotations, "sample.json", [
        shape("first"), shape("second"),
    ], images=images)
    labeling.output_dir = str(annotations)
    inspector = scan(labeling, qt_application, annotations, {"duplicate_boxes": {}})
    activate_row(inspector, 0)
    assert Path(labeling.image_path) == image
    assert selected_ids(labeling) == ["first", "second"]


def test_open_exact_scanned_annotation_from_another_output_directory(
    labeling, qt_application, tmp_path, monkeypatch,
):
    root = tmp_path / "dataset"
    image, target = write_annotation(root, "nested/sample.json", [
        shape("target-first"), shape("target-second"),
    ], images=tmp_path / "images")
    _, other = write_annotation(root, "sample.json", [shape("wrong")])
    other_content = other.read_bytes()
    labeling.output_dir = str(root)
    assert labeling.load_file(str(image))
    assert labeling.canvas.shapes[0].xanylabeling_shape_id == "wrong"
    inspector = scan(labeling, qt_application, root, {"duplicate_boxes": {}})

    labeling._config["auto_save"] = False
    labeling.set_dirty()
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "question",
        lambda *args: QtWidgets.QMessageBox.StandardButton.Cancel,
    )
    activate_row(inspector, 0)
    assert inspector.open_annotation_button.isVisible()
    inspector.open_annotation_button.click()
    assert Path(labeling.get_label_file()) == other
    assert labeling.dirty
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "question",
        lambda *args: QtWidgets.QMessageBox.StandardButton.Discard,
    )
    inspector.open_annotation_button.click()
    assert Path(labeling.get_label_file()) == target
    assert Path(labeling.image_path) == image
    assert selected_ids(labeling) == ["target-first", "target-second"]
    assert not inspector.open_annotation_button.isVisible()
    assert labeling.output_dir == str(root)

    labeling._config["auto_save"] = True
    labeling.canvas.select_shapes([labeling.canvas.shapes[0]])
    labeling.delete_selected_shape()
    assert other.read_bytes() == other_content
    assert [s["xanylabeling_shape_id"] for s in json.loads(
        target.read_text(encoding="utf-8")
    )["shapes"]] == ["target-second"]


def test_brush_mode_rejects_navigation_before_touching_the_current_image(
    labeling, qt_application, tmp_path, monkeypatch,
):
    a, _ = write_annotation(tmp_path, "a.json", [shape("source")])
    write_annotation(tmp_path, "b.json", [shape("b-1"), shape("b-2")])
    assert labeling.load_file(str(a))
    inspector = scan(labeling, qt_application, tmp_path, {"duplicate_boxes": {}})
    prompts = []
    with monkeypatch.context() as patch:
        patch.setattr(labeling.canvas, "is_brush_mode", True)
        patch.setattr(labeling, "may_continue", lambda: not prompts.append(True))
        activate_row(inspector, 0)
        assert labeling.canvas.is_brush_mode
    assert not prompts
    assert Path(labeling.image_path) == a
    assert inspector.notice.text() == inspector._text(
        "Finish the current brush edit before locating a finding."
    )


def test_duplicate_serialized_ids_never_select_the_wrong_canvas_object(
    labeling, qt_application, tmp_path,
):
    outside = [[-2, 4], [32, 4], [32, 35], [-2, 35]]
    image, _ = write_annotation(tmp_path, "sample.json", [
        shape("repeated"), shape("repeated", points=outside),
    ])
    inspector = scan(labeling, qt_application, tmp_path, {"image_bounds": {}})
    assert inspector.proxy.rowCount() == 1
    activate_row(inspector, 0)
    assert Path(labeling.image_path) == image
    assert not selected_ids(labeling)
    assert inspector.notice.isVisible()
    assert not inspector.ignore_button.isEnabled()


def test_inspector_close_requests_stop_without_closing_labeling(
    labeling, qt_application, tmp_path, monkeypatch,
):
    write_annotation(tmp_path, "sample.json", [shape("first"), shape("second")])
    entered, finish = Event(), Event()
    original = ScanSession._scan_file

    def pause_worker(self, *args):
        entered.set()
        finish.wait(5)
        return original(self, *args)

    monkeypatch.setattr(ScanSession, "_scan_file", pause_worker)
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(tmp_path)
    inspector.start_scan()
    try:
        wait_for(qt_application, entered.is_set)
        inspector.close()
        assert not inspector.isVisible()
        assert labeling.window().isVisible()
        assert inspector.is_scanning
    finally:
        finish.set()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    assert inspector.proxy.rowCount() == 0

    entered.clear()
    finish.clear()
    labeling.actions.open_inspector.trigger()
    inspector.start_scan()
    main = labeling.window()
    try:
        wait_for(qt_application, entered.is_set)
        assert not main.close()
        assert main.isVisible()
    finally:
        finish.set()
    wait_for(qt_application, lambda: not main.isVisible())
    assert not inspector.is_scanning and not inspector.isVisible()


def test_embedded_image_navigation_and_malformed_annotation_preflight(
    labeling, qt_application, tmp_path, monkeypatch,
):
    image, annotation = write_annotation(
        tmp_path, "embedded.json", [shape("first"), shape("second")],
    )
    doc = json.loads(annotation.read_text(encoding="utf-8"))
    doc["imageData"] = base64.b64encode(image.read_bytes()).decode("ascii")
    annotation.write_text(json.dumps(doc), encoding="utf-8")
    embedded_root = tmp_path / "embedded-project"
    embedded_root.mkdir()
    annotation = annotation.rename(embedded_root / annotation.name)
    broken_image, broken = write_annotation(
        embedded_root, "broken.json", [shape("other")],
    )
    broken.write_text("{broken", encoding="utf-8")
    inspector = scan(labeling, qt_application, embedded_root, {
        "duplicate_boxes": {}, "json_structure": {},
    })

    inspector.rule_filter.setText("duplicate_boxes")
    activate_row(inspector, 0)
    assert Path(labeling.filename) == annotation
    assert selected_ids(labeling) == ["first", "second"]

    def fail_if_loading(*args):
        pytest.fail("A malformed annotation reached the native loader")

    monkeypatch.setattr(labeling, "load_file", fail_if_loading)
    inspector.rule_filter.setText("json_structure")
    activate_row(inspector, 0)
    assert broken_image.is_file()
    assert Path(labeling.filename) == annotation
    assert selected_ids(labeling) == ["first", "second"]
    assert inspector.notice.isVisible()
