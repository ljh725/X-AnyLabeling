"""Exercise statistics through the actual labeling workflow menu."""

import ctypes
from ctypes import wintypes
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from anylabeling import config as app_config
from anylabeling.resources import resources  # noqa: F401
from anylabeling.views.labeling.correction_metrics.clock_adapter import (
    _WindowsSessionEvents,
)
from anylabeling.views.labeling.correction_metrics.controller import (
    CorrectionMetricsController,
)
from anylabeling.views.labeling.label_widget import LabelingWidget
from anylabeling.views.labeling.settings.runtime_applier import (
    SettingsRuntimeApplier,
)
from anylabeling.views.labeling.shape import Shape
from anylabeling.views.mainwindow import MainWindow


def test_direct_entry_reports_pending_instead_of_missing_import(monkeypatch):
    monkeypatch.setattr(
        "anylabeling.views.labeling.label_widget.metrics_available",
        lambda: False,
    )
    host = SimpleNamespace(_config={"language": "zh_CN"}, error_message=Mock())
    LabelingWidget.open_correction_metrics(host)
    assert "开发中" in host.error_message.call_args.args[1]


@pytest.fixture
def view(tmp_path, monkeypatch):
    app = QtWidgets.QApplication.instance()
    monkeypatch.setattr(app_config, "_work_directory", str(tmp_path))
    config_file = tmp_path / "config.yaml"
    monkeypatch.setenv("XANYLABELING_METRICS_DIR", str(tmp_path / "metrics"))
    config_file.write_text("language: zh_CN\n", encoding="utf-8")
    config = app_config.get_config(str(config_file), show_msg=False)
    window = MainWindow(app, config=config)
    window.resize(1280, 800)
    window.show()
    view = window.labeling_widget.view
    try:
        yield view
    finally:
        if view._settings_dialog is not None:
            view._settings_dialog.close()
        view.dirty = False
        window.close()
        app.removeEventFilter(view)
        window.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def test_workflow_action_opens_the_opt_in_setting(view, tmp_path):
    action = view.actions.open_correction_metrics
    assert action in view.menus.workflow.actions()
    assert action.isEnabled()
    action.trigger()

    dialog = view._settings_dialog
    assert dialog.isVisible()
    setting = dialog._field_rows["correction_metrics_enabled"]
    checkbox = setting.findChild(QtWidgets.QCheckBox)
    assert not checkbox.isChecked()
    checkbox.click()
    dialog.shortcuts_save_button.click()

    assert view._config["correction_metrics_enabled"] is True
    assert view.correction_metrics is None
    assert not (tmp_path / "metrics").exists()


@pytest.fixture
def scene_path(tmp_path):
    image_path = tmp_path / "scene.png"
    image = QtGui.QImage(64, 64, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    assert image.save(str(image_path))
    return image_path


@pytest.fixture
def loaded_view(view, scene_path):
    assert view.load_file(str(scene_path))
    assert view.filename == str(scene_path)
    return view


def test_enabled_workflow_waits_for_first_image(view, tmp_path, scene_path):
    view._config["correction_metrics_enabled"] = True
    assert not view.filename

    view.actions.open_correction_metrics.trigger()
    QtWidgets.QApplication.processEvents()

    controller = view.correction_metrics
    assert controller.panel.isVisible()
    assert not controller.enabled
    assert controller.scope_roots is None
    assert not (tmp_path / "metrics").exists()

    assert view.load_file(str(scene_path))
    assert view.correction_metrics is controller
    assert controller.enabled
    assert controller.panel.field_text("round") != "N/A"
    assert list((tmp_path / "metrics").glob("*.sqlite3"))


def test_windows_event_filter_accepts_ctypes_msg(monkeypatch):
    hwnd = 42
    host = SimpleNamespace(window=lambda: SimpleNamespace(winId=lambda: hwnd))
    wts = SimpleNamespace(
        WTSRegisterSessionNotification=Mock(return_value=1),
        WTSUnRegisterSessionNotification=Mock(),
    )
    monkeypatch.setattr(
        ctypes, "windll", SimpleNamespace(wtsapi32=wts), raising=False
    )
    suspended = []
    event_filter = _WindowsSessionEvents(host, suspended.append)
    message = wintypes.MSG()

    try:
        for target, event, parameter in (
            (hwnd, 0, 0),  # Ordinary window message.
            (hwnd, 0x02B1, 7),  # Lock the host session.
            (hwnd + 1, 0x02B1, 8),  # Ignore another window.
            (hwnd, 0x0218, 4),  # Suspend while locked.
            (hwnd, 0x02B1, 8),  # Unlock while still suspended.
            (hwnd, 0x0218, 18),  # Resume.
        ):
            message.hWnd = target
            message.message = event
            message.wParam = parameter
            assert event_filter.nativeEventFilter(
                b"windows_generic_MSG", ctypes.addressof(message)
            ) == (False, 0)
        assert suspended == [True, True, True, False]
    finally:
        event_filter.close()


def test_enabled_workflow_opens_a_floating_snapshot_window(loaded_view):
    view = loaded_view
    view._config["correction_metrics_enabled"] = True
    view.toggle_right_sidebar()
    assert view.right_sidebar.isHidden()

    action = view.actions.open_correction_metrics
    action.trigger()
    QtWidgets.QApplication.processEvents()

    controller = view.correction_metrics
    assert controller.enabled
    panel = controller.panel
    assert panel.isWindow()
    assert panel.windowType() == QtCore.Qt.WindowType.Tool
    assert view.right_sidebar.isHidden()
    assert view.right_sidebar.layout().indexOf(panel) == -1
    assert panel.isVisible()
    panel.resize(360, 320)
    QtWidgets.QApplication.processEvents()
    scroll = panel.findChild(QtWidgets.QScrollArea)
    assert scroll.verticalScrollBar().maximum() > 0

    assert panel.field_text("transactions") == "0"
    shape = Shape(label="person", shape_type="rectangle")
    shape.points = [QtCore.QPointF(10, 10), QtCore.QPointF(40, 40)]
    assert controller.edit("create", changed=[shape])
    controller.tick()
    assert panel.field_text("transactions") == "0"
    panel.refresh_button.click()
    assert panel.field_text("transactions") == "1"

    assert panel.close()
    assert not panel.isVisible()
    assert controller.enabled
    assert controller._clock_adapter.heartbeat.isActive()
    shape.label = "vehicle"
    assert controller.edit("relabel", changed=[shape])
    assert not controller.refresh_panel()

    action.trigger()
    assert view.correction_metrics is controller
    assert controller.panel is panel
    assert panel.isVisible()
    assert panel.field_text("transactions") == "2"
    assert view.right_sidebar.isHidden()

    SettingsRuntimeApplier(view).apply_correction_metrics(False)
    assert view.correction_metrics is None
    assert panel.isHidden()


def test_failed_panel_open_is_visible_and_starts_no_session(
    loaded_view, tmp_path, monkeypatch
):
    view = loaded_view
    view._config["correction_metrics_enabled"] = True
    monkeypatch.setattr(
        CorrectionMetricsController, "_build_panel", lambda _: None
    )
    error = Mock()
    monkeypatch.setattr(view, "error_message", error)

    view.actions.open_correction_metrics.trigger()

    assert "无法打开统计面板" in error.call_args.args[1]
    assert view.correction_metrics is None
    assert not (tmp_path / "metrics").exists()
