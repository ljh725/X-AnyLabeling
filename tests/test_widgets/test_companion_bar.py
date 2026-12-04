"""Integration coverage for moving the live labeling sidebar between windows."""

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
from PyQt6.QtCore import Qt

from anylabeling.config import get_config
from anylabeling.resources import resources
from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.widgets import companion_bar
from anylabeling.views.labeling.widgets.companion_bar import _usable_geometry
from anylabeling.views.mainwindow import MainWindow


@pytest.fixture
def open_window(qt_application, tmp_path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text("auto_save: false\n", encoding="utf-8")
    windows = []

    def open_view():
        config = get_config(str(config_file), show_msg=False)
        window = MainWindow(qt_application, config=config)
        windows.append(window)
        window.show()
        qt_application.processEvents()
        return window, window.labeling_widget.view

    yield open_view
    for window in reversed(windows):
        if window.isVisible():
            window.labeling_widget.view.set_clean()
            window.close()
        window.deleteLater()
    qt_application.processEvents()


def _layout_items(layout):
    return [
        (
            item.widget() or item.layout(),
            item.alignment(),
            layout.stretch(index),
        )
        for index in range(layout.count())
        if (item := layout.itemAt(index)) is not None
    ]


def test_detach_and_return_live_panels(open_window, qt_application):
    window, view = open_window()
    window.resize(1350, 650)
    qt_application.processEvents()
    view.sidebar_splitter.setSizes([800, 425])
    view._remember_sidebar_width(0, 1)
    width = view.right_sidebar.width()
    ratio = view._sidebar_width_ratio
    original = _layout_items(view.right_sidebar_layout)
    view.file_search.setText("original search")
    assert not view.companion_bar_button.icon().isNull()

    view.companion_bar_button.click()
    qt_application.processEvents()
    bar = view._companion_bar
    assert bar.isWindow() and bar.isVisible()
    assert view.companion_bar_action.isChecked()
    assert view.companion_bar_button.isChecked()
    assert view.right_sidebar.isHidden()
    assert window.statusBar().isHidden()
    assert view.sidebar_splitter.sizes()[1] == 0
    assert view.right_sidebar_layout.count() == 0
    assert all(
        widget.window() is bar
        for widget in (
            view.thumbnail_container,
            view.shape_attributes,
            view.scroll_area,
            view.flag_dock,
            view.shape_text_edit,
            view.unique_label_list,
            view.label_list,
            view.file_search,
            view.settings_button,
            view.file_list_widget,
        )
    )
    assert view.thumbnail_container.isHidden()
    assert view.scroll_area.isHidden()
    assert view.flag_dock.isHidden()
    assert view.file_search.isVisible()
    assert view.file_list_widget.isVisible()

    view._remember_sidebar_width(0, 1)
    view._update_ui_density()
    assert view._right_sidebar_width == width
    assert view._sidebar_width_ratio == ratio
    view.description_checkbox.setChecked(False)

    bar.close()
    qt_application.processEvents()
    assert view._companion_bar is None
    assert window.isVisible()
    assert not view.companion_bar_button.isChecked()
    assert not view.companion_bar_action.isChecked()
    assert view.sidebar_toggle_button.isEnabled()
    assert view.right_sidebar.isVisible()
    assert window.statusBar().isVisible()
    assert view.right_sidebar.width() == width
    assert _layout_items(view.right_sidebar_layout) == original
    assert view.description_dock.isHidden()
    assert view.file_search.text() == "original search"
    assert view.file_search.window() is window
    assert not window.settings.value("info_filter_hub/open", type=bool)


def test_menu_preserves_collapsed_sidebar_and_hidden_status(open_window):
    window, view = open_window()
    action = view.companion_bar_action
    assert action in view.menus.view.actions()
    view.toggle_right_sidebar()
    window.statusBar().hide()

    action.trigger()
    assert view.companion_bar_button.isChecked()
    assert view.thumbnail_container.window() is view._companion_bar
    action.trigger()

    assert view.right_sidebar.isHidden()
    assert window.statusBar().isHidden()
    assert view._companion_bar is None
    assert view.thumbnail_container.window() is window
    assert not view.companion_bar_button.isChecked()


def _shape(label, group):
    shape = Shape(label=label, shape_type="rectangle")
    shape.points = [QtCore.QPointF(1, 2), QtCore.QPointF(10, 20)]
    shape.group_id = group
    shape.close()
    return shape


def _filter_action(menu, value):
    return next(action for action in menu.actions() if action.data() == value)


def test_filters_share_canvas_menu_state(open_window, qt_application):
    _, view = open_window()
    cat = _shape("cat", 1)
    dog = _shape("dog", 2)
    view.load_shapes([cat, dog])
    view.detach_to_companion_bar()
    filters = view._companion_bar.filter_bar
    assert not filters.invert.isEnabled()
    assert not filters.clear.isEnabled()

    label_menu = filters.label.menu()
    label_menu.popup(filters.label.mapToGlobal(filters.label.rect().bottomLeft()))
    qt_application.processEvents()
    cat_action = _filter_action(label_menu, "cat")
    label_menu.setActiveAction(cat_action)
    QtTest.QTest.mouseClick(
        label_menu, Qt.MouseButton.LeftButton,
        pos=label_menu.actionGeometry(cat_action).center(),
    )
    assert label_menu.isVisible()
    label_menu.hide()
    assert cat.visible and view.canvas.is_dimmed(dog)
    assert filters.filter_status.text() == "Dimmed objects: 1"
    assert view.shape_filter_status.text() == filters.filter_status.text()
    view.refresh_filter_menus()
    assert _filter_action(view.canvas_label_filter_menu_0, "cat").isChecked()
    _filter_action(view.view_label_filter_menu, "dog").trigger()
    assert view._active_label_filters == {"cat", "dog"}
    assert _filter_action(filters.label.menu(), "dog").isChecked()
    assert not view.canvas.dimmed_shapes
    _filter_action(view.canvas_label_filter_menu_0, "dog").trigger()
    assert view._active_label_filters == {"cat"}

    filters.mode.activated.emit(filters.mode.findData("hide"))
    assert not dog.visible and not view.canvas.dimmed_shapes
    assert view._shape_filter_mode_actions.checkedAction().data() == "hide"

    group = view.canvas_gid_filter_menu_0.actions()
    next(action for action in group if action.text() == "2").trigger()
    assert filters.group_id.currentData() == "2"
    assert not cat.visible and not dog.visible
    invert = view._invert_filter_actions[-1]
    filters.invert.click()
    assert invert.isChecked() and cat.visible and dog.visible
    invert.trigger()
    assert not filters.invert.isChecked()
    filters.clear.click()
    assert not filters.clear.isEnabled()
    assert not filters.invert.isEnabled()
    assert cat.visible and dog.visible

    filters.group_id.activated.emit(filters.group_id.findData("2"))
    assert not cat.visible and dog.visible
    view.reset_state()
    view.load_shapes([_shape("bird", 9)])
    assert _filter_action(filters.label.menu(), "bird").text() == "bird (1)"
    assert all(action.data() != "cat" for action in filters.label.menu().actions())
    assert filters.group_id.currentData() == "-1"
    assert filters.group_id.findData("9") >= 0
    assert not filters.clear.isEnabled()


def test_absent_label_counts_and_filter_settings_survive_reopen(open_window):
    window, view = open_window()
    view.load_shapes([_shape("cat", 1), _shape("dog", 2)])
    _filter_action(view.view_label_filter_menu, "cat").trigger()
    _filter_action(view.view_label_filter_menu, "dog").trigger()

    view.reset_state()
    bird = _shape("bird", 3)
    view.load_shapes([bird])
    label_menu = view.view_label_filter_menu
    assert _filter_action(label_menu, "cat").text() == "cat (0)"
    assert _filter_action(label_menu, "dog").isChecked()
    assert view.canvas.is_dimmed(bird)
    mode_menu_action = view._shape_filter_mode_actions.actions()[1]
    mode_menu_action.trigger()
    assert not bird.visible
    assert window.close()

    _, reopened = open_window()
    cat, bird = _shape("cat", 1), _shape("bird", 3)
    reopened.load_shapes([cat, bird])
    assert reopened._active_label_filters == {"cat", "dog"}
    assert reopened._shape_filter_mode == "hide"
    assert cat.visible and not bird.visible
    assert _filter_action(reopened.view_label_filter_menu, "dog").text() == "dog (0)"


def test_manual_hide_and_class_visibility_override_filter_modes(open_window):
    _, view = open_window()
    cat, dog = _shape("cat", 1), _shape("dog", 2)
    view.load_shapes([cat, dog])
    view.canvas.select_shapes([dog])
    view.hide_selected_polygons()
    view.set_label_filter_value("cat")
    view.set_shape_filter_mode("hide")
    view.set_invert_shape_filter(True)
    assert not dog.visible

    view.set_invert_shape_filter(False)
    view.show_hidden_polygons()
    assert not dog.visible
    item = view.label_list.find_item_by_shape(dog)
    assert item.checkState() == Qt.CheckState.Unchecked
    view.set_shape_filter_mode("dim")
    assert view.canvas.is_dimmed(dog)
    view.set_label_visibility("dog", False)
    assert not dog.visible and not view.canvas.is_dimmed(dog)


def test_new_drawing_is_exempt_until_image_changes(open_window):
    _, view = open_window()
    view.load_shapes([_shape("cat", 1)])
    view.set_label_filter_value("cat")
    view.canvas.pixmap = QtGui.QPixmap(100, 100)
    view.digit_to_label = "dog"
    view.canvas.current = _shape("", None)
    view.canvas.finalise()

    dog = view.canvas.shapes[-1]
    assert dog.label == "dog" and view.canvas.is_visible(dog)
    assert "visible until you change images" in view.statusBar().currentMessage()
    item = view.label_list.find_item_by_shape(dog)
    item.setCheckState(Qt.CheckState.Unchecked)
    assert not dog.visible
    item.setCheckState(Qt.CheckState.Checked)
    assert view.canvas.is_visible(dog)
    assert not view.canvas.is_dimmed(dog)

    view.set_clean()
    view.reset_state()
    view.load_shapes([dog.copy()])
    assert view.canvas.is_dimmed(view.canvas.shapes[0])


def test_new_drawing_is_exempt_under_inverted_label_and_group_filters(
    open_window,
):
    _, view = open_window()
    view.load_shapes([_shape("cat", 1), _shape("dog", 2)])
    view.canvas.pixmap = QtGui.QPixmap(100, 100)

    view.set_label_filter_value("cat")
    view.set_invert_shape_filter(True)
    view.digit_to_label = "cat"
    view.canvas.current = _shape("", None)
    view.canvas.finalise()
    new_cat = view.canvas.shapes[-1]
    assert new_cat.label == "cat"
    assert view.canvas.is_visible(new_cat)
    assert not view.canvas.is_dimmed(new_cat)

    view.clear_shape_filters()
    view.set_gid_filter_value("1")
    view.digit_to_label = "dog"
    view.canvas.current = _shape("", None)
    view.canvas.finalise()
    new_dog = view.canvas.shapes[-1]
    assert new_dog.label == "dog"
    assert view.canvas.is_visible(new_dog)
    assert not view.canvas.is_dimmed(new_dog)


def test_inspection_actions_are_shared_and_restore_on_restart(open_window):
    window, view = open_window()
    action = view.hover_spotlight_action
    assert action in view.menus.view.actions()
    assert action in view.tools.actions()
    assert not action.isChecked()
    [button] = [
        button
        for button in view.tools.findChildren(QtWidgets.QToolButton)
        if button.defaultAction() is action
    ]
    assert not button.icon().isNull()
    view.detach_to_companion_bar()
    companion_spotlight_buttons = [
        btn
        for btn in view._companion_bar.filter_bar.findChildren(
            QtWidgets.QToolButton
        )
        if btn.defaultAction() is action
    ]
    assert companion_spotlight_buttons == []
    action.trigger()
    assert button.isChecked()
    assert view.canvas.hover_spotlight_enabled
    button.click()
    assert not action.isChecked()
    assert not view.canvas.hover_spotlight_enabled
    button.click()
    assert action.isChecked()
    assert view.canvas.hover_spotlight_enabled
    assert window.close()

    _, reopened = open_window()
    assert reopened.hover_spotlight_action in reopened.menus.view.actions()
    assert reopened.hover_spotlight_action in reopened.tools.actions()
    assert reopened.hover_spotlight_action.isChecked()
    assert reopened.canvas.hover_spotlight_enabled


def test_retired_corner_brackets_setting_is_ignored(open_window):
    settings = QtCore.QSettings("anylabeling", "anylabeling")
    corner_key = "dense_visual_inspection/corner_brackets"
    spotlight_key = "dense_visual_inspection/hover_spotlight"
    settings.setValue(corner_key, True)
    settings.setValue(spotlight_key, True)
    settings.sync()

    window, view = open_window()
    assert QtWidgets.QApplication.activeModalWidget() is None
    assert view.hover_spotlight_action.isChecked()
    assert view.canvas.hover_spotlight_enabled
    view.detach_to_companion_bar()
    retired_labels = {"Corner Brackets", "四角括号框"}
    menu_items = view.menus.view.actions()
    companion_buttons = view._companion_bar.filter_bar.findChildren(
        QtWidgets.QToolButton
    )
    toolbar_buttons = view.tools.findChildren(QtWidgets.QToolButton)
    assert retired_labels.isdisjoint(item.text() for item in menu_items)
    assert retired_labels.isdisjoint(
        button.text() for button in companion_buttons
    )
    assert retired_labels.isdisjoint(
        button.text() for button in toolbar_buttons
    )
    assert not any(
        button.defaultAction() is view.hover_spotlight_action
        for button in companion_buttons
    )
    [spotlight] = [
        button
        for button in toolbar_buttons
        if button.defaultAction() is view.hover_spotlight_action
    ]
    assert spotlight.isChecked()
    assert window.close()
    settings.sync()
    assert settings.value(corner_key, False, type=bool)
    assert settings.value(spotlight_key, False, type=bool)


def test_overlap_delete_updates_labels_and_undo_history(open_window):
    _, view = open_window()
    canvas = view.canvas
    canvas.load_pixmap(QtGui.QPixmap(200, 200))
    rectangles = [_shape(label, None) for label in ("below", "above")]
    for shape in rectangles:
        shape.points = [
            QtCore.QPointF(30, 40), QtCore.QPointF(150, 40),
            QtCore.QPointF(150, 160), QtCore.QPointF(30, 160),
        ]
    view.load_shapes(rectangles)
    view.hover_spotlight_action.setChecked(True)
    canvas.setFocus(Qt.FocusReason.MouseFocusReason)
    pos = (QtCore.QPointF(90, 100) + canvas.offset_to_center()) * canvas.scale
    event = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove, pos, pos,
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QtWidgets.QApplication.sendEvent(canvas, event)
    assert canvas.h_shape is rectangles[1]
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Tab)
    assert view.statusBar().currentMessage() == "Overlap focus 2/2: below"
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Delete)
    assert [shape.label for shape in canvas.shapes] == ["above"]
    assert [item.shape().label for item in view.label_list] == ["above"]
    assert canvas.is_shape_restorable
    assert view.dirty
    view.undo_shape_edit()
    assert [shape.label for shape in canvas.shapes] == ["below", "above"]
    assert [item.shape().label for item in view.label_list] == ["below", "above"]

def _weights(splitter):
    sizes = splitter.sizes()
    total = sum(sizes)
    return [size / total for size in sizes]


@pytest.mark.parametrize("chinese", [False, True])
def test_hub_name_and_old_settings(open_window, qt_application, chinese):
    settings = QtCore.QSettings("anylabeling", "anylabeling")
    geometry = QtWidgets.QWidget()
    geometry.setGeometry(35, 40, 520, 410)
    settings.setValue("companion_bar/open", True)
    settings.setValue("companion_bar/geometry", geometry.saveGeometry())
    settings.setValue("companion_bar/column_count", 3)
    translator = QtCore.QTranslator()
    if chinese:
        assert translator.load(":/languages/translations/zh_CN.qm")
        assert qt_application.installTranslator(translator)
    try:
        window, view = open_window()
        assert view._companion_bar is None
        expected_name = "信息与筛选中心" if chinese else "Info & Filter Hub"
        assert view.companion_bar_action in view.menus.view.actions()
        assert view.companion_bar_action.text().replace("&&", "&") == expected_name
        assert view.companion_bar_button.toolTip() == expected_name
        view.companion_bar_action.trigger()
        bar = view._companion_bar
        expected = companion_bar._center_on_screen(
            QtCore.QSize(1150, 720), window.screen().availableGeometry()
        )
        assert bar.windowTitle() == expected_name
        assert bar.size() == expected.size()
        assert bar.filter_bar.columns.currentData() == 2
        assert settings.value("companion_bar/open", type=bool)
        assert bar.filter_bar.overview.text() == ("数据集总览" if chinese else "Dataset Overview")
        if chinese:
            assert bar.summary.text() == "对象 0 · 0类 · 0组 · 已选 0"
            assert bar.image_stats_panel.empty.text() == "当前图片无标注对象"
            assert bar.selection_heading.text() == "未选中对象"
    finally:
        if chinese:
            qt_application.removeTranslator(translator)


def _show_hub_statistics(view, app):
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.resize(950, 700)
    app.processEvents()
    bar.mode_tabs.setCurrentIndex(1)
    app.processEvents()
    return bar


def _click_stats_cell(table, row, column):
    index = table.model().index(row, column)
    table.scrollTo(index)
    QtTest.QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=table.visualRect(index).center())


def test_hub_matrix_summary_and_filter_lifecycle(open_window, qt_application, tmp_path):
    _, view = open_window()
    image = QtGui.QImage(80, 80, QtGui.QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    first = str(tmp_path / "first.png")
    second = str(tmp_path / "second.png")
    assert image.save(first) and image.save(second)
    assert view.load_file(first)
    car, person, other = _shape("car", 1), _shape("person", 500), _shape("person", None)
    car.shape_type = person.shape_type = "polygon"
    for shape in (car, person):
        shape.points.append(QtCore.QPointF(15, 6))
    view.load_shapes([car, person, other])
    bar = _show_hub_statistics(view, qt_application)
    panel = bar.image_stats_panel
    table = panel.table
    model = table.model()
    assert model.shape_types == ("polygon", "rectangle")
    assert model.index(0, 0).data() == "person"
    assert model.index(0, 1).data() == 2
    assert model.index(2, 0).data() == "Image shape totals"
    assert model.index(2, 2).data() == 2
    assert [panel.group_list.item(i).text() for i in range(panel.group_list.count())] == ["#1: 1", "#500: 1", "Ungrouped: 1"]
    assert bar.summary.text() == "Objects 3 · 2 classes · 2 groups · Selected 0"

    _click_stats_cell(table, 0, 0)
    assert model.index(0, 0).data(Qt.ItemDataRole.BackgroundRole) is not None
    assert bar.filter_bar.clear.isEnabled()
    assert not bar.filter_bar.invert.isEnabled()
    _click_stats_cell(table, 0, 0)
    assert not bar.filter_bar.clear.isEnabled()

    for row, expected in [(1, [person]), (2, [other])]:
        item = panel.group_list.item(row)
        point = panel.group_list.visualItemRect(item).center()
        QtTest.QTest.mouseClick(panel.group_list.viewport(), Qt.MouseButton.LeftButton, pos=point)
        assert [s for s in view.canvas.shapes if view.canvas.is_visible(s)] == expected
        assert item.background().style() != Qt.BrushStyle.NoBrush
    bar.filter_bar.clear.click()

    view.set_active_label_filters({"car"})
    bar.filter_bar.invert.click()
    _click_stats_cell(table, 2, 2)
    qt_application.processEvents()
    assert [s for s in view.canvas.shapes if view.canvas.is_visible(s)] == [person]
    assert view._active_label_filters == {"car"}
    assert view.canvas.is_dimmed(car) and view.canvas.is_dimmed(other)
    view.canvas.select_shapes([person])
    bar.mode_tabs.setCurrentIndex(0)
    assert bar.summary.isVisible()
    assert bar.summary.text() == "Objects 1/3 · 2 classes · 2 groups · Selected 1"

    # The existing QAction owns both entry points, including enabled state.
    assert view.actions.overview in view.menus.view.actions()
    calls = []
    view.actions.overview.triggered.disconnect()
    view.actions.overview.triggered.connect(lambda: calls.append(True))
    view.actions.overview.setEnabled(False)
    assert not bar.filter_bar.overview.isEnabled()
    view.actions.overview.setEnabled(True)
    bar.filter_bar.overview.click()
    assert calls == [True]
    bar.filter_bar.clear.click()
    qt_application.processEvents()
    assert not view.has_active_stats_filter() and not view._active_label_filters
    assert bar.summary.text() == "Objects 3 · 2 classes · 2 groups · Selected 1"

    bar.mode_tabs.setCurrentIndex(1)
    _click_stats_cell(table, 0, 2)
    assert view.has_active_stats_filter()
    view.set_active_label_filters({"person"})
    assert view.load_file(second)
    qt_application.processEvents()
    assert not view.has_active_stats_filter()
    assert view._active_label_filters == {"person"}
    assert panel.empty.isVisible()
    assert model.rowCount() == 0


def test_hub_stats_refresh_after_edits_and_history(open_window, qt_application):
    _, view = open_window()
    bar = _show_hub_statistics(view, qt_application)
    panel = bar.image_stats_panel
    assert panel.empty.isVisible()
    assert bar.selection_heading.text() == "No objects selected"
    original = _shape("cat", 1)
    view.load_shapes([original])
    qt_application.processEvents()
    assert panel.model.index(0, 0).data() == "cat"
    assert not view._hub_stats_timer.isActive()
    original.points[0] += QtCore.QPointF(1, 0)
    view.canvas.shape_moved.emit()
    assert not view._hub_stats_timer.isActive()
    view._apply_field_patch([original], {"label": "dog", "group_id": 500}, {"label", "group_id"})
    qt_application.processEvents()
    assert panel.model.index(0, 0).data() == "dog"
    assert panel.group_list.item(0).text() == "#500: 1"
    view.undo_shape_edit()
    qt_application.processEvents()
    assert panel.model.index(0, 0).data() == "cat"
    assert panel.group_list.item(0).text() == "#1: 1"
    view.redo_shape_edit()
    qt_application.processEvents()
    assert panel.model.index(0, 0).data() == "dog"
    assert panel.group_list.item(0).text() == "#500: 1"


def test_hub_debounces_large_images(open_window, qt_application, monkeypatch):
    _, view = open_window()
    bar = _show_hub_statistics(view, qt_application)
    refreshes = []
    render = bar.set_image_stats

    def record(stats):
        refreshes.append(stats.total_count)
        render(stats)

    monkeypatch.setattr(bar, "set_image_stats", record)
    shapes = [_shape("cat", 1) for _ in range(501)]
    view.load_shapes(shapes, record_history=False)
    view._schedule_hub_stats_refresh()
    view._schedule_hub_stats_refresh()
    assert view._hub_stats_timer.interval() == 50
    assert refreshes == []
    emitted = QtTest.QSignalSpy(view._hub_stats_timer.timeout)
    assert emitted.wait(1000)
    assert refreshes == [501]
    view.reset_state()
    assert view._hub_stats_timer.interval() == 0
    qt_application.processEvents()
    assert refreshes == [501, 0]


def test_hub_keeps_complete_selection_and_restores_status(open_window, qt_application):
    _, view = open_window()
    shapes = [_shape(f"class {i}", None) for i in range(8)]
    shapes += [_shape("class 7", None), _shape("class 6", None), _shape("class 7", None)]
    view.load_shapes(shapes)
    bar = _show_hub_statistics(view, qt_application)
    assert not bar.status_bar.findChildren(QtWidgets.QLabel)
    assert bar.selection_heading.text() == "No objects selected"
    view.canvas.select_shapes(shapes)
    assert view.selection_stats_status.isHidden()
    assert bar.selection_heading.text() == "Selected 11"
    assert [bar.selection_rows.item(i).text() for i in range(bar.selection_rows.count())] == [
        "class 7: 3", "class 6: 2", *(f"class {i}: 1" for i in range(6)),
    ]
    assert bar.summary.text().endswith("Selected 11")
    bar.close()
    assert view.selection_stats_status.isVisible()
    assert "class 6" not in view.selection_stats_status.text()
    assert "class 7: 3" in view.selection_stats_status.toolTip()


def test_hub_layout_hysteresis_and_restart(open_window, qt_application):
    window, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.resize(1150, 720)
    qt_application.processEvents()
    ops, stats = bar.ops_container, bar.stats_container
    assert bar.outer_splitter.widget(0) is ops
    assert bar.outer_splitter.widget(1) is stats
    bar.outer_splitter.setSizes([700, 300])
    bar.splitter.setSizes([54, 46, 0])
    weights = _weights(bar.outer_splitter)
    inner = _weights(bar.splitter)
    assert weights == pytest.approx([0.7, 0.3], abs=0.02)
    for width, mode in [(981, "wide"), (980, "compact"), (1019, "compact"), (1020, "wide")]:
        bar.resize(width, 720)
        qt_application.processEvents()
        assert bar._layout_mode == mode
        if mode == "compact":
            assert bar.mode_tabs.widget(0) is ops and bar.mode_tabs.widget(1) is stats
            bar.mode_tabs.setCurrentIndex(1)
        else:
            assert bar.outer_splitter.widget(0) is ops and bar.outer_splitter.widget(1) is stats
    assert _weights(bar.outer_splitter) == pytest.approx(weights, abs=0.02)
    assert _weights(bar.splitter) == pytest.approx(inner, abs=0.02)

    bar.resize(975, 650)
    qt_application.processEvents()
    assert bar.mode_tabs.currentIndex() == 1
    assert window.close()
    _, reopened = open_window()
    restored = reopened._companion_bar
    assert restored._layout_mode == "compact"
    assert restored.mode_tabs.currentIndex() == 1
    restored.resize(1150, 720)
    qt_application.processEvents()
    assert _weights(restored.outer_splitter) == pytest.approx(weights, abs=0.02)


@pytest.mark.parametrize("width, mode", [(790, "compact"), (999, "compact"), (1000, "wide")])
def test_hub_initial_layout_uses_clamped_width(open_window, monkeypatch, width, mode):
    center = companion_bar._center_on_screen
    available = QtCore.QRect(0, 0, width + 32, 660)
    monkeypatch.setattr(companion_bar, "_center_on_screen", lambda size, _: center(size, available))
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    assert bar.size() == QtCore.QSize(width, 608)
    assert available.contains(bar.geometry())
    assert bar._layout_mode == mode


def test_column_modes_preserve_visibility_and_splitter_sizes(
    open_window, qt_application
):
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    qt_application.processEvents()
    assert view.desc_panel.parentWidget() is bar.columns[0]
    assert view.objects_panel.parentWidget() is bar.columns[1]

    bar.splitter.setSizes([550, 250, 0])
    bar.columns[1].setSizes([240, 450])
    horizontal = _weights(bar.splitter)
    vertical = _weights(bar.columns[1])
    assert all(weight > 0 for weight in vertical)
    bar.filter_bar.columns.activated.emit(bar.filter_bar.columns.findData(3))
    qt_application.processEvents()
    assert bar.columns[0].isHidden()
    assert view.desc_panel.parentWidget() is bar.columns[1]
    assert view.objects_panel.parentWidget() is bar.columns[2]
    view.scroll_area.show()
    qt_application.processEvents()
    assert bar.columns[0].isVisible()
    view.scroll_area.hide()
    qt_application.processEvents()
    assert bar.columns[0].isHidden()
    bar.filter_bar.columns.activated.emit(bar.filter_bar.columns.findData(1))
    qt_application.processEvents()
    assert view.objects_panel.parentWidget() is bar.columns[0]
    assert view.flag_dock.isHidden()
    assert all(column.isHidden() for column in bar.columns[1:])
    bar.set_column_count(2)
    qt_application.processEvents()
    assert view.file_list_widget.isVisible()
    assert _weights(bar.splitter) == pytest.approx(horizontal, abs=0.02)
    assert _weights(bar.columns[1]) == pytest.approx(vertical, abs=0.02)


def test_status_mirrors_existing_changes_and_timer(open_window):
    window, view = open_window()
    status = window.statusBar()
    status.showMessage("before detach")
    view.detach_to_companion_bar()
    mirror = view._companion_bar.status_bar
    assert mirror.currentMessage() == "before detach"
    status.showMessage("while detached")
    assert mirror.currentMessage() == "while detached"
    status.clearMessage()
    assert mirror.currentMessage() == ""
    source_changed = QtTest.QSignalSpy(status.messageChanged)
    status.showMessage("expires", 25)
    assert mirror.currentMessage() == "expires"
    assert source_changed.wait(1000)
    assert mirror.currentMessage() == status.currentMessage() == ""


def test_shortcuts_reuse_actions_and_canvas_without_stealing_input(
    open_window, qt_application
):
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.activateWindow()
    focus = bar.filter_bar.label
    focus.setFocus()
    qt_application.processEvents()
    draw = view.actions.create_rectangle_mode
    draw.setEnabled(True)
    triggered = QtTest.QSignalSpy(draw.triggered)
    QtTest.QTest.keyClick(focus, Qt.Key.Key_R)
    assert len(triggered) == 1
    assert view.canvas.create_mode == "rectangle"

    save = QtGui.QAction("Test save", view)
    save.setShortcut("Ctrl+S")
    view.addAction(save)
    view.actions.save.setEnabled(False)
    saved = QtTest.QSignalSpy(save.triggered)
    QtTest.QTest.keyClick(
        focus, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier
    )
    assert len(saved) == 1
    save.setShortcut("Ctrl+K, Ctrl+S")
    view.actions.show_linking.setEnabled(False)
    QtTest.QTest.keyClick(
        focus, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier
    )
    QtTest.QTest.keyClick(
        focus, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier
    )
    assert len(saved) == 2

    view.file_search.setFocus()
    QtTest.QTest.keyClicks(view.file_search, "r")
    assert view.file_search.text() == "r"
    assert len(triggered) == 1
    view.shape_text_edit.setEnabled(True)
    view.shape_text_edit.setFocus()
    QtTest.QTest.keyClicks(view.shape_text_edit, "r")
    assert view.shape_text_edit.toPlainText() == "r"
    assert len(triggered) == 1
    view.set_clean()

    view.flag_widget.addItems(["one", "two"])
    view.flag_dock.show()
    view.flag_widget.setCurrentRow(0)
    view.flag_widget.setFocus()
    qt_application.processEvents()
    QtTest.QTest.keyClick(view.flag_widget, Qt.Key.Key_Down)
    assert view.flag_widget.currentRow() == 1
    QtTest.QTest.keyClick(view.flag_widget, Qt.Key.Key_R)
    assert len(triggered) == 2

    bar.setFocus()
    QtTest.QTest.keyPress(bar, Qt.Key.Key_Space)
    assert view.canvas._space_pressed
    QtTest.QTest.keyRelease(bar, Qt.Key.Key_Space)
    assert not view.canvas._space_pressed


@pytest.mark.parametrize("disconnected", [False, True])
def test_main_close_restores_companion(
    open_window, qt_application, disconnected
):
    window, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.set_column_count(3)
    bar.setGeometry(30, 50, 520, 430)
    qt_application.processEvents()
    bar.splitter.setSizes([0, 200, 320])
    weights = _weights(bar.splitter)
    geometry = bar.geometry()
    assert window.close()
    assert view._companion_bar is None
    assert window.settings.value("info_filter_hub/open", type=bool)
    if disconnected:
        window.settings.setValue(
            "info_filter_hub/screen", "Disconnected monitor"
        )
    restarted, reopened = open_window()
    bar = reopened._companion_bar
    assert bar is not None and bar.isVisible()
    assert restarted.statusBar().isHidden()
    assert bar.filter_bar.columns.currentData() == 3
    assert _weights(bar.splitter) == pytest.approx(weights, abs=0.02)
    if disconnected:
        primary = qt_application.primaryScreen()
        available = primary.availableGeometry()
        assert available.contains(bar.frameGeometry())
        assert bar.geometry() != geometry
        bar.move(1, 1)
        before = bar.frameGeometry()
        bar._screen_removed(primary)
        qt_application.processEvents()
        assert available.contains(bar.frameGeometry())
        assert bar.frameGeometry() != before
    else:
        assert bar.geometry() == geometry


def test_screen_overlap_checks_title_bar_on_either_display():
    primary = QtCore.QRect(0, 0, 1920, 1040)
    secondary = QtCore.QRect(-1280, -200, 1280, 960)
    frame = QtCore.QRect(-1200, -150, 850, 700)
    assert _usable_geometry(frame, [primary, secondary])
    assert not _usable_geometry(frame, [primary])
    assert not _usable_geometry(QtCore.QRect(200, -60, 450, 900), [primary])


def test_change_output_dir_keeps_main_status_bar_hidden_while_detached(
    open_window, monkeypatch, tmp_path
):
    window, view = open_window()
    window.statusBar().hide()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    out_dir = tmp_path / "annotations"
    out_dir.mkdir()
    view.filename = str(tmp_path / "sample.png")
    monkeypatch.setattr(view, "load_file", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "PyQt6.QtWidgets.QFileDialog.getExistingDirectory",
        lambda *args, **kwargs: str(out_dir),
    )
    view.change_output_dir_dialog()
    assert window.statusBar().isHidden()
    assert (
        bar.status_bar.currentMessage() == window.statusBar().currentMessage()
    )
    assert bar.status_bar.currentMessage()
    view.attach_from_companion_bar()
    assert window.statusBar().isVisible()


def test_save_layout_handles_missing_screen(open_window, monkeypatch):
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    monkeypatch.setattr(bar, "screen", lambda: None)
    bar.save_layout()
    assert view.settings.value("info_filter_hub/column_count", type=int) == 2


def test_escape_reaches_labeling_widget_and_ambiguous_shortcut_falls_through(
    open_window, qt_application
):
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.activateWindow()
    bar.setFocus()
    qt_application.processEvents()

    view.actions.edit_brush_mode.setChecked(True)
    QtTest.QTest.keyClick(bar, Qt.Key.Key_Escape)
    assert not view.actions.edit_brush_mode.isChecked()

    dup_a = QtGui.QAction("Dup A", view)
    dup_b = QtGui.QAction("Dup B", view)
    dup_a.setShortcut("Space")
    dup_b.setShortcut("Space")
    view.addAction(dup_a)
    view.addAction(dup_b)
    QtTest.QTest.keyPress(bar, Qt.Key.Key_Space)
    assert view.canvas._space_pressed
    QtTest.QTest.keyRelease(bar, Qt.Key.Key_Space)
    assert not view.canvas._space_pressed


def test_hidden_column_receives_width_when_shown_in_three_column_mode(
    open_window, qt_application
):
    _, view = open_window()
    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.set_column_count(3)
    qt_application.processEvents()
    assert bar.columns[0].isHidden()
    assert bar.splitter.sizes()[0] == 0

    view.scroll_area.show()
    qt_application.processEvents()
    assert bar.columns[0].isVisible()
    assert bar.splitter.sizes()[0] > 0


def test_detach_while_dim_filter_active_counts_undimmed_and_disconnects_overview(
    open_window, qt_application
):
    _, view = open_window()
    for label in ("car", "car", "person"):
        shape = Shape(label=label, shape_type="rectangle")
        shape.points = [QtCore.QPointF(0, 0), QtCore.QPointF(10, 10)]
        view.add_label(shape)
    view.canvas.load_shapes([item.shape() for item in view.label_list])
    view.set_shape_filter_mode("dim")
    view.set_label_filter_value("car")
    qt_application.processEvents()

    view.detach_to_companion_bar()
    bar = view._companion_bar
    qt_application.processEvents()
    assert bar.summary.text().startswith("Objects 2/3")

    bar.close()
    qt_application.processEvents()
    view.actions.overview.setEnabled(False)
    view.actions.overview.setEnabled(True)
    qt_application.processEvents()
    assert view._companion_bar is None


def test_hub_header_uses_compact_two_row_layout_and_icon(
    open_window, qt_application
):
    _, view = open_window()
    for label, gid in (("car", 1), ("person", 2)):
        shape = Shape(label=label, shape_type="rectangle", group_id=gid)
        shape.points = [QtCore.QPointF(0, 0), QtCore.QPointF(10, 10)]
        view.add_label(shape)
    view.canvas.load_shapes([item.shape() for item in view.label_list])
    view.set_label_filter_value("car")

    view.detach_to_companion_bar()
    bar = view._companion_bar
    bar.resize(1150, 720)
    qt_application.processEvents()

    filters = bar.filter_bar
    controls = (
        filters.label,
        filters.group_id,
        filters.mode,
        filters.invert,
        filters.clear,
        filters.columns,
        filters.overview,
    )
    centers_y = [
        c.mapTo(bar, c.rect().center()).y() for c in controls
    ]
    assert max(centers_y) - min(centers_y) <= 4
    left_edges = [c.mapTo(bar, QtCore.QPoint(0, 0)).x() for c in controls]
    assert left_edges == sorted(left_edges)
    assert not filters.overview.icon().isNull()

    summary_y = bar.summary.mapTo(bar, bar.summary.rect().center()).y()
    status_y = filters.filter_status.mapTo(
        bar, filters.filter_status.rect().center()
    ).y()
    assert abs(summary_y - status_y) <= 4
    assert summary_y > max(centers_y)
    assert filters.filter_status.isVisible()
    assert filters.filter_status.mapTo(bar, QtCore.QPoint(0, 0)).x() > (
        bar.summary.mapTo(bar, QtCore.QPoint(0, 0)).x()
    )
