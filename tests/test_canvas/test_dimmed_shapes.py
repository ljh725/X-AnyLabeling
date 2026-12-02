"""Painting and hit testing for filtered canvas shapes."""

import pytest
from unittest.mock import patch

from PyQt6 import QtCore, QtGui, QtTest
from PyQt6.QtCore import Qt

from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.widgets.canvas import Canvas


def rectangle(label, bounds, color, group_id=None):
    left, top, right, bottom = bounds
    shape = Shape(label=label, shape_type="rectangle", group_id=group_id)
    shape.points = [
        QtCore.QPointF(left, top),
        QtCore.QPointF(right, top),
        QtCore.QPointF(right, bottom),
        QtCore.QPointF(left, bottom),
    ]
    shape.close()
    shape.line_color = QtGui.QColor(color)
    return shape


@pytest.fixture
def canvas(qt_application):
    widget = Canvas(parent=None)
    widget.resize(200, 200)
    widget.pixmap = QtGui.QPixmap(200, 200)
    widget.pixmap.fill(Qt.GlobalColor.black)

    def apply_selection(shapes):
        for shape in widget.selected_shapes:
            shape.selected = False
        widget.selected_shapes = shapes
        for shape in shapes:
            shape.selected = True

    widget.selection_changed.connect(apply_selection)
    yield widget
    widget.restore_cursor()
    widget.deleteLater()
    qt_application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def send(canvas, kind, point, *, held=False, modifiers=Qt.KeyboardModifier.NoModifier):
    pos = QtCore.QPointF(*point)
    button = Qt.MouseButton.LeftButton
    event = QtGui.QMouseEvent(
        kind,
        pos,
        pos,
        Qt.MouseButton.NoButton if kind == QtCore.QEvent.Type.MouseMove else button,
        button if held or kind == QtCore.QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton,
        modifiers,
    )
    {
        QtCore.QEvent.Type.MouseMove: canvas.mouseMoveEvent,
        QtCore.QEvent.Type.MouseButtonPress: canvas.mousePressEvent,
        QtCore.QEvent.Type.MouseButtonRelease: canvas.mouseReleaseEvent,
    }[kind](event)


def test_dimmed_outline_is_faint_and_drawn_under_visible_shapes(canvas):
    front = rectangle("front", (80, 60, 160, 110), "lime")
    front.line_width = 2
    dim = rectangle("dimmed", (30, 60, 140, 130), "red")
    dim.fill = True
    dim.line_width = 5
    canvas.show_labels = True
    canvas.show_masks = True
    canvas.shapes = [front, dim]
    canvas.set_dimmed_shapes({dim})
    image = QtGui.QImage(200, 200, QtGui.QImage.Format.Format_RGB32)
    canvas.render(image)

    faint = image.pixelColor(50, 60)
    assert 10 <= faint.red() <= 46
    assert faint.green() == faint.blue() == 0
    assert image.pixelColor(100, 60).green() > 200
    assert image.pixelColor(100, 60).red() == 0
    assert image.pixelColor(50, 64) == QtGui.QColor("black")
    assert image.pixelColor(50, 95) == QtGui.QColor("black")
    assert all(
        image.pixelColor(x, y) == QtGui.QColor("black")
        for x in range(30, 70) for y in range(35, 57)
    )


def test_dimmed_shapes_do_not_capture_hover_click_or_marquee(canvas):
    dim = rectangle("dim", (40, 50, 100, 130), "red")
    front = rectangle("front", (75, 65, 145, 115), "lime")
    canvas.load_shapes([front, dim])
    canvas.set_rectangle_edge_enabled(True)
    canvas.set_dimmed_shapes({dim})

    move = QtCore.QEvent.Type.MouseMove
    press = QtCore.QEvent.Type.MouseButtonPress
    release = QtCore.QEvent.Type.MouseButtonRelease
    send(canvas, move, (100, 90))
    assert canvas.h_shape is front
    assert canvas._hover_rect_edge is None
    send(canvas, press, (100, 90))
    send(canvas, release, (100, 90))
    assert canvas.selected_shapes == [front]

    canvas.deselect_shape()
    send(canvas, move, (40, 90))
    assert canvas.h_shape is None
    assert canvas._hover_rect_edge is None
    ctrl = Qt.KeyboardModifier.ControlModifier
    send(canvas, press, (25, 40), modifiers=ctrl)
    send(canvas, move, (70, 145), held=True, modifiers=ctrl)
    send(canvas, release, (70, 145), modifiers=ctrl)
    assert not canvas.selected_shapes
    send(canvas, press, (25, 40), modifiers=ctrl)
    send(canvas, move, (150, 145), held=True, modifiers=ctrl)
    send(canvas, release, (150, 145), modifiers=ctrl)
    assert canvas.selected_shapes == [front]


def test_filter_releases_selection_and_blocks_group_selection_of_dimmed_member(canvas):
    dim = rectangle("dim", (30, 60, 70, 130), "red", group_id=1)
    front = rectangle("front", (80, 60, 160, 110), "lime", group_id=1)
    canvas.load_shapes([front, dim])
    canvas.select_shapes([dim])
    canvas.set_dimmed_shapes({dim})
    assert canvas.selected_shapes == []
    assert canvas.delete_selected() == []

    canvas.show_groups = True
    canvas._select_group(1, QtCore.QPointF(150, 110))
    assert canvas.selected_shapes == [front]
    assert canvas.group_move_targets() == [front]


def _render(canvas):
    image = QtGui.QImage(200, 200, QtGui.QImage.Format.Format_RGB32)
    canvas.render(image)
    return image


def test_corner_brackets_leave_middle_blank_and_keep_full_edge_hit(canvas):
    target = rectangle("target", (30, 60, 150, 160), "lime")
    canvas.shapes = [target]
    canvas.show_masks = True
    canvas.set_rectangle_edge_enabled(True)
    canvas.set_corner_brackets_enabled(True)
    image = _render(canvas)
    assert image.pixelColor(39, 60).green() > 0
    assert image.pixelColor(90, 60) == QtGui.QColor("black")
    assert image.pixelColor(90, 90) == QtGui.QColor("black")

    send(canvas, QtCore.QEvent.Type.MouseMove, (90, 61))
    assert canvas.h_shape is target
    assert canvas._hover_rect_edge == (target, "top")
    assert _render(canvas).pixelColor(90, 60) != QtGui.QColor("black")
    canvas.select_shapes([target])
    send(canvas, QtCore.QEvent.Type.MouseMove, (180, 180))
    assert _render(canvas).pixelColor(90, 60) != QtGui.QColor("black")


@pytest.mark.parametrize(
    ("span", "expected"),
    [(10, 4.2), (30, 6), (100, 18), (250, 28)],
)
def test_rectangle_corner_arms_are_clamped(canvas, span, expected):
    target = rectangle("target", (2, 3, 2 + span, 3 + span), "lime")
    target.scale = 1
    path = target._rectangle_brackets()
    assert path.elementAt(0).x - 2 == pytest.approx(expected)
    assert path.elementAt(2).y - 3 == pytest.approx(expected)
    assert path.boundingRect() == target.bounding_rect()


def test_spotlight_follows_hover_locks_selection_and_preserves_filter(canvas):
    first = rectangle("first", (20, 60, 70, 130), "lime")
    second = rectangle("second", (90, 60, 145, 130), "red")
    filtered = rectangle("filtered", (155, 60, 195, 130), "blue")
    canvas.load_shapes([first, second, filtered])
    canvas.set_dimmed_shapes({filtered})
    canvas.show_labels_only_selected = True
    canvas.cross_line_show = False
    canvas.set_hover_spotlight_enabled(True)

    move = QtCore.QEvent.Type.MouseMove
    send(canvas, move, (45, 90))
    assert canvas.h_shape is first
    assert canvas.label_text_visible(first)
    assert not canvas._overlay_visible(second)
    assert _render(canvas).pixelColor(120, 60).red() <= 46
    with patch.object(canvas, "update") as update:
        send(canvas, move, (46, 91))
    update.assert_not_called()

    send(canvas, move, (115, 90))
    assert canvas.h_shape is second and not canvas._overlay_visible(first)
    send(canvas, move, (5, 5))
    assert all(canvas._overlay_visible(shape) for shape in (first, second))

    canvas.select_shapes([first])
    second.selected = True
    send(canvas, move, (115, 90))
    assert canvas.selected_shapes == [first] and canvas.h_shape is None
    assert canvas._shape_hit_candidates(QtCore.QPointF(115, 90)) == []
    second.selected = False
    canvas.hide_backround = True
    canvas.set_hiding(True)
    assert _render(canvas).pixelColor(120, 60) == QtGui.QColor("black")
    canvas.hide_backround = False
    canvas.set_hiding(False)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (115, 90))
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (115, 90))
    assert canvas.selected_shapes == []
    assert canvas._overlay_visible(second)
    assert canvas.dimmed_shapes == {filtered}


@pytest.mark.parametrize("right", [130, 162, 170])
def test_overlap_crossing_keeps_hover_until_leaving_current_box(canvas, right):
    first = rectangle("first", (20, 40, 120, 140), "red")
    second = rectangle("second", (70, 40, right, 140), "lime")
    canvas.load_shapes([first, second])
    canvas.set_rectangle_edge_enabled(True)
    canvas.set_hover_spotlight_enabled(True)
    changes = []
    canvas.shape_hover_changed.connect(lambda: changes.append(canvas.h_shape))

    for x in range(50, right - 5):
        send(canvas, QtCore.QEvent.Type.MouseMove, (x, 90))
        if x == 119:
            assert canvas._hover_rect_edge == (first, "right")

    assert changes == [first, second]


def test_hover_enters_much_smaller_contained_rectangle(canvas):
    outer = rectangle("outer", (20, 20, 120, 120), "red")
    inner = rectangle("inner", (30, 30, 110, 110), "lime")
    canvas.load_shapes([outer, inner])
    canvas.set_rectangle_edge_enabled(True)
    move = QtCore.QEvent.Type.MouseMove

    for x, expected in [(25, outer), (31, inner), (80, inner), (115, outer)]:
        send(canvas, move, (x, 70))
        assert canvas.h_shape is expected


def test_overlap_cycles_with_tab_and_wheel_and_resets_after_movement(canvas):
    below = rectangle("below", (30, 50, 130, 150), "red")
    above = rectangle("above", (60, 50, 150, 150), "lime")
    canvas.load_shapes([below, above])
    canvas.set_hover_spotlight_enabled(True)
    messages = []
    canvas.overlap_focus_changed.connect(messages.append)
    pos = QtCore.QPointF(85, 90)
    move = QtCore.QEvent.Type.MouseMove
    send(canvas, move, (45, 90))
    send(canvas, move, (85, 90))
    assert canvas.h_shape is below
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Tab)
    assert canvas.h_shape is above
    assert messages[-1] == "Overlap focus 1/2: above"
    wheel = QtGui.QWheelEvent(
        pos, pos, QtCore.QPoint(), QtCore.QPoint(0, -120),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.AltModifier,
        Qt.ScrollPhase.NoScrollPhase, False,
    )
    canvas.wheelEvent(wheel)
    assert canvas.h_shape is below
    assert messages[-1] == "Overlap focus 2/2: below"
    send(canvas, move, (88, 90))
    assert canvas.h_shape is below
    send(canvas, move, (90, 90))
    assert canvas.h_shape is above and messages[-1] == ""
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Tab)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (90, 90))
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (90, 90))
    assert canvas.selected_shapes == [below]
    assert canvas._overlap_cycle_shape is None


def test_overlap_delete_does_not_target_a_locked_or_uncycled_shape(canvas):
    locked = rectangle("locked", (30, 50, 130, 150), "red")
    locked.locked = True
    front = rectangle("front", (30, 50, 130, 150), "lime")
    canvas.load_shapes([locked, front])
    canvas.set_hover_spotlight_enabled(True)
    requested = []
    canvas.overlap_delete_requested.connect(requested.append)
    send(canvas, QtCore.QEvent.Type.MouseMove, (70, 90))
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Delete)
    assert not requested
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Tab)
    assert canvas.h_shape is locked
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Delete)
    assert not requested
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Tab)
    QtTest.QTest.keyClick(canvas, Qt.Key.Key_Delete)
    assert requested == [front]


def test_normal_delete_does_not_leave_an_obsolete_spotlight(canvas):
    first = rectangle("first", (20, 60, 70, 130), "lime")
    second = rectangle("second", (90, 60, 145, 130), "red")
    canvas.load_shapes([first, second])
    canvas.set_hover_spotlight_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseMove, (45, 90))
    canvas.select_shapes([first])
    assert canvas.delete_selected() == [first]
    assert canvas.h_shape is None
    assert canvas._overlay_visible(second)


def test_corner_brackets_stay_bracketed_when_dimmed_by_filter_or_spotlight(
    canvas,
):
    focus = rectangle("focus", (10, 20, 70, 80), "lime")
    other = rectangle("other", (90, 20, 190, 100), "red")
    filtered = rectangle("filtered", (10, 110, 110, 190), "red")
    canvas.load_shapes([focus, other, filtered])
    canvas.set_dimmed_shapes({filtered})
    canvas.set_corner_brackets_enabled(True)
    canvas.set_hover_spotlight_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseMove, (40, 50))
    assert canvas.h_shape is focus

    image = QtGui.QImage(200, 200, QtGui.QImage.Format.Format_RGB32)
    canvas.render(image)
    assert image.pixelColor(40, 20).green() > 200
    assert 10 <= image.pixelColor(95, 20).red() <= 46
    assert image.pixelColor(140, 20) == QtGui.QColor("black")
    assert 10 <= image.pixelColor(15, 110).red() <= 46
    assert image.pixelColor(60, 110) == QtGui.QColor("black")
