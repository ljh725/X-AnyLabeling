"""Load Inspector rule declarations and apply their execution conditions."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import MappingProxyType

import yaml

from . import category_rules, group_rules, pair_rules, project_rules, rules
from .rules import Annotation, Issue, is_empty_value

_DECLARATION = (
    Path(__file__).resolve().parents[2] / "configs" / "inspector_rules.yaml"
)
CHECKS = {
    "json_structure": rules.json_structure,
    "required_fields": rules.required_fields,
    "points_count": rules.points_count,
    "coordinate_format": rules.coordinate_format,
    "bbox_geometry_valid": rules.bbox_geometry_valid,
    "image_bounds": rules.image_bounds,
    "label_allowlist": category_rules.label_allowlist,
    "shape_type_binding": category_rules.shape_type_binding,
    "attribute_consistency": category_rules.attribute_consistency,
    "group_id_valid": group_rules.group_id_valid,
    "group_id_required": group_rules.group_id_required,
    "group_member_unique": group_rules.group_member_unique,
    "group_completeness": group_rules.group_completeness,
    "group_orphan": group_rules.group_orphan,
    "duplicate_boxes": pair_rules.duplicate_boxes,
    "category_relation": pair_rules.category_relation,
    "count_constraint": project_rules.count_constraint,
    "pen_containment": project_rules.pen_containment,
    "corner_completeness": project_rules.corner_completeness,
}
_DATA_REQUIREMENTS = {
    "shapes": "没有标注对象",
    "assigned_group_id": "图中没有已填写分组号的对象",
    "group_id": "图中没有带合法分组号的对象",
    "point_shapes": "图中没有 point 形状的关键点",
}


class RuleStatus(str, Enum):
    """The mutually exclusive outcomes of a rule evaluation."""

    PASS = "通过"
    HIT = "命中"
    NOT_EXECUTED = "未执行"
    NOT_APPLICABLE = "不适用"
    ERROR = "异常"


@dataclass(frozen=True)
class RuleDeclaration:
    """Store one rule as declared by the Inspector catalog."""

    id: str
    title: str
    scope: str
    severity: str
    default_enabled: bool
    requires_config: tuple[str, ...]
    requires_source: tuple[str, ...]
    requires_data: tuple[str, ...]
    params: dict
    checks: tuple[str, ...] = ()
    notes: str = ""
    recheck_fields: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RulePreset:
    """Initial rule selections and overrides from the declaration file."""

    id: str
    name: str
    rules: dict


@dataclass(frozen=True)
class RuleCatalog:
    """Store the versioned rule declarations shared across scans."""

    version: int
    rules: tuple[RuleDeclaration, ...]
    presets: tuple[RulePreset, ...] = ()

    @property
    def shared_parameters(self):
        """Return the declared project-wide parameters by their stable keys."""
        return {
            name: spec
            for rule in self.rules
            for name, spec in rule.params.items()
            if spec.get("shared")
        }

    @classmethod
    def load(cls, path=None):
        """Load declarations and reject duplicates or unsupported schemas."""
        with Path(path or _DECLARATION).open(encoding="utf-8") as stream:
            data = yaml.safe_load(stream)
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError("不支持的 Inspector 规则声明版本")
        declarations = []
        seen = set()
        for entry in data["rules"]:
            rule_id = entry["id"]
            if rule_id in seen:
                raise ValueError(f"规则编号重复：{rule_id}")
            seen.add(rule_id)
            fields = entry.get("recheck_fields")
            declarations.append(
                RuleDeclaration(
                    rule_id,
                    entry["title"],
                    entry["scope"],
                    entry["severity"],
                    entry["default_enabled"],
                    tuple(entry["requires_config"]),
                    tuple(entry["requires_source"]),
                    tuple(entry["requires_data"]),
                    entry["params"],
                    tuple(entry.get("checks", ())),
                    entry.get("notes", ""),
                    None if fields is None else tuple(fields),
                )
            )
        presets = tuple(
            RulePreset(entry["id"], entry["name"], entry["rules"])
            for entry in data.get("presets", ())
        )
        return cls(data["schema_version"], tuple(declarations), presets)


@dataclass(frozen=True)
class RuleResult:
    """Record the status and supporting evidence for one file and rule."""

    rule_id: str
    severity: str
    status: RuleStatus
    reason: str | None = None
    issues: tuple[Issue, ...] = ()


def _source_reason(name, annotation):
    if name == "annotation_input":
        return annotation.source_error
    if name == "shape_list":
        return (
            None
            if annotation.shapes is not None
            else annotation.source_error or "没有可读取的 shapes 列表"
        )
    if name == "image_size":
        document = (
            annotation.document
            if isinstance(annotation.document, dict)
            else {}
        )
        missing = [
            field
            for field in ("imageWidth", "imageHeight")
            if type(document.get(field)) is not int or document[field] <= 0
        ]
        if missing:
            return f"缺少有效图片尺寸：{', '.join(missing)}"
        return None
    return f"缺少数据源：{name}"


def _has_data(name, annotation):
    if name == "shapes":
        return next(annotation.objects(), None) is not None
    if name == "assigned_group_id":
        return any(
            shape.get("group_id") is not None
            for _, shape in annotation.objects()
        )
    if name == "group_id":
        return any(
            group_rules.is_valid_group_id(shape.get("group_id"))
            for _, shape in annotation.objects()
        )
    if name == "point_shapes":
        return any(
            shape.get("shape_type") == "point"
            for _, shape in annotation.objects()
        )
    return False


def _parameter_title(rule, name):
    title = rule.params.get(name, {}).get("title")
    return f"{title}（{name}）" if title else name


def _freeze(value):
    if isinstance(value, dict):
        return MappingProxyType(
            {key: _freeze(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class _ConfiguredRule:
    declaration: RuleDeclaration
    enabled: bool
    params: Mapping
    cache_key: str

    @property
    def id(self):
        return self.declaration.id

    @property
    def title(self):
        return self.declaration.title

    def evaluate(self, annotation, *, indices=None, involving=None):
        rule = self.declaration

        def result(status, reason=None, issues=()):
            severity = rule.severity
            if severity == "policy" and issues:
                severity = max(
                    (issue.severity for issue in issues),
                    key=pair_rules.SEVERITY_ORDER.__getitem__,
                )
            return RuleResult(rule.id, severity, status, reason, issues)

        if not self.enabled:
            return result(RuleStatus.NOT_EXECUTED, "规则未启用")
        if rule.id == "json_structure" and annotation.saved_source is not None:
            annotation = annotation.saved_source
        try:
            missing = [
                _parameter_title(rule, name)
                for name in rule.requires_config
                if is_empty_value(self.params.get(name))
            ]
            if missing:
                return result(
                    RuleStatus.NOT_EXECUTED, f"缺少配置：{', '.join(missing)}"
                )
            for name in rule.requires_source:
                reason = _source_reason(name, annotation)
                if reason:
                    return result(RuleStatus.NOT_EXECUTED, reason)
            for name in rule.requires_data:
                if not _has_data(name, annotation):
                    reason = _DATA_REQUIREMENTS.get(name, f"数据没有 {name}")
                    return result(RuleStatus.NOT_APPLICABLE, reason)
            check = CHECKS.get(rule.id)
            if check is None:
                return result(RuleStatus.NOT_EXECUTED, "规则尚未实现")
            if indices is not None:
                annotation = annotation.with_objects(indices)
            options = {} if involving is None else {"involving": involving}
            outcome = check(annotation, self.params, **options)
        except Exception as exc:
            return result(RuleStatus.ERROR, f"{type(exc).__name__}: {exc}")
        if outcome.not_executed_reason:
            return result(RuleStatus.NOT_EXECUTED, outcome.not_executed_reason)
        if outcome.inapplicable_reason:
            return result(
                RuleStatus.NOT_APPLICABLE, outcome.inapplicable_reason
            )
        if outcome.issues:
            return result(RuleStatus.HIT, outcome.note, outcome.issues)
        return result(RuleStatus.PASS, outcome.note)


def _shared_parameters(catalog, settings):
    declarations = catalog.shared_parameters
    settings = settings or {}
    unknown = settings.keys() - declarations.keys()
    if unknown:
        raise ValueError(f"未知共享配置：{', '.join(sorted(unknown))}")
    params = {
        name: settings.get(name, spec.get("default"))
        for name, spec in declarations.items()
    }
    if "mutex_pairs" in params:
        params["mutex_pairs"] = pair_rules.normalize_mutex_pairs(
            params["mutex_pairs"]
        )
    return params


class RuleEngine:
    """Evaluate declared rules with defaults or a run's selected settings."""

    def __init__(self, catalog=None, settings=None, *, shared_settings=None):
        catalog = catalog or RuleCatalog.load()
        self.version = catalog.version
        shared = _shared_parameters(catalog, shared_settings)
        configured = []
        if settings is not None:
            unknown = settings.keys() - {rule.id for rule in catalog.rules}
            if unknown:
                raise ValueError(f"未知规则：{', '.join(sorted(unknown))}")
        for rule in catalog.rules:
            selected = settings is not None and rule.id in settings
            if rule.id not in CHECKS and not selected:
                continue
            overrides = dict(settings[rule.id]) if selected else {}
            enabled = overrides.pop(
                "enabled",
                rule.default_enabled if settings is None else selected,
            )
            unknown = overrides.keys() - rule.params.keys()
            if unknown:
                raise ValueError(
                    f"{rule.id} 有未知参数：{', '.join(sorted(unknown))}"
                )
            duplicate_settings = {
                name for name in overrides if rule.params[name].get("shared")
            }
            if duplicate_settings:
                names = ", ".join(sorted(duplicate_settings))
                raise ValueError(
                    f"请通过 shared_settings 设置共享参数 {names}"
                )
            params = {
                name: (
                    shared[name] if spec.get("shared") else spec.get("default")
                )
                for name, spec in rule.params.items()
            }
            params.update(overrides)
            if rule.id == "duplicate_boxes":
                pair_rules.prepare_duplicate_params(params, rule.params)
            key = json.dumps(
                [
                    catalog.version,
                    rule.id,
                    rule.severity,
                    rule.requires_config,
                    rule.requires_source,
                    rule.requires_data,
                    enabled,
                    params,
                ],
                sort_keys=True,
            )
            configured.append(
                _ConfiguredRule(rule, enabled, _freeze(params), key)
            )
        self.rules = tuple(configured)

    def evaluate(self, annotation: Annotation) -> tuple[RuleResult, ...]:
        """Evaluate every configured rule once for a raw annotation."""
        return tuple(rule.evaluate(annotation) for rule in self.rules)
