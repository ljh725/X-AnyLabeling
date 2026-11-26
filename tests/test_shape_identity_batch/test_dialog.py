"""Exercise Shape ID manager entry points and annotation synchronization."""

from pathlib import Path
from threading import Event
from time import monotonic

import pytest
from PyQt6 import QtGui, QtTest, QtWidgets

from anylabeling.annotation_schema import SHAPE_ID_FIELD
from anylabeling.config import get_config
from anylabeling.resources import resources
from anylabeling.views.labeling.widgets import shape_id_dialog
from anylabeling.views.mainwindow import MainWindow

from .test_backfill import _read_shapes, _shape, _write


@pytest.fixture
def labeling(qt_application, tmp_path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text("auto_save: false\n", encoding="utf-8")
    window = MainWindow(
        qt_application,
        config=get_config(str(config_file), show_msg=False),
    )
    window.show()
    view = window.labeling_widget.view
    try:
        yield view
    finally:
        view.set_clean()
        window.close()
        _wait_for(lambda: not window.isVisible())
        window.deleteLater()


def _wait_for(condition, timeout=5):
    deadline = monotonic() + timeout
    while not condition() and monotonic() < deadline:
        QtTest.QTest.qWait(10)
    assert condition()


def _open_annotation(view, root):
    images = root / "images"
    images.mkdir()
    image_path = images / "a.png"
    image = QtGui.QImage(48, 48, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("white"))
    assert image.save(str(image_path))
    label_path = Path(
        _write(root / "labels", "a.json", [_shape()], image="../images/a.png")
    )
    assert view.load_file(str(image_path), annotation_path=str(label_path))
    return label_path


@pytest.mark.parametrize("custom_field", [False, True])
def test_menu_run_reloads_current_annotation(labeling, tmp_path, custom_field):
    label_path = _open_annotation(labeling, tmp_path)
    shape = labeling.canvas.shapes[0]
    transient_id = shape.xanylabeling_shape_id

    labeling.actions.open_shape_id_manager.trigger()
    dialog = labeling._shape_id_dialog
    assert dialog.isVisible()
    assert Path(dialog.directory_input.text()) == label_path.parent
    labeling.actions.open_shape_id_manager.trigger()
    assert labeling._shape_id_dialog is dialog

    field = "custom_id" if custom_field else SHAPE_ID_FIELD
    dialog.id_field_input.setText(field)
    dialog.run_button.click()
    _wait_for(lambda: dialog.last_report is not None and not dialog.is_running)

    assert dialog.last_report.ids_assigned == 1
    stored = _read_shapes(label_path)[0][field]
    loaded = labeling.canvas.shapes[0]
    assert stored != transient_id
    assert loaded.to_dict()[field] == stored
    assert labeling.canvas.shapes_backups[-1][0].to_dict()[field] == stored
    assert labeling.save_labels(str(label_path))
    assert _read_shapes(label_path)[0][field] == stored


def test_inspector_passes_selected_dataset(labeling, tmp_path):
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(dataset)
    inspector.shape_id_button.click()
    dialog = labeling._shape_id_dialog
    assert dialog.isVisible()
    assert Path(dialog.directory_input.text()) == dataset


@pytest.mark.parametrize(
    "answer",
    [
        QtWidgets.QMessageBox.StandardButton.Cancel,
        QtWidgets.QMessageBox.StandardButton.Discard,
        QtWidgets.QMessageBox.StandardButton.Save,
    ],
)
def test_dirty_annotation_follows_existing_save_prompt(
    labeling, tmp_path, monkeypatch, answer
):
    label_path = _open_annotation(labeling, tmp_path)
    labeling.canvas.shapes[0].label = "draft"
    labeling.set_dirty()
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: answer)
    labeling.actions.open_shape_id_manager.trigger()
    dialog = labeling._shape_id_dialog
    dialog.run_button.click()

    if answer == QtWidgets.QMessageBox.StandardButton.Cancel:
        assert not dialog.is_running
        assert dialog.last_report is None
        assert labeling.dirty
        assert labeling.canvas.shapes[0].label == "draft"
        assert SHAPE_ID_FIELD not in _read_shapes(label_path)[0]
        return

    _wait_for(lambda: dialog.last_report is not None and not dialog.is_running)
    assert not labeling.dirty
    saved = _read_shapes(label_path)[0]
    expected = (
        "draft"
        if answer == QtWidgets.QMessageBox.StandardButton.Save
        else "obj"
    )
    assert saved["label"] == labeling.canvas.shapes[0].label == expected
    assert saved[SHAPE_ID_FIELD] == labeling.canvas.shapes[0].xanylabeling_shape_id


@pytest.mark.parametrize("close_method", ["dialog", "escape", "application"])
def test_close_waits_for_worker(labeling, tmp_path, monkeypatch, close_method):
    started = Event()
    release = Event()
    actual_backfill = shape_id_dialog.backfill_shape_identities

    def finish_after_stop(*args, **kwargs):
        started.set()
        assert release.wait(5)
        assert kwargs["cancelled"]()
        return actual_backfill(*args, **kwargs)

    monkeypatch.setattr(
        shape_id_dialog, "backfill_shape_identities", finish_after_stop
    )
    labeling.open_shape_id_manager(dataset_root=tmp_path)
    dialog = labeling._shape_id_dialog
    dialog.run_button.click()
    try:
        _wait_for(started.is_set)
        if close_method == "application":
            assert not labeling.window().close()
        elif close_method == "escape":
            dialog.reject()
        else:
            assert not dialog.close()
        assert dialog.isVisible()
        assert not dialog.stop_button.isEnabled()
    finally:
        release.set()
    _wait_for(lambda: labeling._shape_id_dialog is None)
