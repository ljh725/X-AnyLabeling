"""Validate and serialize project rules against the Inspector catalog."""

import math
from copy import deepcopy
from dataclasses import dataclass

import yaml

from .engine import RuleEngine
from .project_rules import constraints

_SCHEMA_VERSION = 1


def _mapping(value, field):
    if not isinstance(value, dict) or any(
        type(key) is not str for key in value
    ):
        raise ValueError(f"{field} 须为以名称为键的映射")
    return value


def _unknown(values, specs, where):
    unknown = values.keys() - specs.keys()
    if unknown:
        raise ValueError(f"{where} 有未知项目 {', '.join(sorted(unknown))}")


def _number(value, spec, field):
    kind = spec["type"]
    valid = (
        type(value) is int if kind == "int" else type(value) in (int, float)
    )
    if not valid or (type(value) is float and not math.isfinite(value)):
        raise ValueError(
            f"{field} 须为有限{'整数' if kind == 'int' else '数值'}"
        )
    if value < spec.get("min", -math.inf) or value > spec.get("max", math.inf):
        raise ValueError(f"{field} 超出声明范围")
    return value


def _scalar(value, spec, field):
    kind = spec["type"]
    if kind in ("int", "float"):
        return _number(value, spec, field)
    if kind == "bool" and type(value) is bool:
        return value
    if (
        kind == "string"
        and isinstance(value, str)
        and (not value or value.splitlines() == [value])
    ):
        return value
    if kind == "enum" and value in spec["values"]:
        return value
    raise ValueError(f"{field} 的取值与声明类型 {kind} 不匹配")


def _list(value, spec, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} 须为列表")
    item_kind = "int" if spec["type"] == "int_list" else "string"
    result = [
        _scalar(item, spec | {"type": item_kind}, field) for item in value
    ]
    if item_kind == "string" and any(not item.strip() for item in result):
        raise ValueError(f"{field} 的条目不能为空")
    return result


def _table(value, spec, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} 须为行列表")
    columns = spec["columns"]
    if spec.get("row_type") == "sequence":
        for row in value:
            if not isinstance(row, list) or len(row) != len(columns):
                raise ValueError(f"{field} 的每行须有 {len(columns)} 列")
        return [
            [_cell(item, column, field) for item, column in zip(row, columns)]
            for row in value
        ]
    column_specs = {column["id"]: column for column in columns}
    result = []
    for raw in value:
        row = _mapping(raw, field)
        _unknown(row, column_specs, field)
        checked = {}
        for name, column in column_specs.items():
            value = row.get(name)
            if value is None or (isinstance(value, str) and not value.strip()):
                if column.get("optional"):
                    continue
                raise ValueError(f"{field} 的每行须填写 {name}")
            checked[name] = _scalar(value, column, f"{field}.{name}")
        result.append(checked)
    return result


def _cell(value, spec, field):
    if isinstance(value, str) and not value.strip():
        raise ValueError(f"{field} 的条目不能为空")
    return validate_parameter(value, spec, field)


def _thresholds(value, spec, field):
    if isinstance(value, str):
        if value not in spec["presets"]:
            raise ValueError(f"{field} 使用了未知阈值预设")
        return value
    value = _mapping(value, field)
    preset = value.get("preset", spec["default"])
    if not isinstance(preset, str) or preset not in spec["presets"]:
        raise ValueError(f"{field} 使用了未知阈值预设")
    overrides = {key: limit for key, limit in value.items() if key != "preset"}
    _unknown(overrides, spec["presets"][preset], field)
    if not overrides:
        return preset
    return {"preset": preset} | {
        key: _number(
            limit, {"type": "float", "min": 0, "max": 1}, f"{field}.{key}"
        )
        for key, limit in overrides.items()
    }


def validate_parameter(value, spec, field):
    """Return a plain value satisfying its declared type and limits."""
    kind = spec["type"]
    if kind in ("string_list", "int_list"):
        return _list(value, spec, field)
    if kind in ("label_map", "shape_map"):
        mapping = _mapping(value, field)
        item_spec = spec.get("value", {"type": "string"})
        for key in mapping:
            _cell(key, {"type": "string"}, field)
        return {
            key: _cell(item, item_spec, f"{field}.{key}")
            for key, item in mapping.items()
        }
    if kind == "table":
        return _table(value, spec, field)
    if kind == "threshold_set":
        return _thresholds(value, spec, field)
    return _scalar(value, spec, field)


def _resolve_parameters(specs, overrides, where):
    overrides = _mapping(overrides, where)
    _unknown(overrides, specs, where)
    return {
        name: validate_parameter(
            overrides.get(name, spec.get("default")), spec, f"{where}.{name}"
        )
        for name, spec in specs.items()
    }


@dataclass(frozen=True)
class RuleConfiguration:
    """A portable project configuration with explicit rule enablement."""

    rules: dict
    shared_settings: dict

    @classmethod
    def defaults(cls, catalog):
        """Build the starting configuration from the declaration defaults."""
        return cls.from_settings(catalog, {}, {})

    @classmethod
    def from_settings(cls, catalog, rules, shared_settings):
        """Validate edited values and fill unset parameters from declarations."""
        configuration, _ = cls.compile(catalog, rules, shared_settings)
        return configuration

    @classmethod
    def compile(cls, catalog, rules, shared_settings):
        """Return normalized project settings and the engine that validates them."""
        rules = _mapping(rules, "rules")
        declarations = {rule.id: rule for rule in catalog.rules}
        _unknown(rules, declarations, "rules")
        configured = {}
        for name, rule in declarations.items():
            specs = {
                key: spec
                for key, spec in rule.params.items()
                if not spec.get("shared")
            }
            specs["enabled"] = {
                "type": "bool",
                "default": rule.default_enabled,
            }
            configured[name] = _resolve_parameters(
                specs, rules.get(name, {}), name
            )
        settings = cls(
            configured,
            _resolve_parameters(
                catalog.shared_parameters, shared_settings, "shared_settings"
            ),
        )
        if "count_constraint" in configured:
            tuple(constraints(configured["count_constraint"]["counts"]))
        return settings, settings.engine(catalog)

    @classmethod
    def from_yaml(cls, catalog, content):
        """Read a portable YAML document without changing current settings."""
        if not isinstance(content, (str, bytes)):
            raise ValueError("Inspector 项目配置须为 YAML 文本")
        try:
            values = yaml.safe_load(content)
        except (yaml.YAMLError, RecursionError) as exc:
            raise ValueError(str(exc)) from exc
        fields = _mapping(values, "配置")
        if (
            type(fields.get("schema_version")) is not int
            or fields["schema_version"] != _SCHEMA_VERSION
        ):
            raise ValueError("不支持的 Inspector 项目配置版本")
        _unknown(
            fields,
            dict.fromkeys(("schema_version", "rules", "shared_settings")),
            "配置",
        )
        return cls.from_settings(
            catalog, fields.get("rules", {}), fields.get("shared_settings", {})
        )

    def to_yaml(self):
        """Serialize selected rules and shared values independently of a preset."""
        return yaml.safe_dump(
            {
                "schema_version": _SCHEMA_VERSION,
                "rules": self.rules,
                "shared_settings": self.shared_settings,
            },
            allow_unicode=True,
            sort_keys=False,
        )

    def apply_preset(self, catalog, preset_id):
        """Apply preset selections and supplied overrides to the current draft."""
        preset = next(
            (preset for preset in catalog.presets if preset.id == preset_id),
            None,
        )
        if preset is None:
            raise ValueError(f"未知规则预设 {preset_id}")
        rules = {
            name: deepcopy(values)
            | {"enabled": name in preset.rules}
            | preset.rules.get(name, {})
            for name, values in self.rules.items()
        }
        return self.from_settings(catalog, rules, self.shared_settings)

    def engine(self, catalog):
        """Compile a run from this configuration."""
        return RuleEngine(
            catalog, self.rules, shared_settings=self.shared_settings
        )
