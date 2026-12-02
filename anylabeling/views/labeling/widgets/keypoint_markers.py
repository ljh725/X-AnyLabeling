"""Draw and hit-test keypoint markers in canvas logical pixels."""

from collections import Counter
from functools import lru_cache
from math import cos, pi, sin

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import Qt

from ..keypoint_display import KeypointPreferences

POINT_COLORS = {"left": "#f79038", "right": "#53a6ff", "": "#d2d7dd"}
HIT_MARGIN = 2.0


def translate(text):
    """Look up built-in labels shared by the manager and the canvas."""
    return QtCore.QCoreApplication.translate("KeypointDisplay", text)


def marker_color(side):
    """Return a marker's fill color for the person's own side."""
    return QtGui.QColor(POINT_COLORS[side])


def display_name(definition, fallback):
    """Translate built-in names and display user-provided names verbatim."""
    if definition is None:
        return fallback
    if definition.name in _BUILTIN_NAMES:
        return translate(definition.name)
    return definition.name


_BUILTIN_NAMES = {row.name for row in KeypointPreferences().definitions}
_BUILTIN_PARTS = {row.part for row in KeypointPreferences().definitions}
_TEMPORARY_LABELS = {"AUTOLABEL_ADD", "AUTOLABEL_REMOVE", "AUTOLABEL_OBJECT"}


def _annotation_point(shape):
    return (
        shape.shape_type == "point"
        and shape.points
        and shape.label not in _TEMPORARY_LABELS
    )


def _polygon(path, coords, radius):
    points = [QtCore.QPointF(x * radius, y * radius) for x, y in coords]
    path.addPolygon(QtGui.QPolygonF(points))
    path.closeSubpath()


@lru_cache(maxsize=160)
def _marker_geometry(symbol, size):
    radius = size / 2
    pen_width = max(1.0, size / 10)
    body = QtGui.QPainterPath()
    rect = QtCore.QRectF(-radius, -radius, size, size)
    if symbol == "diamond":
        _polygon(body, ((0, -1), (1, 0), (0, 1), (-1, 0)), radius)
    elif symbol == "semicircle":
        body.arcMoveTo(rect, 0)
        body.arcTo(rect, 0, 180)
        body.closeSubpath()
        body.translate(0, radius / 2)
    elif symbol == "square":
        body.addRect(rect)
    elif symbol in ("triangle_up", "triangle_down"):
        y = 1 if symbol == "triangle_up" else -1
        _polygon(body, ((0, -y), (1, y), (-1, y)), radius)
    elif symbol in ("hexagon", "pentagon"):
        count = 6 if symbol == "hexagon" else 5
        angles = (2 * pi * index / count - pi / 2 for index in range(count))
        _polygon(body, ((cos(angle), sin(angle)) for angle in angles), radius)
    elif symbol == "rounded_bar":
        rect.setTop(-radius / 2)
        rect.setBottom(radius / 2)
        body.addRoundedRect(rect, radius / 2, radius / 2)
    else:
        body.addEllipse(rect)
    stroker = QtGui.QPainterPathStroker()
    stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    stroker.setWidth(pen_width + 2 * HIT_MARGIN)
    return body, stroker.createStroke(body).united(body), pen_width


def marker_icon(symbol, size, color):
    """Render a marker preview on a transparent background."""
    extent = max(16, size + 4)
    pixmap = QtGui.QPixmap(extent, extent)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    draw_marker(
        painter,
        QtCore.QPointF(extent / 2, extent / 2),
        symbol,
        size,
        color,
        QtGui.QColor("#30343a"),
    )
    painter.end()
    return QtGui.QIcon(pixmap)


def draw_marker(painter, center, symbol, size, color, outline, selected=False):
    """Paint a marker and its optional selection ring at a logical position."""
    body, _, pen_width = _marker_geometry(symbol, size)
    painter.save()
    painter.translate(center)
    pen = QtGui.QPen(outline, pen_width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(color)
    painter.drawPath(body)
    if selected:
        bounds = body.boundingRect()
        radius = (bounds.width() ** 2 + bounds.height() ** 2) ** 0.5 / 2
        radius += pen_width + 1.5
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QtGui.QPen(outline, pen_width + 1.5))
        painter.drawEllipse(QtCore.QPointF(), radius, radius)
        painter.setPen(QtGui.QPen(QtGui.QColor("#ffe16a"), pen_width))
        painter.drawEllipse(QtCore.QPointF(), radius, radius)
    painter.restore()


class BackdropSampler:
    """Cached background luminance sampler for marker outline contrast."""

    def __init__(self):
        self._backdrop_key = None
        self._backdrop = None
        self._samples = {}

    def outline(self, pixmap, compare, split, point, radius):
        """Return a high-contrast outline color around ``point``."""
        other_key = compare.cacheKey() if compare is not None else None
        backdrop_key = (pixmap.cacheKey(), other_key)
        if backdrop_key != self._backdrop_key:
            self._backdrop_key = backdrop_key
            self._backdrop = (
                pixmap.toImage(),
                compare.toImage() if compare is not None else None,
            )
            self._samples.clear()
        x, y = round(point.x()), round(point.y())
        key = (x, y, radius, split)
        if key not in self._samples:
            if len(self._samples) >= 8192:
                self._samples.clear()
            colors = []
            main, other = self._backdrop
            for dy in (-radius, 0, radius):
                for dx in (-radius, 0, radius):
                    sx = min(max(x + dx, 0), main.width() - 1)
                    sy = min(max(y + dy, 0), main.height() - 1)
                    image = (
                        other
                        if other is not None
                        and sx < split
                        and other.valid(sx, sy)
                        else main
                    )
                    colors.append(QtGui.qGray(image.pixel(sx, sy)))
            self._samples[key] = QtGui.QColor(
                "#161a20" if sum(colors) >= 9 * 132 else "#f5f8fc"
            )
        return self._samples[key]


class KeypointMarkers:
    """Canvas-local style, position tests and cached backdrop sampling."""

    def __init__(self):
        self.preferences = KeypointPreferences()
        self._definitions = self.preferences.by_label()
        self._sampler = BackdropSampler()

    def configure(self, preferences):
        """Apply one set of validated user preferences to all marker paths."""
        self.preferences = preferences
        self._definitions = preferences.by_label()

    def applies(self, shape):
        """Return whether a committed annotation is drawn as a marker."""
        return self.preferences.enabled and bool(_annotation_point(shape))

    def definition(self, shape):
        """Resolve the shape's exact label without changing the label."""
        return self._definitions.get(shape.label)

    def focus_context(self, shapes, selection, visible):
        """Resolve the selected subject and any ambiguous group IDs."""
        if not selection:
            return None, frozenset()
        groups = {shape.group_id for shape in selection}
        if len(groups) != 1 or None in groups:
            return None, frozenset()
        focus = next(iter(groups))
        if any(
            shape not in shapes or not visible(shape) for shape in selection
        ):
            return None, frozenset()
        rectangles = Counter(
            shape.group_id
            for shape in shapes
            if shape.shape_type == "rectangle"
        )
        ambiguous = frozenset(
            group for group, count in rectangles.items() if count > 1
        )
        return (None if focus in ambiguous else focus), ambiguous

    def style(self, shape, context):
        """Return the body, size and fill for a point in the current selection."""
        definition = self.definition(shape)
        focus, ambiguous = context
        if (
            focus is not None
            and shape.group_id not in (None, focus)
            and shape.group_id not in ambiguous
        ):
            return "circle", self.preferences.dim_size, QtGui.QColor("#929ca8")
        if definition is not None:
            return (
                definition.symbol,
                self.preferences.symbol_size,
                marker_color(definition.side),
            )
        return "circle", self.preferences.symbol_size, marker_color("")

    def hit_distance(self, shape, point, scale, context):
        """Return the logical center distance when the marker can be hit."""
        symbol, size, _ = self.style(shape, context)
        _, hit, _ = _marker_geometry(symbol, size)
        delta = (point - shape.points[0]) * scale
        if hit.contains(delta):
            return delta.x() ** 2 + delta.y() ** 2
        return None

    def legend_entries(self, shapes):
        """Yield one entry per current part, keeping distinct custom parts."""
        entries = {}
        for shape in shapes:
            if not _annotation_point(shape):
                continue
            row = self.definition(shape)
            if row is None:
                entries.setdefault(
                    (False, shape.label), (shape.label, "circle")
                )
                continue
            part = row.part or row.name
            name = translate(part) if part in _BUILTIN_PARTS else part
            entries.setdefault((True, part), (name, row.symbol))
        return tuple(entries.values())

    def _outline(self, pixmap, compare, split, point, radius):
        return self._sampler.outline(pixmap, compare, split, point, radius)

    def paint(self, painter, shapes, context, pixmap, compare, split, scale):
        """Paint visible committed markers over the base image and shapes."""
        if not shapes:
            return
        transform = painter.worldTransform()
        painter.save()
        painter.resetTransform()
        for shape in shapes:
            point = shape.points[0]
            symbol, size, color = self.style(shape, context)
            outline = self._outline(
                pixmap,
                compare,
                split,
                point,
                max(1, round(size / (2 * scale))),
            )
            draw_marker(
                painter,
                transform.map(point),
                symbol,
                size,
                color,
                outline,
                shape.selected,
            )
        painter.restore()
