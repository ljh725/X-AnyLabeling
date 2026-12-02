"""Exercise Alt-drag selection through canvas mouse and key events."""

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

from anylabeling.views.labeling.rectangle_center_display import (
    RectangleCenterPreferences,
)
from anylabeling.views.labeling.shape import Shape
from tests.test_canvas import test_marquee_selection
from tests.test_canvas.test_marquee_selection import (
    NONE,
    MOVE,
    PRESS,
    RELEASE,
    drag,
    mouse,
    rectangle,
)

Qt = QtCore.Qt
ALT = Qt.KeyboardModifier.AltModifier
canvas = test_marquee_selection.canvas


def freehand(canvas, *points):
    """Send an Alt stroke, with the final position delivered on release."""
    mouse(canvas, PRESS, points[0], ALT)
    for point in points[1:-1]:
        mouse(canvas, MOVE, point, ALT)
    mouse(canvas, RELEASE, points[-1], ALT)


@pytest.mark.parametrize("scale", [0.5, 1.0, 2.0])
def test_lasso_snaps_in_screen_pixels_and_selects_by_center(canvas, scale):
    canvas.scale = scale
    canvas.resize(440, 440)
    canvas.pan_offset = QtCore.QPointF(9, -6)
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(True))
    inside = rectangle(55, 55, 75, 75)
    edge_only = rectangle(5, 5, 35, 35)
    canvas.load_shapes([inside, edge_only])
    mouse(canvas, PRESS, (30, 30), ALT)
    for pos in [(120, 30), (120, 120), (30, 120)]:
        mouse(canvas, MOVE, pos, ALT)
    mouse(canvas, MOVE, (30, 30 + 15 / scale), ALT)
    assert not canvas._freehand_closed
    mouse(canvas, MOVE, (30, 30 + 13 / scale), ALT)
    assert canvas._freehand_closed
    mouse(canvas, MOVE, (30, 30 + 13 / scale), NONE, held=False)
    mouse(canvas, RELEASE, (30, 30 + 13 / scale), ALT)
    assert canvas.selected_shapes == [inside]
    assert not canvas.interaction_in_progress()


@pytest.mark.parametrize("reenter", [False, True])
def test_lasso_released_outside_start_zone_is_cancelled(canvas, reenter):
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(True))
    first = rectangle(160, 160, 180, 180)
    inside = rectangle(55, 55, 75, 75)
    canvas.load_shapes([first, inside])
    canvas.select_shapes([first])
    mouse(canvas, PRESS, (30, 30), ALT)
    for pos in [(120, 30), (120, 120), (30, 120)]:
        mouse(canvas, MOVE, pos, ALT)
    if reenter:
        mouse(canvas, MOVE, (30, 35), ALT)
        assert canvas._freehand_closed
    mouse(canvas, RELEASE, (30, 55), ALT)
    assert canvas.selected_shapes == [first]


def test_staying_in_start_zone_never_closes_lasso(canvas):
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(True))
    shape = rectangle(50, 56, 52, 58)
    canvas.load_shapes([shape])
    mouse(canvas, PRESS, (50, 50), ALT)
    for pos in [(57, 57), (50, 62), (43, 57), (50, 50)]:
        mouse(canvas, MOVE, pos, ALT)
    assert not canvas._freehand_closed
    mouse(canvas, RELEASE, (50, 50), ALT)
    assert canvas.selected_shapes == []


def test_self_intersecting_lasso_selects_region_with_two_windings(canvas):
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(True))
    twice_enclosed = rectangle(70, 70, 90, 90)
    outside = rectangle(170, 170, 185, 185)
    canvas.load_shapes([twice_enclosed, outside])
    freehand(
        canvas,
        (20, 20),
        (130, 20),
        (130, 110),
        (20, 110),
        (20, 45),
        (155, 45),
        (155, 145),
        (45, 145),
        (45, 10),
        (20, 20),
    )
    assert canvas.selected_shapes == [twice_enclosed]


def test_sweep_includes_crossings_edge_overlap_and_corner_tangency(canvas):
    crossed = rectangle(42, 60, 75, 80)
    edge = rectangle(80, 70, 115, 100)
    corner = rectangle(180, 70, 190, 80)
    missed = rectangle(120, 71, 150, 85)
    canvas.load_shapes([crossed, edge, corner, missed])
    freehand(canvas, (10, 70), (110, 70), (180, 70))
    assert canvas.selected_shapes == [crossed, edge, corner]


def test_sweep_uses_release_position_below_sample_step(canvas):
    hit = rectangle(60, 18, 64, 22)
    canvas.load_shapes([hit])
    mouse(canvas, PRESS, (20, 20), ALT)
    mouse(canvas, MOVE, (59, 20), ALT)
    mouse(canvas, MOVE, (60, 20), ALT)
    assert len(canvas._freehand_points) == 2
    mouse(canvas, RELEASE, (61, 20), ALT)
    assert canvas.selected_shapes == [hit]


def test_sweep_does_not_fill_or_close_its_polyline(canvas):
    enclosed = rectangle(60, 60, 75, 75)
    across_gap = rectangle(26, 60, 34, 75)
    canvas.load_shapes([enclosed, across_gap])
    freehand(canvas, (30, 30), (120, 30), (120, 120), (30, 120))
    assert canvas.selected_shapes == []
    freehand(canvas, (30, 30), (120, 30), (120, 120), (30, 120), (30, 30))
    assert canvas.selected_shapes == [across_gap]


def test_stroke_uses_display_mode_at_press(canvas):
    inside = rectangle(60, 60, 75, 75)
    on_path = rectangle(60, 25, 75, 29)
    canvas.load_shapes([inside, on_path])
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(True))
    mouse(canvas, PRESS, (30, 28), ALT)
    mouse(canvas, MOVE, (120, 28), ALT)
    canvas.set_rectangle_center_preferences(RectangleCenterPreferences(False))
    mouse(canvas, MOVE, (120, 120), ALT)
    mouse(canvas, MOVE, (30, 120), ALT)
    mouse(canvas, RELEASE, (30, 28), ALT)
    assert canvas.selected_shapes == [inside]


@pytest.mark.parametrize("center_mode", [False, True])
def test_selection_appends_visible_rectangles_in_canvas_order(
    canvas, center_mode
):
    canvas.set_rectangle_center_preferences(
        RectangleCenterPreferences(enabled=center_mode)
    )
    first = rectangle(170, 160, 185, 180)
    shapes = [rectangle(x, 70, x + 6, 80) for x in range(40, 160, 12)]
    (
        visible,
        locked,
        hidden,
        filtered,
        dimmed,
        polygon,
        rotation,
        point,
        invalid,
        last,
    ) = shapes
    locked.locked = True
    hidden.visible = False
    polygon.shape_type = "polygon"
    rotation.shape_type = "rotation"
    point.shape_type = "point"
    point.points = point.points[:1]
    invalid.points = []
    canvas.load_shapes([*shapes, first])
    canvas.set_shape_visible(filtered, False)
    canvas.dimmed_shapes.add(dimmed)
    canvas.select_shapes([first, visible])
    original = [shape.to_dict() for shape in canvas.shapes]
    history = len(canvas.shapes_backups)
    moved = QtTest.QSignalSpy(canvas.shape_moved)
    points = (
        [(30, 30), (170, 30), (170, 120), (30, 120), (30, 30)]
        if center_mode
        else [(30, 75), (170, 75)]
    )
    freehand(canvas, *points)
    assert canvas.selected_shapes == [first, visible, locked, last]
    assert [shape.to_dict() for shape in canvas.shapes] == original
    assert len(canvas.shapes_backups) == history
    assert len(moved) == 0


def test_sweep_skips_rectangles_dimmed_by_spotlight(canvas):
    previous = rectangle(20, 65, 30, 75)
    dimmed = rectangle(60, 65, 75, 75)
    canvas.load_shapes([previous, dimmed])
    canvas.hover_spotlight_enabled = True
    canvas.select_shapes([previous])
    freehand(canvas, (10, 70), (100, 70))
    assert canvas.selected_shapes == [previous]


@pytest.mark.parametrize(
    "kind", [PRESS, QtCore.QEvent.Type.MouseButtonDblClick]
)
def test_alt_click_does_not_select_move_or_edit(canvas, kind):
    first = rectangle(20, 20, 40, 40)
    second = rectangle(65, 65, 85, 85)
    canvas.load_shapes([first, second])
    canvas.select_shapes([first])
    canvas.double_click_edit_label = True
    edited = QtTest.QSignalSpy(canvas.edit_label_requested)
    mouse(canvas, kind, (74, 74), ALT)
    mouse(canvas, MOVE, (75, 74), ALT)
    mouse(canvas, RELEASE, (75, 74), ALT)
    assert canvas.selected_shapes == [first]
    assert len(edited) == 0


@pytest.mark.parametrize(
    "cancel",
    [
        "alt",
        "modifier_lost",
        "escape",
        "focus",
        "mode",
        "shapes",
        "pixmap",
        "reset",
        "loading",
    ],
)
def test_cancel_removes_preview_and_owns_the_rest_of_the_gesture(
    canvas, cancel
):
    first = rectangle(20, 65, 40, 85)
    swept = rectangle(55, 65, 75, 85)
    canvas.load_shapes([first, swept])
    canvas.select_shapes([first])
    mouse(canvas, PRESS, (30, 74), ALT)
    mouse(canvas, MOVE, (80, 74), ALT)
    assert canvas.interaction_in_progress()
    if cancel == "alt":
        key = QtGui.QKeyEvent(
            QtCore.QEvent.Type.KeyRelease, Qt.Key.Key_Alt, NONE
        )
        key.setAccepted(False)
        QtWidgets.QApplication.sendEvent(canvas, key)
        assert key.isAccepted()
    elif cancel == "modifier_lost":
        mouse(canvas, MOVE, (80, 74), NONE)
    elif cancel == "escape":
        QtTest.QTest.keyClick(canvas, Qt.Key.Key_Escape)
    elif cancel == "focus":
        QtWidgets.QApplication.sendEvent(
            canvas, QtGui.QFocusEvent(QtCore.QEvent.Type.FocusOut)
        )
    elif cancel == "mode":
        canvas.set_editing(False)
    elif cancel == "shapes":
        canvas.load_shapes([first, swept], record_history=False)
    elif cancel == "pixmap":
        canvas.load_pixmap(QtGui.QPixmap(200, 200), clear_shapes=False)
    elif cancel == "reset":
        canvas.reset_state()
    else:
        canvas.set_loading(True)
    assert not canvas._freehand_points
    assert not canvas._freehand_dragging
    assert not canvas.interaction_in_progress()
    history = len(canvas.shapes_backups)
    moved = QtTest.QSignalSpy(canvas.shape_moved)
    pan = QtTest.QSignalSpy(canvas.pan_request)
    mouse(canvas, MOVE, (110, 74), ALT)
    mouse(canvas, MOVE, (110, 74), NONE, held=False)
    mouse(canvas, RELEASE, (110, 74), ALT)
    assert canvas.selected_shapes == [first]
    assert len(canvas.shapes_backups) == history
    assert not canvas._freehand_cancelled
    assert not canvas.is_pointer_down
    assert len(moved) == len(pan) == 0


def test_alt_missing_on_mouse_release_prevents_selection(canvas):
    shape = rectangle(55, 65, 75, 85)
    canvas.load_shapes([shape])
    mouse(canvas, PRESS, (10, 74), ALT)
    mouse(canvas, MOVE, (80, 74), ALT)
    mouse(canvas, RELEASE, (80, 74), NONE)
    assert canvas.selected_shapes == []


def test_alt_vertex_eraser_and_ctrl_marquee_keep_priority(canvas):
    box = rectangle(70, 70, 95, 95)
    polygon = Shape(label="polygon", shape_type="polygon")
    polygon.points = rectangle(20, 20, 50, 50).points
    polygon.close()
    canvas.load_shapes([box, polygon])
    canvas.select_shapes([polygon])
    freehand(canvas, (20, 20), (80, 80), (100, 100))
    assert len(polygon.points) == 3
    assert canvas.selected_shapes == [polygon]
    assert not canvas._freehand_points

    drag(canvas, (60, 60), (105, 105))
    assert canvas.selected_shapes == [polygon, box]


def test_drawing_mode_alt_drag_still_pans(canvas):
    canvas.set_editing(False)
    pan = QtTest.QSignalSpy(canvas.pan_request)
    freehand(canvas, (20, 20), (60, 60), (80, 80))
    assert len(pan) == 1
    assert canvas.current is None
    assert not canvas._freehand_points


@pytest.mark.parametrize("center_mode", [False, True])
def test_preview_fills_only_a_snapped_lasso(canvas, center_mode):
    canvas.set_rectangle_center_preferences(
        RectangleCenterPreferences(enabled=center_mode)
    )
    before = canvas.grab().toImage()
    mouse(canvas, PRESS, (30, 30), ALT)
    for point in [(110, 30), (110, 110), (30, 110)]:
        mouse(canvas, MOVE, point, ALT)
    preview = canvas.grab().toImage()
    assert preview.pixelColor(70, 30) != before.pixelColor(70, 30)
    assert preview.pixelColor(70, 70) == before.pixelColor(70, 70)
    mouse(canvas, MOVE, (30, 35), ALT)
    returned = canvas.grab().toImage()
    assert (
        returned.pixelColor(70, 70) != before.pixelColor(70, 70)
    ) == center_mode
    mouse(canvas, RELEASE, (30, 35), ALT)
    assert canvas.grab().toImage().pixelColor(70, 30) == before.pixelColor(
        70, 30
    )
