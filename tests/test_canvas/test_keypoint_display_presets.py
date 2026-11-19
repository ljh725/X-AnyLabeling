"""Regression coverage for keypoint display without changing annotations."""

import json
from dataclasses import replace

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

from anylabeling import user_config
from anylabeling.config import get_config
from anylabeling.resources import resources
from anylabeling.views.labeling.keypoint_display import (
    PREFERENCE,
    KeypointConfigError,
    KeypointPreferences,
    read_keypoint_preferences,
)
from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.widgets.canvas import Canvas
from anylabeling.views.labeling.widgets.keypoint_display_dialog import (
    KeypointDisplayDialog,
    KeypointLegend,
)

Qt = QtCore.Qt
PRESS = QtCore.QEvent.Type.MouseButtonPress
MOVE = QtCore.QEvent.Type.MouseMove
RELEASE = QtCore.QEvent.Type.MouseButtonRelease


def point(x, y, label="r_elb", group=None, *, locked=False, difficult=False):
    shape = Shape(label=label, shape_type="point", group_id=group)
    shape.points = [QtCore.QPointF(x, y)]
    shape.locked = locked
    shape.difficult = difficult
    shape.close()
    return shape


def rectangle(x, y, group):
    shape = Shape(label="person", shape_type="rectangle", group_id=group)
    shape.points = [
        QtCore.QPointF(x + dx, y + dy)
        for dx, dy in ((0, 0), (50, 0), (50, 50), (0, 50))
    ]
    shape.close()
    return shape


def mouse(
    widget, kind, x, y, held=False, modifiers=Qt.KeyboardModifier.NoModifier
):
    pos = widget._image_to_widget_transform().map(QtCore.QPointF(x, y))
    button = (
        Qt.MouseButton.NoButton if kind == MOVE else Qt.MouseButton.LeftButton
    )
    buttons = (
        Qt.MouseButton.LeftButton
        if held or kind == PRESS
        else Qt.MouseButton.NoButton
    )
    event = QtGui.QMouseEvent(kind, pos, pos, button, buttons, modifiers)
    QtWidgets.QApplication.sendEvent(widget, event)


@pytest.fixture
def canvas(qt_application):
    widget = Canvas(parent=None)
    pixmap = QtGui.QPixmap(180, 160)
    pixmap.fill(QtGui.QColor("black"))
    widget.load_pixmap(pixmap)
    widget.resize(180, 160)
    widget.set_keypoint_preferences(
        replace(KeypointPreferences(), enabled=True)
    )

    def select(shapes):
        for shape in widget.selected_shapes:
            shape.selected = False
        widget.selected_shapes = shapes
        for shape in shapes:
            shape.selected = True

    widget.selection_changed.connect(select)
    yield widget
    widget.close()
    widget.restore_cursor()


def test_defaults_aliases_and_conflict_diagnostics():
    default = read_keypoint_preferences(None)
    assert not default.enabled
    assert read_keypoint_preferences(default.to_config()) == default
    definitions = default.by_label()
    assert definitions["right_elbow"] is definitions["r_elb"]
    assert definitions["r_elb"].symbol == definitions["l_elb"].symbol
    assert "R_ELB" not in definitions
    data = default.to_config()
    data["definitions"][0]["aliases"].append("r_elb")
    with pytest.raises(KeypointConfigError, match="duplicate_alias") as error:
        read_keypoint_preferences(data)
    assert error.value.values == ("r_elb", "Nose")
    data["definitions"][0]["aliases"].remove("r_elb")
    data["definitions"][0]["name"] = "Right elbow"
    with pytest.raises(KeypointConfigError, match="duplicate_name"):
        read_keypoint_preferences(data)


def test_manager_previews_and_commits_independent_sizes(canvas):
    committed = []
    dialog = KeypointDisplayDialog(
        canvas.keypoint_markers.preferences,
        lambda value: committed.append(value) or True,
    )
    try:
        dialog._symbol_size.setValue(14)
        dialog._dim_size.setValue(6)
        dialog._table.item(0, dialog.NAME).setText("Tip")
        dialog._save()
        assert committed[0].symbol_size == 14
        assert committed[0].dim_size == 6
        assert committed[0].by_label()["nose"].name == "Tip"
    finally:
        dialog.close()


def test_nearest_margin_ties_and_hidden_tooltip(canvas):
    first = point(50, 50, "custom point")
    second = point(55, 50, "r_elb", locked=True, difficult=True)
    canvas.load_shapes([first, second])
    assert canvas._shape_hit_candidates(QtCore.QPointF(42.5, 50))[0] is first
    assert canvas._shape_hit_candidates(QtCore.QPointF(52.5, 50))[0] is second
    canvas.select_shapes([first])
    assert canvas._shape_hit_candidates(QtCore.QPointF(52.5, 50))[0] is first
    mouse(canvas, MOVE, 55, 50)
    assert canvas.h_shape is second
    assert canvas.toolTip() == "Locked shape 'r_elb'"
    mouse(canvas, PRESS, 55, 50)
    mouse(canvas, MOVE, 60, 50, held=True)
    mouse(canvas, RELEASE, 60, 50)
    assert second.points == [QtCore.QPointF(55, 50)]
    mouse(canvas, MOVE, 55, 50)
    canvas.set_shape_visible(second, False)
    assert not canvas.toolTip()
    assert second not in canvas._shape_hit_candidates(QtCore.QPointF(55, 50))
    second.visible = False
    canvas.set_shape_visible(second, True)
    assert second not in canvas._shape_hit_candidates(QtCore.QPointF(55, 50))
    second.visible = True
    assert second in canvas._shape_hit_candidates(QtCore.QPointF(55, 50))


def test_preset_uses_native_label_painting_and_hover_text(canvas, monkeypatch):
    left = point(50, 50, "l_sho", 0)
    right = point(110, 90, "r_sho", 0)
    canvas.load_shapes([left, right])
    canvas.show_labels = True
    canvas.show_labels_only_selected = True
    drawn = set()
    draw_text = QtGui.QPainter.drawText

    def record_text(painter, *args):
        if isinstance(args[-1], str):
            drawn.add(args[-1])
        return draw_text(painter, *args)

    monkeypatch.setattr(QtGui.QPainter, "drawText", record_text)

    def labels():
        drawn.clear()
        canvas.grab()
        return drawn & {"l_sho (0)", "r_sho (0)"}

    assert labels() == set()
    mouse(canvas, MOVE, 50, 50)
    assert labels() == {"l_sho (0)"}
    assert canvas.toolTip() == "Click & drag to move shape 'l_sho'"

    mouse(canvas, PRESS, 50, 50)
    mouse(canvas, RELEASE, 50, 50)
    mouse(canvas, MOVE, 50, 50)
    assert canvas.toolTip() == "Click & drag to move point of shape 'l_sho'"
    mouse(canvas, MOVE, 110, 90)
    assert labels() == {"l_sho (0)", "r_sho (0)"}
    mouse(canvas, MOVE, 150, 120)
    assert labels() == {"l_sho (0)"}

    canvas.select_shapes([])
    canvas.show_labels_only_selected = False
    assert labels() == {"l_sho (0)", "r_sho (0)"}
    canvas.set_shape_visible(right, False)
    assert labels() == {"l_sho (0)"}
    canvas.show_labels = False
    assert labels() == set()


def test_disabled_preset_restores_legacy_point_hit_radius(canvas):
    target = point(50, 50, "unmapped")
    canvas.load_shapes([target])
    position = QtCore.QPointF(69, 50)
    assert not canvas._shape_hit_candidates(position)
    canvas.set_keypoint_preferences(KeypointPreferences())
    assert canvas._shape_hit_candidates(position) == [target]


def test_narrow_legend_is_one_keyboard_scrollable_row(qt_application):
    legend = KeypointLegend()
    legend.resize(200, legend.height())
    legend.set_entries(
        tuple((f"Body part {index}", "circle") for index in range(8))
    )
    legend.show()
    try:
        qt_application.processEvents()
        assert legend.horizontalScrollBar().maximum() > 0
        legend.setCurrentRow(0)
        QtTest.QTest.keyClick(legend, Qt.Key.Key_End)
        assert legend.currentRow() == 7
        assert legend.horizontalScrollBar().value() > 0
        assert legend.accessibleName() == "Keypoint Legend"
    finally:
        legend.close()


def test_click_ctrl_click_and_drag_use_common_point_target(canvas):
    first, second = point(54, 50), point(58, 50)
    canvas.load_shapes([first, second])
    mouse(canvas, MOVE, 54, 50)
    assert canvas.h_shape is first and canvas.h_vertex is None
    mouse(canvas, PRESS, 58, 50)
    mouse(canvas, RELEASE, 58, 50)
    assert canvas.selected_shapes == [second]
    ctrl = Qt.KeyboardModifier.ControlModifier
    mouse(canvas, PRESS, 54, 50, modifiers=ctrl)
    mouse(canvas, RELEASE, 54, 50, modifiers=ctrl)
    assert canvas.selected_shapes == [second, first]
    canvas.select_shapes([])
    mouse(canvas, PRESS, 54, 50)
    mouse(canvas, MOVE, 64, 51, held=True)
    mouse(canvas, RELEASE, 64, 51)
    assert first.points == [QtCore.QPointF(64, 51)]
    assert second.points == [QtCore.QPointF(58, 50)]


def test_editable_rectangle_corner_keeps_drag_when_overlapping_point(canvas):
    box = rectangle(40, 40, 0)
    overlap = point(40, 40, group=0)
    nearby = point(50, 51, group=1)
    canvas.load_shapes([box, overlap, nearby])
    canvas.select_shapes([box])
    assert canvas._shape_hit_candidates(QtCore.QPointF(40, 40))[:2] == [
        box,
        overlap,
    ]
    mouse(canvas, PRESS, 40, 40)
    mouse(canvas, MOVE, 50, 51, held=True)
    mouse(canvas, RELEASE, 50, 51)
    assert box.points[0] == QtCore.QPointF(50, 51)
    assert overlap.points[0] == QtCore.QPointF(40, 40)


def test_focus_includes_group_zero_and_handles_ambiguous_and_mixed_groups(
    canvas,
):
    box = rectangle(20, 20, 0)
    left, right = point(55, 55, "l_sho", 0), point(115, 55, "r_sho", 1)
    custom = point(135, 55, "custom")
    canvas.load_shapes([box, left, right, custom])
    for shapes, expected in (
        ([], None),
        ([box], 0),
        ([left, box], 0),
        ([left, right], None),
        ([custom], None),
    ):
        canvas.select_shapes(shapes)
        assert canvas._keypoint_focus_context()[0] == expected
    canvas.select_shapes([left])
    context = canvas._keypoint_focus_context()
    assert canvas.keypoint_markers.style(right, context)[:2] == ("circle", 5)
    assert canvas.keypoint_markers.style(custom, context)[:2] == ("circle", 11)
    canvas.load_shapes([rectangle(25, 25, 0)], replace=False)
    canvas.select_shapes([left])
    assert canvas._keypoint_focus_context()[0] is None
    canvas.select_shapes([right])
    assert canvas.keypoint_markers.style(
        left, canvas._keypoint_focus_context()
    )[:2] == ("square", 11)


@pytest.mark.parametrize("scale,dpr", [(1, 1), (1.7, 1.25), (2, 2)])
def test_markers_follow_projection_dpr_and_backdrop(canvas, scale, dpr):
    canvas.show_labels = False  # Sample the marker without a native leader.
    image = QtGui.QImage(180, 160, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("black"))
    painter = QtGui.QPainter(image)
    painter.fillRect(85, 0, 95, 160, QtGui.QColor("white"))
    painter.end()
    canvas.load_pixmap(QtGui.QPixmap.fromImage(image))
    left, right = point(33, 35, "l_sho"), point(103, 35, "r_sho")
    canvas.load_shapes([left, right])
    canvas.scale = scale
    canvas.shape_opacity = 0
    canvas.resize(round(180 * scale), round(160 * scale))
    target = QtGui.QPixmap(
        round(canvas.width() * dpr), round(canvas.height() * dpr)
    )
    target.setDevicePixelRatio(dpr)
    canvas.render(target)
    frame = target.toImage()
    for shape, color, backdrop in (
        (left, "#f79038", "black"),
        (right, "#53a6ff", "white"),
    ):
        center = canvas._image_to_widget_transform().map(shape.points[0]) * dpr
        x, y = round(center.x()), round(center.y())
        assert frame.pixelColor(x, y).name() == color
        assert (
            frame.pixelColor(x, y + round(9 * dpr)).name()
            == QtGui.QColor(backdrop).name()
        )
        outline = canvas.keypoint_markers._outline(
            canvas.pixmap, None, 0, shape.points[0], 4
        )
        assert (outline.lightness() > 128) == (backdrop == "black")
        assert (
            canvas._shape_hit_candidates(
                shape.points[0] + QtCore.QPointF(7 / scale, 0)
            )[0]
            is shape
        )
        assert not canvas._shape_hit_candidates(
            shape.points[0] + QtCore.QPointF(10 / scale, 0)
        )


def test_window_preferences_status_legend_and_annotation_isolation(
    qt_application, tmp_path, monkeypatch
):
    from anylabeling.views.labeling.label_widget import CHECKED_FIELD
    from anylabeling.views.mainwindow import MainWindow

    config_path = tmp_path / "config.yaml"
    config_path.write_text("{}", encoding="utf-8")
    config = get_config(str(config_path))
    window = MainWindow(qt_application, config=config)
    view = window.labeling_widget.view
    try:
        image = QtGui.QImage(180, 160, QtGui.QImage.Format.Format_RGB32)
        image.fill(QtGui.QColor("white"))
        first_path, second_path = (
            tmp_path / "first.png",
            tmp_path / "second.png",
        )
        assert image.save(str(first_path)) and image.save(str(second_path))
        assert view.load_file(str(first_path))
        left = point(60, 55, "l_sho", 0, locked=True, difficult=True)
        left.description = "original description"
        right, hip = point(75, 55, "r_sho", 0), point(100, 55, "r_hip", 0)
        view.load_shapes([left, right, hip])
        view.other_data[CHECKED_FIELD] = "failed"
        before = [shape.to_dict() for shape in view.canvas.shapes]
        before_save = tmp_path / "before.json"
        after_save = tmp_path / "after.json"
        assert view.save_labels(str(before_save))
        visualization = view.canvas.render_visualization(
            view.canvas.pixmap, view.canvas.shapes
        )
        backups = len(view.canvas.shapes_backups)
        assert not view.canvas.keypoint_markers.preferences.enabled
        view._keypoint_enable_action.trigger()
        view._keypoint_legend_action.trigger()
        assert view.canvas.keypoint_markers.preferences.enabled
        assert [
            view.keypoint_legend.item(i).text()
            for i in range(view.keypoint_legend.count())
        ] == ["Shoulder", "Hip"]
        view.statusBar().clearMessage()
        view.canvas.select_shapes([left])
        view.show_shape(50, 60, QtCore.QPointF(60, 55))
        message = view.statusBar().currentMessage()
        assert "Left shoulder" in message and "l_sho" in message
        assert (
            "Group 0" in message
            and "Locked" in message
            and "Difficult" in message
        )
        assert "H: 50, W: 60" in message
        assert view.shape_text_edit.toPlainText() == "original description"
        tip = QtGui.QStatusTipEvent("Click & drag to move shape 'l_sho'")
        qt_application.sendEvent(window, tip)
        assert view.statusBar().currentMessage() == message
        view.status("Saving annotation", delay=20)
        qt_application.sendEvent(window, QtGui.QStatusTipEvent(""))
        view.canvas.select_shapes([right])
        assert view.statusBar().currentMessage() == "Saving annotation"
        timer = QtCore.QElapsedTimer()
        timer.start()
        while (
            "r_sho" not in view.statusBar().currentMessage()
            and timer.elapsed() < 1000
        ):
            QtTest.QTest.qWait(10)
        assert "r_sho" in view.statusBar().currentMessage()
        view.canvas.select_shapes([left, right])
        assert "l_sho" not in view.statusBar().currentMessage()
        qt_application.sendEvent(window, tip)
        assert view.statusBar().currentMessage() == tip.tip()
        view.set_label_filter_value("r_hip")
        assert not view.canvas.keypoint_visible(left)
        assert left not in view.canvas._shape_hit_candidates(left.points[0])
        view.set_label_filter_value("")
        view.toggle_visibility_shapes(False)
        assert not view.canvas._shape_hit_candidates(hip.points[0])
        view.toggle_visibility_shapes(True)
        assert view.canvas._shape_hit_candidates(hip.points[0])[0] is hip
        view.canvas.select_shapes([])
        assert [shape.to_dict() for shape in view.canvas.shapes] == before
        assert len(view.canvas.shapes_backups) == backups
        assert view.save_labels(str(after_save))
        assert json.loads(
            before_save.read_text(encoding="utf-8")
        ) == json.loads(after_save.read_text(encoding="utf-8"))
        assert (
            view.canvas.render_visualization(
                view.canvas.pixmap, view.canvas.shapes
            )
            == visualization
        )

        previous = view.canvas.keypoint_markers.preferences
        with monkeypatch.context() as patch:

            def fail(_):
                raise user_config.ConfigWriteError("test write failure")

            patch.setattr(user_config, "save_patch", fail)
            patch.setattr(view, "error_message", lambda *_: None)
            view._keypoint_enable_action.trigger()
            assert view._keypoint_enable_action.isChecked()
            assert view.canvas.keypoint_markers.preferences == previous
        assert view.load_file(str(second_path))
        assert view.keypoint_legend.count() == 0
        assert view.canvas.keypoint_markers.preferences == previous
    finally:
        window.close()

    user_config.end_session()
    assert (
        read_keypoint_preferences(get_config(str(config_path))[PREFERENCE])
        == previous
    )


@pytest.mark.parametrize(
    "language, manager, shoulder",
    [
        ("en_US", "Keypoint Display Manager", "Left shoulder"),
        ("zh_CN", "关键点显示管理器", "左肩"),
        ("ja_JP", "キーポイント表示マネージャー", "左肩"),
        ("ko_KR", "키포인트 표시 관리자", "왼쪽 어깨"),
    ],
)
def test_embedded_keypoint_localization(language, manager, shoulder):
    translator = QtCore.QTranslator()
    assert translator.load(f":/languages/translations/{language}.qm")
    assert (
        translator.translate("KeypointDisplay", "Keypoint Display Manager")
        == manager
    )
    assert translator.translate("KeypointDisplay", "Left shoulder") == shoulder
