"""Painting and hit testing for filtered canvas shapes."""

import pytest
from PyQt6 import QtCore, QtGui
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
