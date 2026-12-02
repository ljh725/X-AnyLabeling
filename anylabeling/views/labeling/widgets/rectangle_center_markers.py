"""Draw and hit-test rectangle center icons in canvas logical pixels."""

import zlib

from PyQt6 import QtGui

from ..keypoint_display import SYMBOLS
from ..rectangle_center_display import RectangleCenterPreferences
from .keypoint_markers import (
    _TEMPORARY_LABELS,
    BackdropSampler,
    _marker_geometry,
    draw_marker,
)

_FALLBACK_COLOR = "#53a6ff"


def is_center_rectangle(shape):
    """Return whether ``shape`` is a committed rectangle annotation."""
    return (
        shape.shape_type == "rectangle"
        and len(shape.points) >= 2
        and shape.label not in _TEMPORARY_LABELS
    )


def rectangle_center(shape):
    """Return the logical center point of a rectangle shape."""
    return shape.bounding_rect().center()


def default_symbol_for_label(label):
    """Deterministically map a category label to a built-in symbol."""
    if not label:
        return SYMBOLS[0]
    index = zlib.crc32(label.encode("utf-8")) % len(SYMBOLS)
    return SYMBOLS[index]


def _shape_label_color(shape):
    color = getattr(shape, "line_color", None)
    if isinstance(color, QtGui.QColor) and color.isValid():
        resolved = QtGui.QColor(color)
        resolved.setAlpha(255)
        return resolved
    return QtGui.QColor(_FALLBACK_COLOR)


def rectangle_center_color(value):
    """Convert a configured RGB or RGBA hex value to a Qt color."""
    if not value.startswith("#") or len(value) not in (7, 9):
        return QtGui.QColor()
    if len(value) == 9:
        value = "#" + value[-2:] + value[1:-2]
    return QtGui.QColor(value)


class RectangleCenterMarkers:
    """Canvas-local style, hit testing and painting for rectangle centers."""

    def __init__(self):
        self.preferences = RectangleCenterPreferences()
        self._definitions = self.preferences.by_label()
        self._sampler = BackdropSampler()

    def configure(self, preferences):
        """Apply validated preferences to all rectangle center markers."""
        self.preferences = preferences
        self._definitions = preferences.by_label()

    def applies(self, shape):
        """Return whether a rectangle should render as a center icon."""
        return self.preferences.enabled and is_center_rectangle(shape)

    def should_hide_box(self, shape, hovered_shape=None):
        """Return whether the original rectangle box should be hidden."""
        if not self.applies(shape):
            return False
        if not self.preferences.show_outline_on_hover_or_select:
            return True
        return not (shape.selected or shape == hovered_shape)

    def definition(self, shape):
        """Look up an explicit preset definition for ``shape.label``."""
        return self._definitions.get(shape.label)

    def style(self, shape):
        """Return ``(symbol, size, color)`` for a rectangle center icon."""
        definition = self.definition(shape)
        if definition is not None:
            color = (
                rectangle_center_color(definition.color)
                if definition.color
                else _shape_label_color(shape)
            )
            return definition.symbol, self.preferences.symbol_size, color
        return (
            default_symbol_for_label(shape.label),
            self.preferences.symbol_size,
            _shape_label_color(shape),
        )

    def legend_entries(self, shapes):
        """Return each rectangle label's first symbol and color in image order."""
        entries = {}
        for shape in shapes:
            if is_center_rectangle(shape) and shape.label not in entries:
                symbol, _, color = self.style(shape)
                entries[shape.label] = (shape.label, symbol, color)
        return tuple(entries.values())

    def hit_distance(self, shape, point, scale):
        """Return squared logical distance if ``point`` hits the icon."""
        center = rectangle_center(shape)
        symbol, size, _ = self.style(shape)
        _, hit, _ = _marker_geometry(symbol, size)
        delta = (point - center) * scale
        if hit.contains(delta):
            return delta.x() ** 2 + delta.y() ** 2
        return None

    def paint(self, painter, shapes, pixmap, compare, split, scale):
        """Paint visible rectangle center icons over the canvas."""
        if not shapes:
            return
        transform = painter.worldTransform()
        painter.save()
        painter.resetTransform()
        for shape in shapes:
            center = rectangle_center(shape)
            symbol, size, color = self.style(shape)
            outline = self._sampler.outline(
                pixmap,
                compare,
                split,
                center,
                max(1, round(size / (2 * scale))),
            )
            draw_marker(
                painter,
                transform.map(center),
                symbol,
                size,
                color,
                outline,
                shape.selected,
            )
        painter.restore()
