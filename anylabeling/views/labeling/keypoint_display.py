"""User preferences for optional keypoint display on the image canvas."""

from dataclasses import asdict, dataclass

SYMBOLS = (
    "diamond",
    "circle",
    "semicircle",
    "square",
    "triangle_up",
    "triangle_down",
    "hexagon",
    "pentagon",
    "rounded_bar",
)
MIN_SIZE = 3
MAX_SIZE = 40
PREFERENCE = "keypoint_display_presets"


@dataclass(frozen=True)
class KeypointDefinition:
    """Display fields for one or more exact annotation labels."""

    name: str
    symbol: str
    part: str
    side: str
    aliases: tuple[str, ...]


def _default_definitions():
    parts = (
        ("Eye", "eye", "circle"),
        ("Ear", "ear", "semicircle"),
        ("Shoulder", "sho", "square"),
        ("Elbow", "elb", "triangle_up"),
        ("Wrist", "wri", "triangle_down"),
        ("Hip", "hip", "hexagon"),
        ("Knee", "knee", "pentagon"),
        ("Ankle", "ank", "rounded_bar"),
    )
    definitions = [
        KeypointDefinition("Nose", "diamond", "Nose", "", ("nose",))
    ]
    for part, short, symbol in parts:
        for side in ("left", "right"):
            definitions.append(
                KeypointDefinition(
                    f"{side.title()} {part.lower()}",
                    symbol,
                    part,
                    side,
                    (f"{side}_{part.lower()}", f"{side[0]}_{short}"),
                )
            )
    return tuple(definitions)


@dataclass(frozen=True)
class KeypointPreferences:
    """Display switches, logical sizes and mappings shared across images."""

    enabled: bool = False
    legend: bool = False
    symbol_size: int = 11
    dim_size: int = 5
    definitions: tuple[KeypointDefinition, ...] = _default_definitions()

    def to_config(self):
        """Return plain YAML values for the user configuration transaction."""
        return {
            "enabled": self.enabled,
            "legend": self.legend,
            "symbol_size": self.symbol_size,
            "dim_size": self.dim_size,
            "definitions": [
                {**asdict(row), "aliases": list(row.aliases)}
                for row in self.definitions
            ],
        }

    def by_label(self):
        """Index exact labels once for lookups during interaction."""
        return {
            alias: row for row in self.definitions for alias in row.aliases
        }


class KeypointConfigError(ValueError):
    """Invalid persisted or edited keypoint display fields."""

    def __init__(self, reason, *values):
        super().__init__(reason, *values)
        self.reason = reason
        self.values = values


def _read_definition(data):
    if not isinstance(data, dict):
        raise KeypointConfigError("invalid")
    name = data.get("name")
    part = data.get("part", "")
    side = data.get("side", "")
    symbol = data.get("symbol")
    aliases = data.get("aliases", [])
    if not isinstance(name, str) or not name.strip():
        raise KeypointConfigError("name")
    if not isinstance(part, str) or side not in ("", "left", "right"):
        raise KeypointConfigError("invalid")
    if symbol not in SYMBOLS:
        raise KeypointConfigError("invalid")
    if not isinstance(aliases, (list, tuple)) or any(
        not isinstance(alias, str) or not alias.strip() for alias in aliases
    ):
        raise KeypointConfigError("invalid")
    return KeypointDefinition(
        name.strip(), symbol, part.strip(), side, tuple(aliases)
    )


def read_keypoint_preferences(data):
    """Validate stored or edited settings, adding defaults for missing fields."""
    defaults = KeypointPreferences()
    if data is None:
        return defaults
    if not isinstance(data, dict):
        raise KeypointConfigError("invalid")
    enabled = data.get("enabled", defaults.enabled)
    legend = data.get("legend", defaults.legend)
    symbol_size = data.get("symbol_size", defaults.symbol_size)
    dim_size = data.get("dim_size", defaults.dim_size)
    if type(enabled) is not bool or type(legend) is not bool:
        raise KeypointConfigError("invalid")
    for size in (symbol_size, dim_size):
        if type(size) is not int or not MIN_SIZE <= size <= MAX_SIZE:
            raise KeypointConfigError("invalid")

    if "definitions" not in data:
        return KeypointPreferences(enabled, legend, symbol_size, dim_size)
    rows = data["definitions"]
    if not isinstance(rows, (list, tuple)):
        raise KeypointConfigError("invalid")
    definitions = tuple(_read_definition(row) for row in rows)
    names = set()
    bindings = {}
    for row in definitions:
        if row.name in names:
            raise KeypointConfigError("duplicate_name", row.name)
        names.add(row.name)
        for alias in row.aliases:
            if alias in bindings:
                raise KeypointConfigError(
                    "duplicate_alias", alias, bindings[alias]
                )
            bindings[alias] = row.name
    return KeypointPreferences(
        enabled, legend, symbol_size, dim_size, definitions
    )
