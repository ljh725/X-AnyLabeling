"""Coverage for custom feature Lucide icons and top toolbar buttons."""

import pytest
from PyQt6 import QtCore, QtWidgets

from anylabeling.config import get_config
from anylabeling.resources import resources  # noqa: F401
from anylabeling.views.labeling import utils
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


def _icon_bytes(icon):
    pixmap = icon.pixmap(QtCore.QSize(24, 24))
    assert not pixmap.isNull()
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(buffer.data())


def _find_action_by_text(menu, expected_texts):
    for act in menu.actions():
        if act.text() in expected_texts:
            return act
    raise AssertionError(
        f"Action not found for {expected_texts}; got {[a.text() for a in menu.actions()]}"
    )


def test_custom_lucide_icons_load(qt_application):
    icon_names = (
        "list-checks",
        "chart-line",
        "square-dot",
        "scaling",
        "ruler-dimension-line",
        "waypoints",
        "link",
        "square-dashed-mouse-pointer",
        "keyboard",
        "spotlight",
    )
    for name in icon_names:
        icon = utils.new_icon(name)
        assert not icon.isNull(), f"Icon {name!r} failed to load"


def test_custom_feature_menu_icons_and_group_consistency(open_window):
    _, view = open_window()

    view_menu = view.menus.view
    workflow_menu = view.menus.workflow

    # Grouped actions must share identical icons within each group
    rect_size_group = (
        _find_action_by_text(view_menu, {"Show Rectangle Size", "显示矩形尺寸"}),
        _find_action_by_text(
            view_menu, {"Show Size Rule Warnings", "显示尺寸规则提示"}
        ),
        _find_action_by_text(
            view_menu, {"Rectangle Size Rules...", "矩形尺寸规则..."}
        ),
    )
    rect_size_bytes = [_icon_bytes(act.icon()) for act in rect_size_group]
    assert len(set(rect_size_bytes)) == 1

    share_view_group = (
        _find_action_by_text(
            view_menu,
            {"Share View Across Same-Size Images", "相同尺寸图片共享视图"},
        ),
        _find_action_by_text(view_menu, {"Reset Shared View", "重置共享视图"}),
    )
    share_view_bytes = [_icon_bytes(act.icon()) for act in share_view_group]
    assert len(set(share_view_bytes)) == 1

    keypoint_group = (
        view._keypoint_enable_action,
        view._keypoint_legend_action,
        _find_action_by_text(
            view_menu, {"Keypoint Display Manager", "关键点显示管理器"}
        ),
    )
    keypoint_bytes = [_icon_bytes(act.icon()) for act in keypoint_group]
    assert len(set(keypoint_bytes)) == 1

    rect_center_group = (
        view._rectangle_center_enable_action,
        view._rectangle_center_legend_action,
        _find_action_by_text(
            view_menu, {"Rectangle Center Display Manager", "矩形中心显示管理器"}
        ),
    )
    rect_center_bytes = [_icon_bytes(act.icon()) for act in rect_center_group]
    assert len(set(rect_center_bytes)) == 1

    # Individual custom feature actions must all have non-null icons
    inspector_action = _find_action_by_text(
        workflow_menu, {"Inspector", "标注检查"}
    )
    metrics_action = _find_action_by_text(
        workflow_menu, {"Correction Cost Statistics", "修正成本统计"}
    )
    only_selected_action = _find_action_by_text(
        view_menu, {"Show Labels Only for Selected", "仅选中时显示标签"}
    )

    for act in (
        inspector_action,
        metrics_action,
        only_selected_action,
        view.rectangle_edge_action,
        view.actions.show_digit_shortcuts,
        view.hover_spotlight_action,
        view.companion_bar_action,
    ):
        assert not act.icon().isNull(), f"Missing icon on {act.text()!r}"

    # Inspector and Correction Cost Statistics have distinct icons
    assert _icon_bytes(inspector_action.icon()) != _icon_bytes(
        metrics_action.icon()
    )


def test_top_toolbar_custom_feature_buttons_placement(open_window):
    _, view = open_window()

    inspector_action = _find_action_by_text(
        view.menus.workflow, {"Inspector", "标注检查"}
    )

    tool_items = list(view.actions.tool)
    assert tool_items[-5:] == [
        None,
        view._rectangle_center_enable_action,
        view.rectangle_edge_action,
        view.hover_spotlight_action,
        inspector_action,
    ]

    # The Hub widget action sits immediately before the separator.
    companion_widget_action = tool_items[-6]
    assert isinstance(companion_widget_action, QtWidgets.QWidgetAction)
    assert companion_widget_action.defaultWidget() is view.companion_bar_button
    assert view.companion_bar_action.text() == "Info && Filter Hub"
    assert view.companion_bar_button.toolTip() == "Info & Filter Hub"

    # Live ToolBar contains QToolButtons bound to all four actions
    toolbar_actions = view.tools.actions()
    buttons_by_action = {
        btn.defaultAction(): btn
        for btn in view.tools.findChildren(QtWidgets.QToolButton)
        if btn.defaultAction() is not None
    }
    for act in (
        view._rectangle_center_enable_action,
        view.rectangle_edge_action,
        view.hover_spotlight_action,
        inspector_action,
    ):
        assert act in toolbar_actions
        assert act in buttons_by_action
        assert not buttons_by_action[act].icon().isNull()

    # Clicking the toggle buttons updates their checked state
    rect_center_btn = buttons_by_action[view._rectangle_center_enable_action]
    initial_center = view._rectangle_center_enable_action.isChecked()
    rect_center_btn.click()
    assert view._rectangle_center_enable_action.isChecked() is (
        not initial_center
    )

    rect_edge_btn = buttons_by_action[view.rectangle_edge_action]
    initial_edge = view.rectangle_edge_action.isChecked()
    rect_edge_btn.click()
    assert view.rectangle_edge_action.isChecked() is (not initial_edge)

    spotlight_btn = buttons_by_action[view.hover_spotlight_action]
    initial_spotlight = view.hover_spotlight_action.isChecked()
    spotlight_btn.click()
    assert view.hover_spotlight_action.isChecked() is (not initial_spotlight)
    assert view.canvas.hover_spotlight_enabled is (not initial_spotlight)
