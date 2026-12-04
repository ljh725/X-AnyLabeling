"""Exercise selection statistics through the canvas and detached sidebar."""

import pytest
from PyQt6 import QtCore

from anylabeling.config import get_config
from anylabeling.resources import resources  # noqa: F401
from anylabeling.views.labeling.shape import Shape
from anylabeling.views.mainwindow import MainWindow
from tests.test_labeling.test_canvas_display_retention import image_path


@pytest.fixture
def view(qt_application, tmp_path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        "auto_save: false\nsystem_clipboard: false\n", encoding="utf-8"
    )
    config = get_config(str(config_file), show_msg=False)
    window = MainWindow(qt_application, config=config)
    widget = window.labeling_widget.view
    window.show()
    assert widget.load_file(image_path(tmp_path, "first.png"))
    widget.toggle_draw_mode(edit=True)
    qt_application.processEvents()
    yield widget
    widget.set_clean()
    window.close()
    qt_application.removeEventFilter(widget)
    window.deleteLater()
    qt_application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def _rectangle(label, x=5):
    shape = Shape(label=label, shape_type="rectangle")
    shape.points = [
        QtCore.QPointF(x, 5),
        QtCore.QPointF(x + 10, 5),
        QtCore.QPointF(x + 10, 15),
        QtCore.QPointF(x, 15),
    ]
    shape.close()
    return shape


def _assert_stats(view, text, tooltip):
    status = view.selection_stats_status
    bar = view._companion_bar
    if bar is None:
        assert status.text() == text
        assert status.toolTip() == tooltip
        assert status.isHidden() == (not text)
        return
    assert status.isHidden()
    details = tooltip.splitlines()[1:]
    assert [bar.selection_rows.item(i).text() for i in range(bar.selection_rows.count())] == details
    total = sum(int(row.rsplit(": ", 1)[1]) for row in details)
    assert bar.selection_heading.text() == (
        bar.tr("Selected {count}").format(count=total)
        if total else bar.tr("No objects selected")
    )


def test_selection_surfaces_follow_canvas_and_object_list(view):
    car, bike = _rectangle("car"), _rectangle("Bike", x=20)
    view.load_shapes([car, bike])
    _assert_stats(view, "", "")
    assert view.selection_stats_status.parent() is view.statusBar()

    view.canvas.select_shapes([car, bike])
    summary = "Selected 2: Bike: 1, car: 1"
    tooltip = "Selected 2 · Categories: 2\nBike: 1\ncar: 1"
    _assert_stats(view, summary, tooltip)
    undo = list(view.canvas.shapes_backups)
    view.companion_bar_action.trigger()
    bar = view._companion_bar
    assert not bar.status_bar.findChildren(type(view.selection_stats_status))
    _assert_stats(view, summary, tooltip)

    view.statusBar().showMessage("Temporary message")
    assert bar.status_bar.currentMessage() == "Temporary message"
    _assert_stats(view, summary, tooltip)
    view.canvas.deselect_shape()
    _assert_stats(view, "", "")
    view.label_list.select_item(view.label_list.find_item_by_shape(car))
    _assert_stats(view, "Selected 1: car: 1", "Selected 1 · Categories: 1\ncar: 1")
    view.label_list.select_item(view.label_list.find_item_by_shape(bike))
    _assert_stats(view, summary, tooltip)

    view.companion_bar_action.trigger()
    assert view._companion_bar is None
    assert view.selection_stats_status.isVisible()
    _assert_stats(view, summary, tooltip)
    assert not view.dirty
    assert view.canvas.shapes_backups == undo
    assert not view.canvas.shapes_redo


@pytest.mark.parametrize("edit_source", ["batch_dialog", "digit"])
def test_relabel_undo_redo_and_switch_image(
    view, tmp_path, monkeypatch, edit_source
):
    shapes = [_rectangle("car", x=5 + 12 * index) for index in range(3)]
    view.load_shapes(shapes)
    view.canvas.select_shapes(shapes)
    view.companion_bar_action.trigger()
    history_size = len(view.canvas.shapes_backups)

    if edit_source == "batch_dialog":
        monkeypatch.setattr(
            view.label_dialog,
            "pop_up",
            lambda **kwargs: ("truck", {}, None, "", False, []),
        )
        monkeypatch.setattr(view.label_dialog, "touched_fields", lambda: {"label"})
        assert view.edit_label()
    else:
        monkeypatch.setattr(
            view,
            "drawing_digit_shortcuts",
            {0: {"label": "truck", "mode": "rectangle"}},
        )
        view.create_digit_mode(0)
    truck_summary = "Selected 3: truck: 3"
    truck_tooltip = "Selected 3 · Categories: 1\ntruck: 3"
    _assert_stats(view, truck_summary, truck_tooltip)
    assert len(view.canvas.shapes_backups) == history_size + 1

    view.undo_shape_edit()
    _assert_stats(view, "Selected 3: car: 3", "Selected 3 · Categories: 1\ncar: 3")
    assert view.canvas.selected_shapes == view.canvas.shapes
    assert all(
        restored is not original
        for restored, original in zip(view.canvas.selected_shapes, shapes)
    )
    assert len(view.canvas.shapes_backups) == history_size
    assert len(view.canvas.shapes_redo) == 1

    view.redo_shape_edit()
    _assert_stats(view, truck_summary, truck_tooltip)
    assert len(view.canvas.shapes_backups) == history_size + 1
    assert not view.canvas.shapes_redo

    view.set_clean()
    assert view.load_file(image_path(tmp_path, "second.png"))
    _assert_stats(view, "", "")
    assert not view.canvas.selected_shapes
    view.companion_bar_action.trigger()
    view.companion_bar_action.trigger()
    _assert_stats(view, "", "")


def test_single_edit_updates_hub_selection(view, monkeypatch):
    shape = _rectangle("car")
    view.load_shapes([shape])
    view.canvas.select_shapes([shape])
    view.companion_bar_action.trigger()
    monkeypatch.setattr(
        view.label_dialog,
        "pop_up",
        lambda **kwargs: ("truck", {}, None, "", False, []),
    )
    view.edit_label()
    _assert_stats(
        view, "Selected 1: truck: 1", "Selected 1 · Categories: 1\ntruck: 1"
    )


def test_stats_after_copy_paste_merge_and_delete(view):
    shapes = [_rectangle("car"), _rectangle("car", x=20)]
    view.load_shapes(shapes)
    view.canvas.select_shapes(shapes)
    view.companion_bar_action.trigger()
    summary = "Selected 2: car: 2"
    tooltip = "Selected 2 · Categories: 1\ncar: 2"
    view.copy_selected_shape()
    _assert_stats(view, summary, tooltip)
    view.paste_selected_shape()
    assert len(view.canvas.shapes) == 4
    _assert_stats(view, summary, tooltip)

    view.union_selection()
    _assert_stats(view, "", "")
    view.canvas.select_shapes([view.canvas.shapes[0]])
    view.delete_selected_shape()
    _assert_stats(view, "", "")


def test_chinese_stats_keep_full_names_in_tooltip(view, qt_application):
    translator = QtCore.QTranslator()
    assert translator.load(":/languages/translations/zh_CN.qm")
    assert qt_application.installTranslator(translator)
    try:
        name = "类别" * 180
        shape = _rectangle(name)
        view.load_shapes([shape])
        view.canvas.select_shapes([shape])
        view.companion_bar_action.trigger()
        _assert_stats(view, f"已选 1 个：{name}: 1", f"已选 1 个（共 1 类）\n{name}: 1")
        bar = view._companion_bar
        assert bar.status_bar.minimumSizeHint().width() < bar.width()
        assert view.statusBar().minimumSizeHint().width() < view.window().width()
    finally:
        qt_application.removeTranslator(translator)
