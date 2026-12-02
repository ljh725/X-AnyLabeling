"""Interaction contracts for selected-rectangle edge editing."""

from collections.abc import Iterator

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.widgets.canvas import Canvas


@pytest.fixture(scope="module")
def app() -> QtWidgets.QApplication:
    """Create the Qt application for canvas tests."""
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def canvas(app: QtWidgets.QApplication) -> Iterator[Canvas]:
    """Create a selected rectangle on an in-memory image."""
    widget = Canvas(parent=None)
    widget.pixmap = QtGui.QPixmap(300, 300)
    widget.resize(300, 300)
    shape = Shape(label="person", shape_type="rectangle")
    shape.points = [
        QtCore.QPointF(100, 100),
        QtCore.QPointF(200, 100),
        QtCore.QPointF(200, 200),
        QtCore.QPointF(100, 200),
    ]
    shape.close()
    shape.selected = True
    widget.shapes = [shape]
    widget.selected_shapes = [shape]
    widget.store_shapes()
    yield widget
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def send(
    canvas: Canvas,
    kind: QtCore.QEvent.Type,
    point: tuple[float, float],
    held: bool = False,
    modifiers: QtCore.Qt.KeyboardModifier = QtCore.Qt.KeyboardModifier.NoModifier,
) -> None:
    """Send a normal left-button event at an image-space point."""
    pos = (QtCore.QPointF(*point) + canvas.offset_to_center()) * canvas.scale
    button = (
        QtCore.Qt.MouseButton.NoButton
        if kind == QtCore.QEvent.Type.MouseMove
        else QtCore.Qt.MouseButton.LeftButton
    )
    buttons = (
        QtCore.Qt.MouseButton.LeftButton
        if held or kind == QtCore.QEvent.Type.MouseButtonPress
        else QtCore.Qt.MouseButton.NoButton
    )
    event = QtGui.QMouseEvent(
        kind, pos, pos, button, buttons, modifiers
    )
    {
        QtCore.QEvent.Type.MouseMove: canvas.mouseMoveEvent,
        QtCore.QEvent.Type.MouseButtonPress: canvas.mousePressEvent,
        QtCore.QEvent.Type.MouseButtonRelease: canvas.mouseReleaseEvent,
    }[kind](event)


def bounds(shape: Shape) -> tuple[float, float, float, float]:
    """Return the rectangle bounds."""
    xs = [point.x() for point in shape.points]
    ys = [point.y() for point in shape.points]
    return min(xs), min(ys), max(xs), max(ys)


def _make_rectangle(label, left, top, right, bottom):
    shape = Shape(label=label, shape_type="rectangle")
    shape.points = [
        QtCore.QPointF(left, top),
        QtCore.QPointF(right, top),
        QtCore.QPointF(right, bottom),
        QtCore.QPointF(left, bottom),
    ]
    shape.close()
    return shape


@pytest.fixture
def unselected_canvas(canvas: Canvas) -> Canvas:
    """Enable preselection and reflect the widget's selection signal."""
    canvas.shapes[0].selected = False
    canvas.selected_shapes = []
    canvas.set_rectangle_edge_enabled(True)

    def apply_selection(shapes):
        for shape in canvas.selected_shapes:
            shape.selected = False
        canvas.selected_shapes = shapes
        for shape in shapes:
            shape.selected = True

    canvas.selection_changed.connect(apply_selection)
    return canvas


@pytest.mark.parametrize(
    ("point", "edge", "cursor", "other_edge_point"),
    [
        ((100, 150), "left", QtCore.Qt.CursorShape.SizeHorCursor, (150, 100)),
        ((150, 100), "top", QtCore.Qt.CursorShape.SizeVerCursor, (100, 150)),
    ],
)
def test_preselected_edge_highlight(
    unselected_canvas, point, edge, cursor, other_edge_point
):
    canvas = unselected_canvas
    target = canvas.shapes[0]
    send(canvas, QtCore.QEvent.Type.MouseMove, point)

    assert canvas._hover_rect_edge == (target, edge)
    assert canvas.h_shape is target
    assert canvas.current_cursor() == cursor
    assert canvas.selected_shapes == []
    image = QtGui.QImage(300, 300, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtGui.QColor("black"))
    painter = QtGui.QPainter(image)
    canvas._paint_rectangle_edge(painter)
    painter.end()
    assert image.pixelColor(*point) == QtGui.QColor("white")
    assert image.pixelColor(*other_edge_point) == QtGui.QColor("black")

    send(canvas, QtCore.QEvent.Type.MouseMove, (150, 150))
    assert canvas._hover_rect_edge is None
    assert canvas.current_cursor() == QtCore.Qt.CursorShape.OpenHandCursor


def test_unselected_rectangle_does_not_capture_from_outside(unselected_canvas):
    canvas = unselected_canvas
    point = (99, 150)

    send(canvas, QtCore.QEvent.Type.MouseMove, point)
    assert canvas.h_shape is None
    assert canvas._hover_rect_edge is None
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, point)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, point)
    assert not canvas.selected_shapes


def test_preselected_edge_click_does_not_change_geometry_or_history(
    unselected_canvas,
):
    canvas = unselected_canvas
    target = canvas.shapes[0]
    original = bounds(target)
    undo_count = len(canvas.shapes_backups)
    moved = []
    canvas.shape_moved.connect(lambda: moved.append(True))

    send(canvas, QtCore.QEvent.Type.MouseMove, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (102, 152), held=True)
    assert canvas.selected_shapes == []
    assert canvas.interaction_in_progress()
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (102, 152))

    assert canvas.selected_shapes == [target]
    assert bounds(target) == original
    assert len(canvas.shapes_backups) == undo_count
    assert moved == []
    assert not canvas.interaction_in_progress()


@pytest.mark.parametrize("scale", [0.3, 0.5, 1.0, 2.0])
def test_preselected_edge_drag_uses_screen_dead_zone_and_one_undo(
    unselected_canvas, scale
):
    canvas = unselected_canvas
    canvas.scale = scale
    target = canvas.shapes[0]
    original = bounds(target)
    undo_count = len(canvas.shapes_backups)
    moved = []
    canvas.shape_moved.connect(lambda: moved.append(True))
    start = (101, 150)
    end = (101 - 7 / scale, 151)

    send(canvas, QtCore.QEvent.Type.MouseMove, start)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    send(
        canvas, QtCore.QEvent.Type.MouseMove, (101 - 3 / scale, 150), held=True
    )
    assert canvas.selected_shapes == []
    assert bounds(target) == original
    send(
        canvas,
        QtCore.QEvent.Type.MouseMove,
        (101 - 3.5 / scale, 150),
        held=True,
    )
    assert canvas.selected_shapes == [target]
    assert bounds(target) == pytest.approx((100 - 3.5 / scale, 100, 200, 200))
    send(canvas, QtCore.QEvent.Type.MouseMove, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)

    assert bounds(target) == pytest.approx((100 - 7 / scale, 100, 200, 200))
    assert len(canvas.shapes_backups) == undo_count + 1
    assert moved == [True]
    canvas.restore_shape()
    assert bounds(canvas.shapes[0]) == original


def test_preselected_edge_capture_is_cancelled_on_loading(unselected_canvas):
    canvas = unselected_canvas
    original = bounds(canvas.shapes[0])
    start = (100, 150)
    send(canvas, QtCore.QEvent.Type.MouseMove, start)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)

    canvas.set_loading(True)
    canvas.set_loading(False)
    send(canvas, QtCore.QEvent.Type.MouseMove, (85, 150), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (85, 150))

    assert canvas.selected_shapes == []
    assert bounds(canvas.shapes[0]) == original
    assert canvas._hover_rect_edge is None
    assert not canvas.interaction_in_progress()


@pytest.mark.parametrize("delta", [2, 12])
def test_hovered_edge_in_overlap_selects_or_resizes_only_hovered_box(
    unselected_canvas, delta
):
    canvas = unselected_canvas
    target = canvas.shapes[0]
    neighbor = _make_rectangle("neighbor", 150, 100, 242, 200)
    canvas.load_shapes([target, neighbor])
    canvas.set_corner_brackets_enabled(True)
    canvas.set_hover_spotlight_enabled(True)
    original = bounds(target), bounds(neighbor)
    undo_count = len(canvas.shapes_backups)
    move = QtCore.QEvent.Type.MouseMove

    send(canvas, move, (125, 150))
    send(canvas, move, (151, 150))
    assert canvas.h_shape is target
    assert canvas._hover_rect_edge is None
    start = (199, 150)
    end = (199 + delta, 150)
    send(canvas, move, start)
    assert canvas._hover_rect_edge == (target, "right")
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    send(canvas, move, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)

    assert canvas.selected_shapes == [target]
    assert bounds(neighbor) == original[1]
    if delta == 2:
        assert bounds(target) == original[0]
        assert len(canvas.shapes_backups) == undo_count
    else:
        assert bounds(target) == (100, 100, 200 + delta, 200)
        assert len(canvas.shapes_backups) == undo_count + 1
        canvas.restore_shape()
        assert tuple(map(bounds, canvas.shapes)) == original


@pytest.mark.parametrize(
    "modifiers",
    [
        QtCore.Qt.KeyboardModifier.ControlModifier,
        QtCore.Qt.KeyboardModifier.ShiftModifier,
        QtCore.Qt.KeyboardModifier.NoModifier,
    ],
)
def test_preselected_edge_capture_respects_modifiers_and_lock(
    unselected_canvas, modifiers
):
    canvas = unselected_canvas
    target = canvas.shapes[0]
    start = (101, 150)
    send(canvas, QtCore.QEvent.Type.MouseMove, start)
    assert canvas._hover_rect_edge == (target, "left")
    target.locked = modifiers == QtCore.Qt.KeyboardModifier.NoModifier

    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start, modifiers=modifiers)
    assert canvas._pending_hover_edge is None
    assert canvas._rectangle_edge_drag is None
    if modifiers == QtCore.Qt.KeyboardModifier.ControlModifier:
        assert canvas._marquee_start == QtCore.QPointF(*start)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, start, modifiers=modifiers)
    if target.locked:
        assert canvas.selected_shapes == [target]


@pytest.mark.parametrize(("width", "inset"), [(100, 0), (12, 2)])
def test_selected_edge_drag_takes_priority_over_overlapping_box(
    canvas: Canvas, width: int, inset: int
) -> None:
    """A valid edge or midpoint handle owns hover, drag and undo."""
    right = 100 + width
    selected = _make_rectangle("selected", 100, 100, right, 200)
    other = _make_rectangle("other", right - 5, 140, right + 20, 160)
    selected.selected = True
    canvas.shapes = [selected, other]
    canvas.selected_shapes = [selected]
    canvas.store_shapes()
    canvas.set_rectangle_edge_enabled(True)
    start = (right - inset, 150)
    end = (start[0] + 15, 150)
    assert canvas._shape_hit_candidates(QtCore.QPointF(*start))[0] is other
    original = bounds(selected), bounds(other)
    undo_count = len(canvas.shapes_backups)

    send(canvas, QtCore.QEvent.Type.MouseMove, start)
    assert canvas._rectangle_edge_hover == (selected, "right")
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    send(canvas, QtCore.QEvent.Type.MouseMove, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)

    assert bounds(selected) == (100, 100, right + 15, 200)
    assert bounds(other) == original[1]
    assert canvas.selected_shapes == [selected]
    assert len(canvas.shapes_backups) == undo_count + 1
    canvas.restore_shape()
    assert tuple(map(bounds, canvas.shapes)) == original


def test_overlapping_rectangles_keep_native_selection_outside_edge(
    canvas: Canvas,
) -> None:
    """A press away from the selected edge still selects the smaller box."""
    other = _make_rectangle("other", 165, 135, 240, 165)
    canvas.shapes.append(other)
    canvas.set_rectangle_edge_enabled(True)
    changes = []
    canvas.selection_changed.connect(changes.append)
    inside = (180, 150)
    assert canvas._shape_hit_candidates(QtCore.QPointF(*inside))[0] is other

    send(canvas, QtCore.QEvent.Type.MouseMove, inside)
    assert canvas._rectangle_edge_hover is None
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, inside)
    assert canvas._rectangle_edge_drag is None
    assert changes[-1] == [other]


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ((100, 150), (90, 150), (90, 100, 200, 200)),
        ((200, 150), (210, 150), (100, 100, 210, 200)),
        ((150, 100), (150, 90), (100, 90, 200, 200)),
        ((150, 200), (150, 210), (100, 100, 200, 210)),
    ],
)
def test_one_edge_drag_and_undo(
    canvas: Canvas,
    start: tuple[float, float],
    end: tuple[float, float],
    expected: tuple[float, float, float, float],
) -> None:
    """Dragging changes one edge, keeps selection, and can be undone."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseMove, start)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    send(canvas, QtCore.QEvent.Type.MouseMove, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)
    assert bounds(canvas.shapes[0]) == expected
    assert canvas.selected_shapes == [canvas.shapes[0]]
    canvas.restore_shape()
    assert bounds(canvas.shapes[0]) == (100, 100, 200, 200)


def test_corner_has_priority_over_edge(canvas: Canvas) -> None:
    """A corner hit is never claimed by rectangle edge editing."""
    canvas.set_rectangle_edge_enabled(True)
    assert canvas._rectangle_edge_hit(QtCore.QPointF(100, 100)) is None


def test_box_touching_image_extent_can_edit_another_edge(canvas: Canvas) -> None:
    """A box ending at image height remains editable without changing it."""
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((100, 100), (200, 100), (200, 300), (100, 300))]
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 180))
    send(canvas, QtCore.QEvent.Type.MouseMove, (90, 180), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (90, 180))
    assert bounds(shape) == (90, 100, 200, 300)


def test_hovered_edge_has_white_feedback(canvas: Canvas) -> None:
    """The selected edge retains the existing white visual feedback."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseMove, (100, 150))
    image = QtGui.QImage(300, 300, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtGui.QColor("black"))
    painter = QtGui.QPainter(image)
    canvas._paint_rectangle_edge(painter)
    painter.end()
    assert image.pixelColor(100, 150) == QtGui.QColor("white")


def test_unselected_and_locked_shapes_cannot_expose_edges(
    canvas: Canvas,
) -> None:
    """Only one visible, unlocked and selected rectangle is eligible."""
    canvas.set_rectangle_edge_enabled(True)
    canvas.shapes[0].locked = True
    assert canvas._rectangle_edge_hit(QtCore.QPointF(100, 150)) is None
    canvas.shapes[0].locked = False
    canvas.selected_shapes = []
    assert canvas._rectangle_edge_hit(QtCore.QPointF(100, 150)) is None


def test_disable_restores_active_drag(canvas: Canvas) -> None:
    """Disabling the feature cancels a live drag without adding history."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (90, 150), held=True)
    canvas.set_rectangle_edge_enabled(False)
    assert bounds(canvas.shapes[0]) == (100, 100, 200, 200)
    assert len(canvas.shapes_backups) == 1


def test_small_rectangle_inner_area_is_not_edge(canvas: Canvas) -> None:
    """A small box uses its interior for moving, not edge dragging."""
    canvas.set_rectangle_edge_enabled(True)
    canvas.shapes[0].points = [
        QtCore.QPointF(100, 100),
        QtCore.QPointF(128, 100),
        QtCore.QPointF(128, 128),
        QtCore.QPointF(100, 128),
    ]
    assert canvas._rectangle_edge_hit(QtCore.QPointF(101, 110)) is None
    assert canvas._rectangle_edge_hit(QtCore.QPointF(114, 114)) is None
    assert canvas._rectangle_edge_hit(QtCore.QPointF(98, 114))[1] == "left"


@pytest.mark.parametrize("scale", [0.3, 1.0, 2.0])
@pytest.mark.parametrize("distance", [2, 5, 10])
@pytest.mark.parametrize(
    ("box", "point", "edge"),
    [
        ((0, 100, 300, 180), (0, 140), "left"),
        ((700, 100, 999, 180), (999, 140), "right"),
        ((700, 100, 1000, 180), (1000, 140), "right"),
        ((100, 0, 180, 300), (140, 0), "top"),
        ((100, 700, 180, 999), (140, 999), "bottom"),
        ((100, 700, 180, 1000), (140, 1000), "bottom"),
    ],
)
def test_boundary_edge_has_inward_hit_band(
    canvas: Canvas, scale, distance, box, point, edge
) -> None:
    """All image edges stay reachable from inside at different zooms."""
    canvas.pixmap = QtGui.QPixmap(1000, 1000)
    canvas.scale = scale
    left, top, right, bottom = box
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((left, top), (right, top), (right, bottom), (left, bottom))]
    canvas.set_rectangle_edge_enabled(True)
    x, y = point
    delta = distance / scale
    x += delta if edge == "left" else -delta if edge == "right" else 0
    y += delta if edge == "top" else -delta if edge == "bottom" else 0
    # The last-pixel representation leaves one image pixel of outer space.
    if scale == 0.3 and distance == 10 and (right == 999 or bottom == 999):
        assert canvas._rectangle_edge_hit(QtCore.QPointF(x, y)) is None
        return
    assert canvas._rectangle_edge_hit(QtCore.QPointF(x, y)) == (shape, edge)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (x, y))
    assert canvas._rectangle_edge_drag.edge == edge


def test_imported_outside_box_can_edit_visible_edge(canvas: Canvas) -> None:
    """An imported off-image edge does not disable the other edges."""
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((-2, 100), (200, 100), (200, 200), (-2, 200))]
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (200, 150))
    assert canvas._rectangle_edge_drag is not None
    send(canvas, QtCore.QEvent.Type.MouseMove, (210, 150), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (210, 150))
    assert bounds(shape) == (-2, 100, 210, 200)
    canvas.restore_shape()
    assert bounds(canvas.shapes[0]) == (-2, 100, 200, 200)


@pytest.mark.parametrize(
    ("box", "start", "end", "expected"),
    [
        ((0, 100, 300, 180), (10, 140), (20, 140), (10, 100, 300, 180)),
        ((700, 100, 1000, 180), (990, 140), (980, 140), (700, 100, 990, 180)),
        ((100, 0, 180, 300), (140, 10), (140, 20), (100, 10, 180, 300)),
        ((100, 700, 180, 1000), (140, 990), (140, 980), (100, 700, 180, 990)),
    ],
)
def test_thin_boundary_box_drag_commits_once_and_undoes(
    canvas, box, start, end, expected
):
    """An inward press on a thin border box resizes only that edge."""
    canvas.pixmap = QtGui.QPixmap(1000, 1000)
    canvas.scale = 0.3
    left, top, right, bottom = box
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((left, top), (right, top), (right, bottom), (left, bottom))]
    canvas.store_shapes()
    baseline = len(canvas.shapes_backups)
    moves = []
    canvas.shape_moved.connect(lambda: moves.append(True))
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    assert canvas._rectangle_edge_drag is not None
    send(canvas, QtCore.QEvent.Type.MouseMove, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)
    assert bounds(shape) == pytest.approx(expected)
    assert len(canvas.shapes_backups) == baseline + 1
    assert moves == [True]
    assert canvas.selected_shapes == [shape]
    canvas.restore_shape()
    assert bounds(canvas.shapes[0]) == box


def test_thin_box_does_not_choose_far_edge_or_occupy_centre(canvas):
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((0, 100), (15, 100), (15, 200), (0, 200))]
    canvas.set_rectangle_edge_enabled(True)
    for x in (5, 7.5, 9):
        assert canvas._rectangle_edge_hit(QtCore.QPointF(x, 150)) is None
    assert canvas._rectangle_edge_hit(QtCore.QPointF(7.5, 100)) == (shape, "top")
    assert canvas._rectangle_edge_hit(QtCore.QPointF(0, 100)) is None


@pytest.mark.parametrize("scale", [0.3, 1, 2])
@pytest.mark.parametrize("edge", ["left", "right", "top", "bottom"])
def test_near_boundary_access_uses_screen_distance(canvas, scale, edge):
    canvas.pixmap = QtGui.QPixmap(1000, 1000)
    canvas.scale = scale
    def transform(x, y):
        x, y = x / scale, y / scale
        return {"left": (x, y), "right": (1000-x, y),
                "top": (y, x), "bottom": (y, 1000-x)}[edge]
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(*transform(x, y)) for x, y in
                    ((1, 100), (21, 100), (21, 200), (1, 200))]
    canvas.set_rectangle_edge_enabled(True)
    assert canvas._rectangle_edge_hit(QtCore.QPointF(*transform(3, 140))) == (shape, edge)
    assert canvas._rectangle_edge_hit(QtCore.QPointF(*transform(11, 150))) is None


@pytest.mark.parametrize("scale", [0.3, 1, 2])
def test_offset_drag_does_not_jump_and_returns_after_clamp(canvas, scale):
    canvas.scale = scale
    canvas.set_rectangle_edge_enabled(True)
    moves = []
    canvas.shape_moved.connect(lambda: moves.append(True))
    baseline = len(canvas.shapes_backups)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (105, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (106, 150), held=True)
    assert bounds(canvas.shapes[0]) == pytest.approx((101, 100, 200, 200))
    send(canvas, QtCore.QEvent.Type.MouseMove, (-100, 150), held=True)
    assert bounds(canvas.shapes[0])[0] == 0
    send(canvas, QtCore.QEvent.Type.MouseMove, (105, 150), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (105, 150))
    assert bounds(canvas.shapes[0]) == (100, 100, 200, 200)
    assert len(canvas.shapes_backups) == baseline
    assert moves == []


def test_small_midpoint_handles_are_visible_and_toggle_off(canvas):
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((0, 100), (15, 100), (15, 200), (0, 200))]
    canvas.set_rectangle_edge_enabled(True)
    image = QtGui.QImage(300, 300, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtGui.QColor("black"))
    painter = QtGui.QPainter(image)
    canvas._paint_rectangle_edge(painter)
    painter.end()
    assert image.pixelColor(7, 100) == QtGui.QColor("white")
    canvas.set_rectangle_edge_enabled(False)
    assert canvas._rectangle_edge_handles(shape) == []


def test_thin_box_centre_still_moves_the_whole_rectangle(canvas):
    shape = canvas.shapes[0]
    shape.points = [QtCore.QPointF(x, y) for x, y in
                    ((100, 100), (115, 100), (115, 200), (100, 200))]
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (107.5, 150))
    assert canvas._rectangle_edge_drag is None
    send(canvas, QtCore.QEvent.Type.MouseMove, (117.5, 155), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (117.5, 155))
    assert bounds(shape) == (110, 105, 125, 205)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ((200, 150), (310, 150), (100, 100, 300, 200)),
        ((150, 200), (150, 310), (100, 100, 200, 300)),
    ],
)
def test_edge_drag_uses_full_image_extent(canvas, start, end, expected):
    """Right and bottom edges can reach the same bounds as drawn boxes."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, start)
    send(canvas, QtCore.QEvent.Type.MouseMove, end, held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, end)
    assert bounds(canvas.shapes[0]) == expected


def test_edge_click_without_motion_keeps_selection_and_history(
    canvas: Canvas,
) -> None:
    """A stationary click neither changes geometry nor adds an undo step."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (100, 150))
    assert bounds(canvas.shapes[0]) == (100, 100, 200, 200)
    assert canvas.selected_shapes == [canvas.shapes[0]]
    assert len(canvas.shapes_backups) == 1


def test_drag_cannot_flip_rectangle(canvas: Canvas) -> None:
    """Dragging past the opposite edge preserves the minimum width."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (250, 150), held=True)
    send(canvas, QtCore.QEvent.Type.MouseButtonRelease, (250, 150))
    assert bounds(canvas.shapes[0]) == (199, 100, 200, 200)


def test_escape_cancels_live_drag(canvas: Canvas) -> None:
    """Escape restores the pre-drag rectangle and keeps undo unchanged."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (90, 150), held=True)
    event = QtGui.QKeyEvent(
        QtCore.QEvent.Type.KeyPress,
        QtCore.Qt.Key.Key_Escape,
        QtCore.Qt.KeyboardModifier.NoModifier,
    )
    canvas.keyPressEvent(event)
    assert bounds(canvas.shapes[0]) == (100, 100, 200, 200)
    assert len(canvas.shapes_backups) == 1


def test_image_switch_cancels_live_drag(canvas: Canvas) -> None:
    """Changing the pixmap restores a live drag before discarding shapes."""
    canvas.set_rectangle_edge_enabled(True)
    shape = canvas.shapes[0]
    send(canvas, QtCore.QEvent.Type.MouseButtonPress, (100, 150))
    send(canvas, QtCore.QEvent.Type.MouseMove, (90, 150), held=True)
    canvas.load_pixmap(QtGui.QPixmap(300, 300))
    assert bounds(shape) == (100, 100, 200, 200)
    assert canvas._rectangle_edge_drag is None


def test_shift_fit_replaces_edge_hover(canvas: Canvas) -> None:
    """The existing Shift fit takes priority over an edge hover."""
    canvas.set_rectangle_edge_enabled(True)
    send(canvas, QtCore.QEvent.Type.MouseMove, (100, 150))
    assert canvas._rectangle_edge_hover is not None
    pos = QtCore.QPointF(151.5, 120)
    event = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove,
        pos,
        pos,
        QtCore.Qt.MouseButton.NoButton,
        QtCore.Qt.MouseButton.NoButton,
        QtCore.Qt.KeyboardModifier.ShiftModifier,
    )
    canvas.mouseMoveEvent(event)
    assert canvas._rectangle_edge_hover is None
    assert canvas._point_fit_pending_box == (100, 120, 151.5, 200)


def test_main_window_exposes_translated_edge_toggle(
    app: QtWidgets.QApplication, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real window exposes the switch and its default shortcut."""
    from anylabeling.config import get_config
    from anylabeling.resources import resources  # noqa: F401
    from anylabeling.services.auto_labeling import model_manager
    from anylabeling.views.labeling import label_widget as module

    config = get_config(str(tmp_path / "config.yaml"))
    monkeypatch.setattr(model_manager, "get_config", lambda: config)
    translator = QtCore.QTranslator()
    assert translator.load(":/languages/translations/zh_CN.qm")
    app.installTranslator(translator)
    window = QtWidgets.QMainWindow()
    wrapper = QtWidgets.QWidget()
    wrapper.parent = window
    widget = module.LabelingWidget(parent=wrapper, config=config)
    window.setCentralWidget(widget)
    try:
        action = widget.rectangle_edge_action
        assert action.text() == "矩形框编辑"
        assert action.shortcut().toString() == "Ctrl+Shift+E"
        assert not widget.canvas._rectangle_edge_enabled
        action.trigger()
        assert widget.canvas._rectangle_edge_enabled
        action.trigger()
        assert not widget.canvas._rectangle_edge_enabled
    finally:
        widget.close()
        window.close()
        app.removeTranslator(translator)
