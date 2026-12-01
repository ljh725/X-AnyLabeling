"""Hit testing and direct dragging for rectangle edges."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import Qt

from ..shape import Shape

HOVER_EDGE_DRAG_THRESHOLD = 3.5


@dataclass
class EdgeDrag:
    """Keep the selected edge and its pre-drag geometry together."""

    shape: Shape
    edge: str
    press: QtCore.QPointF
    points: list[QtCore.QPointF]
    changed: bool = False


class RectangleEdgeMixin:
    """Provide transient rectangle edge editing."""

    def set_rectangle_edge_enabled(self, enabled: bool) -> None:
        """Enable edge editing or cancel an in-progress drag on disable."""
        if not enabled:
            self._rectangle_edge_cancel()
        self._rectangle_edge_enabled = bool(enabled)
        self.update()

    def _rectangle_edge_hit(
        self, pos: QtCore.QPointF
    ) -> tuple[Shape, str] | None:
        """Find an eligible edge, with vertex and small-box priority."""
        if not self._rectangle_edge_enabled:
            return None
        shape = self._point_fit_selected_rectangle()
        if shape is None:
            return None
        hit = self._rectangle_edge_hit_for_shape(
            shape, pos, include_handles=True
        )
        return (shape, hit[1]) if hit is not None else None

    def _rectangle_edge_hit_for_shape(
        self, shape: Shape, pos: QtCore.QPointF, *, include_handles=False
    ) -> tuple[float, str] | None:
        """Return the edge distance and name without changing canvas state."""
        if (
            shape.shape_type != "rectangle"
            or len(shape.points) != 4
            or self.scale <= 0
            or not self._has_valid_pixmap()
        ):
            return None
        epsilon = self.epsilon / self.scale
        left, top, right, bottom = self._point_fit_shape_box(shape)
        if (
            not all(
                math.isfinite(value) for value in (left, top, right, bottom)
            )
            or right - left < 1
            or bottom - top < 1
        ):
            return None
        if include_handles:
            for center, radius, edge in self._rectangle_edge_handles(shape):
                distance = math.hypot(
                    pos.x() - center.x(), pos.y() - center.y()
                )
                if distance <= radius:
                    return (distance, edge)
            if shape.nearest_vertex(pos, epsilon) is not None:
                return None
        small = min(right - left, bottom - top) * self.scale < 3 * self.epsilon
        x, y = pos.x(), pos.y()
        candidates = []
        if top <= y <= bottom:
            candidates.append(
                (abs(x - left), "left", x > left, left, right - left)
            )
            candidates.append(
                (
                    abs(x - right),
                    "right",
                    x < right,
                    self.pixmap.width() - right,
                    right - left,
                )
            )
        if left <= x <= right:
            candidates.append(
                (abs(y - top), "top", y > top, top, bottom - top)
            )
            candidates.append(
                (
                    abs(y - bottom),
                    "bottom",
                    y < bottom,
                    self.pixmap.height() - bottom,
                    bottom - top,
                )
            )
        if not candidates:
            return None
        candidates.sort(key=lambda candidate: candidate[0])
        distance, edge, inward, outside_space, span = candidates[0]
        if len(candidates) > 1 and math.isclose(
            distance, candidates[1][0], rel_tol=1e-12, abs_tol=1e-12
        ):
            return None
        tolerance = epsilon
        if inward:
            available = (
                max(0.0, epsilon - max(0.0, outside_space))
                if small
                else epsilon
            )
            tolerance = min(available, span / 4)
        if distance > tolerance and not math.isclose(
            distance, tolerance, rel_tol=1e-12, abs_tol=1e-12
        ):
            return None
        return (distance, edge)

    def _rectangle_edge_handles(self, shape: Shape) -> list:
        """Expose small-box edge midpoints without covering its centre."""
        if not self._rectangle_edge_enabled or self.scale <= 0:
            return []
        left, top, right, bottom = self._point_fit_shape_box(shape)
        width, height = right - left, bottom - top
        if (
            not all(math.isfinite(v) for v in (left, top, right, bottom))
            or min(width, height) < 1
            or min(width, height) * self.scale >= 3 * self.epsilon
        ):
            return []
        radius = min(3 / self.scale, width / 4, height / 4)
        cx, cy = (left + right) / 2, (top + bottom) / 2
        return [
            (QtCore.QPointF(left, cy), radius, "left"),
            (QtCore.QPointF(right, cy), radius, "right"),
            (QtCore.QPointF(cx, top), radius, "top"),
            (QtCore.QPointF(cx, bottom), radius, "bottom"),
        ]

    def _rectangle_edge_cancel(self) -> None:
        """Restore live geometry and clear the current edge interaction."""
        drag = self._rectangle_edge_drag
        captured = drag is not None or self._pending_hover_edge is not None
        had_hover = (
            self._rectangle_edge_hover is not None
            or self._hover_rect_edge is not None
        )
        if drag is not None and drag.changed and drag.shape in self.shapes:
            drag.shape.points = [QtCore.QPointF(p) for p in drag.points]
        if captured:
            self._rectangle_edge_release_pending = True
        self._pending_hover_edge = None
        self._hover_rect_edge = None
        self._rectangle_edge_drag = None
        self._rectangle_edge_hover = None
        if captured or had_hover:
            self.restore_cursor()
            self.update()

    @staticmethod
    def _rectangle_edge_cursor(edge: str) -> Qt.CursorShape:
        return (
            Qt.CursorShape.SizeHorCursor
            if edge in ("left", "right")
            else Qt.CursorShape.SizeVerCursor
        )

    def _rectangle_edge_hover_move(self, pos: QtCore.QPointF) -> bool:
        """Update edge highlight when no button gesture is active."""
        hit = self._rectangle_edge_hit(pos)
        old = self._rectangle_edge_hover
        self._rectangle_edge_hover = hit
        if hit is None:
            if old is not None:
                self.restore_cursor()
                self.update()
            return False
        if self._hover_rect_edge is not None:
            self.un_highlight()
            self.shape_hover_changed.emit()
        self.override_cursor(self._rectangle_edge_cursor(hit[1]))
        if hit != old or not self.hover_spotlight_enabled:
            self.update()
        return True

    def _can_preselect_rectangle_edge(self, shape: Shape) -> bool:
        return (
            self._rectangle_edge_enabled
            and self.editing()
            and not self.is_auto_labeling
            and not self.is_brush_mode
            and not self.is_magic_wand_mode
            and not shape.selected
            and not shape.locked
            and shape.shape_type == "rectangle"
            and len(shape.points) == 4
            and self._shape_display_visible(shape)
            and not self._hide_backround
        )

    def _preselected_rectangle_edge(
        self, shape: Shape, pos: QtCore.QPointF
    ) -> tuple[Shape, str] | None:
        if not self._can_preselect_rectangle_edge(shape):
            return None
        hit = self._rectangle_edge_hit_for_shape(shape, pos)
        return (shape, hit[1]) if hit is not None else None

    def _rectangle_edge_press(
        self, pos: QtCore.QPointF, event: QtGui.QMouseEvent
    ) -> bool:
        """Capture a selected edge or defer selection on a preselected edge."""
        if event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return False
        hit = self._rectangle_edge_hit(pos)
        if hit is not None:
            self._start_rectangle_edge_drag(*hit, pos)
            return True
        if (
            not self._rectangle_edge_enabled
            or not self.editing()
            or self.is_move_editing
            or self._rotation_handle_shape_at(pos) is not None
        ):
            return False
        candidates = self._shape_hit_candidates(pos)
        if not candidates:
            return False
        hit = self._preselected_rectangle_edge(candidates[0], pos)
        if hit is None:
            return False
        self._pending_hover_edge = (*hit, QtCore.QPointF(pos))
        if self._hover_rect_edge != hit:
            self._hover_rect_edge = hit
            self.update()
        return True

    def _start_rectangle_edge_drag(
        self, shape: Shape, edge: str, pos: QtCore.QPointF
    ) -> None:
        self._rectangle_edge_drag = EdgeDrag(
            shape,
            edge,
            QtCore.QPointF(pos),
            [QtCore.QPointF(p) for p in shape.points],
        )
        self._hover_rect_edge = None
        self._rectangle_edge_hover = (shape, edge)
        self.update()

    def _resolve_pending_hover_edge(
        self, pos: QtCore.QPointF, *, released: bool = False
    ) -> None:
        shape, edge, press = self._pending_hover_edge
        if (
            not self._can_preselect_rectangle_edge(shape)
            or shape not in self.shapes
        ):
            self._rectangle_edge_cancel()
            return
        delta = pos - press
        distance = math.hypot(delta.x(), delta.y()) * self.scale
        start_drag = distance >= HOVER_EDGE_DRAG_THRESHOLD or math.isclose(
            distance, HOVER_EDGE_DRAG_THRESHOLD, rel_tol=1e-12
        )
        if not start_drag and not released:
            return
        self._pending_hover_edge = None
        self._hover_rect_edge = None
        self.h_shape_is_selected = False
        self.select_shapes([shape])
        if start_drag and shape is self._point_fit_selected_rectangle():
            self._start_rectangle_edge_drag(shape, edge, press)
            self.override_cursor(self._rectangle_edge_cursor(edge))
            self._move_rectangle_edge(pos)

    def _rectangle_edge_drag_move(
        self, pos: QtCore.QPointF, event: QtGui.QMouseEvent
    ) -> bool:
        """Move the captured edge after the first actual pointer movement."""
        held = bool(event.buttons() & Qt.MouseButton.LeftButton)
        if self._rectangle_edge_release_pending and held:
            return True
        if self._pending_hover_edge is not None:
            if held:
                self._resolve_pending_hover_edge(pos)
            return True
        drag = self._rectangle_edge_drag
        if drag is None:
            return False
        if not held or drag.shape is not self._point_fit_selected_rectangle():
            self._rectangle_edge_cancel()
            return True
        self._move_rectangle_edge(pos)
        return True

    def _move_rectangle_edge(self, pos: QtCore.QPointF) -> None:
        drag = self._rectangle_edge_drag
        if pos == drag.press and not drag.changed:
            return
        original = self._point_fit_shape_box(drag.shape)
        xs, ys = [p.x() for p in drag.points], [p.y() for p in drag.points]
        left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
        delta = pos - drag.press
        max_x, max_y = self.pixmap.width(), self.pixmap.height()
        if drag.edge == "left":
            left = max(0.0, min(left + delta.x(), right - 1))
        elif drag.edge == "right":
            right = min(float(max_x), max(right + delta.x(), left + 1))
        elif drag.edge == "top":
            top = max(0.0, min(top + delta.y(), bottom - 1))
        else:
            bottom = min(float(max_y), max(bottom + delta.y(), top + 1))
        updated = (left, top, right, bottom)
        if updated == original:
            return
        if not drag.changed:
            current = [shape.to_dict() for shape in self.shapes]
            if (
                not self.shapes_backups
                or [shape.to_dict() for shape in self.shapes_backups[-1]]
                != current
            ):
                self.store_shapes()
        drag.shape.points = [
            QtCore.QPointF(left, top),
            QtCore.QPointF(right, top),
            QtCore.QPointF(right, bottom),
            QtCore.QPointF(left, bottom),
        ]
        drag.changed = True
        self.repaint()

    def _rectangle_edge_release_event(self, event: QtGui.QMouseEvent) -> bool:
        """Commit a captured drag as one undo entry on mouse release."""
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        pending = self._pending_hover_edge is not None
        if pending:
            self._resolve_pending_hover_edge(
                self.transform_pos(event.position()), released=True
            )
        consumed = pending or self._rectangle_edge_release_pending
        self._rectangle_edge_release_pending = False
        drag = self._rectangle_edge_drag
        if drag is None:
            if consumed:
                event.accept()
            return consumed
        original = [(p.x(), p.y()) for p in drag.points]
        changed = (
            drag.changed
            and [(p.x(), p.y()) for p in drag.shape.points] != original
        )
        if changed:
            self.store_shapes()
            self.shape_moved.emit()
        self._rectangle_edge_drag = None
        self._rectangle_edge_hover = None
        self.restore_cursor()
        self.update()
        event.accept()
        return True

    def _paint_rectangle_edge(self, painter: QtGui.QPainter) -> None:
        """Highlight the hovered or actively dragged edge."""
        if not self._rectangle_edge_enabled:
            return
        selected = self._point_fit_selected_rectangle()
        if selected is not None:
            handles = self._rectangle_edge_handles(selected)
            if handles:
                painter.save()
                pen = QtGui.QPen(QtGui.QColor("white"))
                pen.setCosmetic(True)
                painter.setPen(pen)
                painter.setBrush(QtGui.QColor("white"))
                for center, radius, _ in handles:
                    painter.drawEllipse(center, radius, radius)
                painter.restore()
        hit = self._rectangle_edge_hover
        if hit is None and self._hover_rect_edge is not None:
            if self._can_preselect_rectangle_edge(self._hover_rect_edge[0]):
                hit = self._hover_rect_edge
        if hit is None:
            return
        shape, edge = hit
        if shape not in self.shapes or not self.keypoint_visible(shape):
            return
        left, top, right, bottom = self._point_fit_shape_box(shape)
        endpoints = {
            "left": ((left, top), (left, bottom)),
            "right": ((right, top), (right, bottom)),
            "top": ((left, top), (right, top)),
            "bottom": ((left, bottom), (right, bottom)),
        }
        start, end = endpoints[edge]
        painter.save()
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255))
        pen.setCosmetic(True)
        pen.setWidthF(2.0 if self._rectangle_edge_drag else 1.5)
        painter.setPen(pen)
        painter.drawLine(QtCore.QPointF(*start), QtCore.QPointF(*end))
        painter.restore()
