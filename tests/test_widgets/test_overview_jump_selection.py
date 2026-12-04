"""Exercise precise overview navigation and refresh through a real window."""

import json
from pathlib import Path

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
from PyQt6.QtCore import Qt

from anylabeling.views.labeling.shape_filter import StatsFilterCriteria
from anylabeling.views.labeling.widgets import overview_dialog
from anylabeling.views.labeling.widgets.overview_dialog import TAB_IMAGES, TAB_OBJECTS
from tests.test_widgets.test_overview_dialog import (
    _click_cell, _install_list, _wait, view,
)


def _rectangle(label, x, y, **fields):
    return {
        "label": label, "shape_type": "rectangle",
        "points": [[x, y], [x + 24, y], [x + 24, y + 24], [x, y + 24]],
        "group_id": None, "description": "", "flags": {}, **fields,
    }


def _write_image(path, shapes):
    image = QtGui.QImage(1600, 1200, QtGui.QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    assert image.save(str(path))
    path.with_suffix(".json").write_text(json.dumps({
        "version": "4.2.1", "imagePath": path.name, "imageData": None,
        "imageWidth": 1600, "imageHeight": 1200, "flags": {}, "shapes": shapes,
    }), encoding="utf-8")


def _prepare(view, app, tmp_path, extra_objects=0):
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    shapes = [
        _rectangle("aardvark", 30, 40), _rectangle("person", 220, 130),
        _rectangle("person", 1450, 1090), _rectangle("car", 1456, 1096),
    ]
    for index in range(extra_objects):
        shapes.append(_rectangle("person", 120, 140, group_id=index + 1))
    _write_image(first, shapes)
    _write_image(second, [
        {"label": "bicycle", "shape_type": "polygon", "points": [[12, 18], [30, 21], [24, 48]]},
        *[_rectangle("person", 145, 140) for _ in range(3)],
    ])
    paths = str(first), str(second)
    _install_list(view, paths)
    view.jump_and_select_from_overview(paths[0])
    view.overview()
    dialog = view._overview_dialog
    _wait(app, lambda: dialog.export_button.isEnabled())
    return dialog, paths


def _record_index(proxy, path, shape_index=None):
    for row in range(proxy.rowCount()):
        index = proxy.index(row, 0)
        item = proxy.record_at(index)
        if item.image_path == path and (
            shape_index is None or shape_index == item.shape_index
        ):
            return index
    pytest.fail(f"No displayed row for {path} / {shape_index}")


def _object_click(dialog, app, path, index):
    dialog.tab_widget.setCurrentIndex(TAB_OBJECTS)
    app.processEvents()
    _click_cell(dialog.object_table, _record_index(dialog.object_proxy, path, index))


def _select_records(dialog, *targets):
    selection = dialog.object_table.selectionModel()
    selection.clearSelection()
    flags = QtCore.QItemSelectionModel.SelectionFlag
    for path, index in targets:
        selection.select(_record_index(dialog.object_proxy, path, index), flags.Select | flags.Rows)


def _selected_in_list(view):
    return [item.shape() for item in view.label_list.selected_items()]


def test_image_and_object_double_click_and_local_arrow_keys(view, qt_application, tmp_path):
    dialog, (first, second) = _prepare(view, qt_application, tmp_path)
    dialog.tab_widget.setCurrentIndex(TAB_IMAGES)
    _click_cell(dialog.image_table, _record_index(dialog.image_proxy, second))
    assert view.filename == second
    assert not view.canvas.selected_shapes

    view.toggle_draw_mode(edit=False, create_mode="rectangle")
    assert view.canvas.drawing()
    _object_click(dialog, qt_application, second, 0)
    target = view.canvas.shapes[0]
    assert not view.canvas.drawing()
    assert view.canvas.selected_shapes == _selected_in_list(view) == [target]
    assert target.label == "bicycle"

    dialog.activateWindow()
    dialog.object_table.setFocus()
    qt_application.processEvents()
    index = _record_index(dialog.object_proxy, first, 0)
    dialog.object_table.setCurrentIndex(index)
    QtTest.QTest.keyClick(dialog.object_table, Qt.Key.Key_Down)
    assert dialog.object_table.currentIndex().row() == index.row() + 1
    assert view.filename == second
    assert view.canvas.selected_shapes == [target]


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_keyboard_batch_button_and_cross_image_guard(view, qt_application, tmp_path, monkeypatch, key):
    dialog, (first, second) = _prepare(view, qt_application, tmp_path)
    notices = []
    monkeypatch.setattr(dialog, "_show_notice", notices.append)
    dialog.tab_widget.setCurrentIndex(TAB_OBJECTS)
    assert not dialog.jump_button.isEnabled()
    _select_records(dialog, (second, 1), (second, 2), (second, 3))
    assert dialog.jump_button.isEnabled()
    dialog.activateWindow()
    dialog.object_table.setFocus()
    qt_application.processEvents()
    QtTest.QTest.keyClick(dialog.object_table, key)
    assert view.filename == second
    assert view.canvas.selected_shapes == view.canvas.shapes[1:4]
    assert set(_selected_in_list(view)) == set(view.canvas.shapes[1:4])
    assert len({id(shape) for shape in view.canvas.selected_shapes}) == 3

    _select_records(dialog, (first, 0), (first, 1))
    dialog.jump_button.click()
    assert view.filename == first
    assert view.canvas.selected_shapes == view.canvas.shapes[:2]
    _select_records(dialog, (first, 0), (second, 0))
    dialog.jump_button.click()
    assert "same image" in notices[-1]
    assert view.filename == first
    assert view.canvas.selected_shapes == view.canvas.shapes[:2]


def test_cancelling_unsaved_prompt_keeps_image_and_selection(view, qt_application, tmp_path, monkeypatch):
    dialog, (first, second) = _prepare(view, qt_application, tmp_path)
    original = view.canvas.shapes[0]
    view.canvas.select_shapes([original])
    view.set_dirty()
    prompts = []
    def cancel(*args):
        prompts.append(args)
        return QtWidgets.QMessageBox.StandardButton.Cancel
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", cancel)
    _object_click(dialog, qt_application, second, 0)
    assert len(prompts) == 1
    assert view.filename == first and view.dirty
    assert view.file_list_widget.currentRow() == 0
    assert view.canvas.selected_shapes == [original]


def test_stale_index_recovers_after_delete_and_deleted_target_is_cleared(
    view, qt_application, tmp_path, monkeypatch
):
    dialog, (first, _) = _prepare(view, qt_application, tmp_path)
    notices = []
    monkeypatch.setattr(dialog, "_show_notice", notices.append)
    deleted, target = view.canvas.shapes[:2]
    view.canvas.select_shapes([deleted])
    view.delete_selected_shape()
    view.save_file()
    assert view.canvas.shapes[0] is target

    _object_click(dialog, qt_application, first, 1)
    assert view.canvas.selected_shapes == [target]
    assert not notices
    _object_click(dialog, qt_application, first, 0)
    assert not view.canvas.selected_shapes and not _selected_in_list(view)
    assert "Refresh Current Image" in notices[-1]
    _select_records(dialog, (first, 0), (first, 1))
    dialog.jump_button.click()
    assert view.canvas.selected_shapes == [target]
    assert "Skipped 1" in notices[-1]


@pytest.mark.parametrize("mode", ["dim", "hide"])
def test_jumps_reveal_targets_through_filters_and_manual_hiding(view, qt_application, tmp_path, mode):
    dialog, (first, _) = _prepare(view, qt_application, tmp_path)
    target = view.canvas.shapes[0]
    view.set_active_label_filters({"person"})
    view.set_shape_filter_mode(mode)
    if mode == "dim":
        assert view.canvas.is_dimmed(target)
    else:
        assert not view.canvas.is_visible(target)
        view._toggle_stats_filter(StatsFilterCriteria(label="person"))
        view.set_label_visibility(target.label, False)
        view._manually_hidden_shapes.add(target)
        view._apply_shape_filter_visibility()
    _object_click(dialog, qt_application, first, 0)
    assert view.canvas.is_visible(target)
    assert not view.canvas.is_dimmed(target)
    assert target not in view._manually_hidden_shapes
    assert view.canvas.selected_shapes == _selected_in_list(view) == [target]
    assert target.xanylabeling_shape_id in view._temp_exempt_shapes
    view.clear_shape_filters()
    assert target.xanylabeling_shape_id not in view._temp_exempt_shapes
    if mode == "hide":
        assert not view.label_info[target.label]["visible"]
        assert not view.canvas.is_visible(target)


@pytest.mark.parametrize("navigation", ["direct", "traditional"])
def test_zoomed_jump_pans_once_and_keeps_zoom(view, qt_application, tmp_path, navigation):
    dialog, (first, _) = _prepare(view, qt_application, tmp_path)
    view.canvas.wheel_navigation_mode = navigation
    view.set_zoom(300)
    view.canvas.pan_offset = QtCore.QPointF()
    area = view._canvas_scroll_area
    area.horizontalScrollBar().setValue(0)
    area.verticalScrollBar().setValue(0)
    qt_application.processEvents()
    target, neighbor = view.canvas.shapes[2:4]

    def is_in_view(shape):
        visible = QtCore.QRectF(area.viewport().rect()).translated(-QtCore.QPointF(view.canvas.pos()))
        return visible.intersects(view.canvas._image_to_widget_transform().mapRect(shape.bounding_rect()))

    def position():
        return area.horizontalScrollBar().value(), area.verticalScrollBar().value(), QtCore.QPointF(view.canvas.pan_offset)

    assert not is_in_view(target)
    before = position()
    _object_click(dialog, qt_application, first, 2)
    assert view.canvas.scale == 3.0 and view.zoom_widget.value() == 300
    assert is_in_view(target) and view.canvas.selected_shapes == [target]
    after = position()
    assert after != before
    assert is_in_view(neighbor)
    _object_click(dialog, qt_application, first, 3)
    assert view.canvas.scale == 3.0
    assert position() == after
    assert view.canvas.selected_shapes == [neighbor]


def test_refresh_saves_once_reads_one_image_and_preserves_table_state(
    view, qt_application, tmp_path, monkeypatch
):
    dialog, (first, second) = _prepare(view, qt_application, tmp_path, extra_objects=60)
    old = dialog._snapshot
    dialog.tab_widget.setCurrentIndex(TAB_OBJECTS)
    dialog.object_filters.labels.set_selection(("person",))
    dialog.object_table.sortByColumn(4, Qt.SortOrder.DescendingOrder)
    dynamic_header = "Label: person"
    dialog.image_table.sortByColumn(dialog.image_model.headers.index(dynamic_header), Qt.SortOrder.DescendingOrder)
    dialog.object_table.setColumnWidth(8, 900)
    qt_application.processEvents()
    horizontal = dialog.object_table.horizontalScrollBar()
    vertical = dialog.object_table.verticalScrollBar()
    horizontal.setValue(60)
    vertical.setValue(8)
    scroll = horizontal.value(), vertical.value()
    assert scroll == (60, 8)

    target = view.canvas.shapes[0]
    view.canvas.select_shapes([target])
    view.delete_selected_shape()
    assert view.dirty
    reads = []
    scan = overview_dialog.scan_single_image_record
    def read(path, *args, **kwargs):
        reads.append(path)
        return scan(path, *args, **kwargs)
    monkeypatch.setattr(overview_dialog, "scan_single_image_record", read)
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "question", lambda *_: QtWidgets.QMessageBox.StandardButton.Cancel,
    )
    dialog.refresh_button.click()
    assert view.dirty and not reads and dialog._snapshot is old

    monkeypatch.setattr(
        QtWidgets.QMessageBox, "question", lambda *_: QtWidgets.QMessageBox.StandardButton.Save,
    )
    dialog.refresh_button.click()
    qt_application.processEvents()
    assert reads == [first]
    assert not view.dirty
    assert dialog._snapshot.records[1] is old.records[1]
    assert dialog._snapshot.records[0].total_shapes == old.records[0].total_shapes - 1
    assert "aardvark" not in dialog._snapshot.records[0].label_counts
    assert dialog.tab_widget.currentIndex() == TAB_OBJECTS
    assert dialog.object_filters.labels.selection().values == {"person"}
    assert dialog.object_table.horizontalHeader().sortIndicatorSection() == 4
    assert dialog.object_table.horizontalHeader().sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
    image_column = dialog.image_table.horizontalHeader().sortIndicatorSection()
    assert dialog.image_model.headers[image_column] == dynamic_header
    assert dialog.image_table.horizontalHeader().sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
    assert (horizontal.value(), vertical.value()) == scroll
    assert Path(second).with_suffix(".json").is_file()
