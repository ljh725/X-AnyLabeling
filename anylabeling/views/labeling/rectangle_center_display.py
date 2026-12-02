"""User preferences for optional rectangle center icon display on canvas."""

from dataclasses import asdict, dataclass
import re

from .keypoint_display import MAX_SIZE, MIN_SIZE, SYMBOLS

PREFERENCE = "rectangle_center_display"
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


@dataclass(frozen=True)
class RectangleCenterDefinition:
    """Display symbol and optional color override for one rectangle label."""

    label: str
    symbol: str
    color: str = ""


@dataclass(frozen=True)
class RectangleCenterPreferences:
    """Display switches, logical sizes and per-label mappings."""

    enabled: bool = False
    symbol_size: int = 11
    show_outline_on_hover_or_select: bool = True
    definitions: tuple[RectangleCenterDefinition, ...] = ()
    legend: bool = False

    def to_config(self):
        """Return plain YAML values for the user configuration transaction."""
        return {
            "enabled": self.enabled,
            "symbol_size": self.symbol_size,
            "show_outline_on_hover_or_select": (
                self.show_outline_on_hover_or_select
            ),
            "definitions": [asdict(row) for row in self.definitions],
            "legend": self.legend,
        }

    def by_label(self):
        """Index exact labels once for lookups during rendering."""
        return {row.label: row for row in self.definitions}


class RectangleCenterConfigError(ValueError):
    """Invalid persisted or edited rectangle center display fields."""

    def __init__(self, reason, *values):
        super().__init__(reason, *values)
        self.reason = reason
        self.values = values


def _read_definition(data, legacy_color_order):
    if not isinstance(data, dict):
        raise RectangleCenterConfigError("invalid")
    label = data.get("label")
    symbol = data.get("symbol")
    color = data.get("color", "")
    if not isinstance(label, str) or not label.strip():
        raise RectangleCenterConfigError("label")
    if symbol not in SYMBOLS:
        raise RectangleCenterConfigError("invalid")
    if not isinstance(color, str):
        raise RectangleCenterConfigError("invalid")
    color = color.strip()
    if color and not _HEX_COLOR_RE.fullmatch(color):
        raise RectangleCenterConfigError("color", color)
    if legacy_color_order and len(color) == 9:
        # The earlier renderer passed eight-digit colors directly to QColor.
        color = "#" + color[3:] + color[1:3]
    return RectangleCenterDefinition(label.strip(), symbol, color)


def read_rectangle_center_preferences(data):
    """Validate stored or edited settings, adding defaults for missing."""
    defaults = RectangleCenterPreferences()
    if data is None:
        return defaults
    if not isinstance(data, dict):
        raise RectangleCenterConfigError("invalid")
    enabled = data.get("enabled", defaults.enabled)
    legend = data.get("legend", defaults.legend)
    symbol_size = data.get("symbol_size", defaults.symbol_size)
    show_outline = data.get(
        "show_outline_on_hover_or_select",
        defaults.show_outline_on_hover_or_select,
    )
    if not all(
        type(value) is bool for value in (enabled, legend, show_outline)
    ):
        raise RectangleCenterConfigError("invalid")
    if type(symbol_size) is not int or not MIN_SIZE <= symbol_size <= MAX_SIZE:
        raise RectangleCenterConfigError("invalid")

    rows = data.get("definitions", ())
    if not isinstance(rows, (list, tuple)):
        raise RectangleCenterConfigError("invalid")
    # The first format to write the legend flag also stores alpha last.
    definitions = tuple(
        _read_definition(row, "legend" not in data) for row in rows
    )
    seen = set()
    for row in definitions:
        if row.label in seen:
            raise RectangleCenterConfigError("duplicate_label", row.label)
        seen.add(row.label)
    return RectangleCenterPreferences(
        enabled=enabled,
        symbol_size=symbol_size,
        show_outline_on_hover_or_select=show_outline,
        definitions=definitions,
        legend=legend,
    )
