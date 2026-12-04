"""Verify Alt-drag selection in the real labeling window."""

import pytest
from PyQt6 import QtCore, QtTest

from anylabeling.config import get_config
from anylabeling.resources import resources  # noqa: F401
from anylabeling.views.mainwindow import MainWindow
from tests.test_canvas.test_alt_freehand_selection import ALT, freehand
from tests.test_canvas.test_marquee_selection import rectangle
from tests.test_labeling.test_canvas_display_retention import image_path


@pytest.fixture
def window(qt_application, tmp_path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text("{}", encoding="utf-8")
    config = get_config(str(config_file), show_msg=False)
    widget = MainWindow(qt_application, config=config)
    widget.resize(1400, 900)
    widget.show()
    qt_application.processEvents()
    yield widget
    view = widget.labeling_widget.view
    view.dirty = False
    widget.close()
    qt_application.removeEventFilter(view)
    widget.deleteLater()
    qt_application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def test_freehand_switches_modes_and_updates_selection_only(
    window, qt_application, tmp_path, monkeypatch
):
    view = window.labeling_widget.view
    path = image_path(tmp_path, "freehand.png", size=(240, 200))
    assert view.load_file(path)
    view.set_zoom(100)
    first = rectangle(45, 50, 70, 70)
    second = rectangle(100, 80, 125, 105)
    outside = rectangle(170, 145, 190, 165)
    shapes = [first, second, outside]
    view.load_shapes(shapes, update_last_label=False)
    view.toggle_draw_mode(edit=True)
    canvas = view.canvas
    window.activateWindow()
    canvas.setFocus()
    qt_application.processEvents()
    assert canvas.hasFocus()

    view._config["auto_save"] = True
    saves = []
    monkeypatch.setattr(
        view,
        "save_labels",
        lambda *args, **kwargs: saves.append((args, kwargs)),
    )
    view.dirty = False
    original = [shape.to_dict() for shape in shapes]
    undo = list(canvas.shapes_backups)
    redo = list(canvas.shapes_redo)
    display = view._rectangle_center_enable_action
    assert not display.isChecked()

    for expected, points in (
        ([first], [(20, 60), (80, 60)]),
        (
            [first, second],
            [(80, 60), (145, 60), (145, 125), (80, 125), (80, 66)],
        ),
        (shapes, [(160, 155), (210, 155)]),
    ):
        assert canvas.rectangle_center_markers.preferences.enabled == (
            len(expected) == 2
        )
        QtTest.QTest.keyPress(canvas, QtCore.Qt.Key.Key_Alt, ALT)
        freehand(canvas, *points)
        QtTest.QTest.keyRelease(canvas, QtCore.Qt.Key.Key_Alt)
        qt_application.processEvents()
        assert canvas.hasFocus()
        assert canvas.selected_shapes == expected
        assert [
            item.shape() for item in view.label_list.selected_items()
        ] == expected
        assert view.actions.delete.isEnabled()
        assert view.actions.copy.isEnabled()
        assert view.actions.edit.isEnabled()
        if expected != shapes:
            display.trigger()

    assert not view.dirty
    assert saves == []
    assert [shape.to_dict() for shape in shapes] == original
    assert canvas.shapes_backups == undo
    assert canvas.shapes_redo == redo
