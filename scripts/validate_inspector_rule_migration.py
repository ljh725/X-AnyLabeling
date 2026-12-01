"""Check Inspector's migration inventory against the rule declarations."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import yaml

_REPO = Path(__file__).resolve().parents[1]
_DECLARATIONS = _REPO / "anylabeling/configs/inspector_rules.yaml"
_MIGRATION = (
    _REPO
    / "openspec/changes/archive/2026-11-26-inspector-rule-templates/rule-migration.csv"
)
_HISTORICAL_COUNT = 52
_CSV_FIELDS = {"序号", "旧编号", "新规则", "拆分部分", "处置", "迁移说明"}


class _UniqueKeysLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in mapping:
                raise ValueError(
                    f"规则声明第 {key_node.start_mark.line + 1} 行重复键 {key!r}"
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def _duplicates(values):
    return sorted(
        value for value, count in Counter(values).items() if count > 1
    )


def _check_targets(targets, rule_ids, context, errors):
    for target in sorted(set(targets) - rule_ids):
        errors.append(f"{context} 引用了不存在的新规则 {target}")


def _register(registry, source, action, targets, errors):
    if source in registry:
        errors.append(f"{source} 在规则声明中重复登记去向")
    else:
        registry[source] = (action, frozenset(targets))


def _declared_migrations(data, errors):
    rules = data["rules"]
    ids = [rule["id"] for rule in rules]
    rule_ids = set(ids)
    for name in _duplicates(ids):
        errors.append(f"新规则编号重复 {name}")
    registry = {}
    for rule in rules:
        target = rule["id"]
        for source in rule.get("supersedes", ()):
            action = "keep" if source == target else "merge"
            _register(registry, source, action, [target], errors)

    for source, parts in data.get("split_sources", {}).items():
        targets = [part["target"] for part in parts]
        names = [part["part"].strip() for part in parts]
        if len(parts) < 2 or any(not name for name in names):
            errors.append(f"{source} 须登记至少两个有说明的拆分部分")
        for name in _duplicates(names):
            errors.append(f"{source} 拆分部分重复 {name}")
        _check_targets(targets, rule_ids, f"{source} 拆分", errors)
        _register(registry, source, "split", targets, errors)

    for exclusion in data.get("excluded", ()):
        for source in exclusion["ids"]:
            if not exclusion["reason"].strip():
                errors.append(f"{source} 缺少移出原因")
            if source in rule_ids:
                errors.append(f"{source} 已移出但仍声明为执行规则")
            _register(registry, source, "move_out", (), errors)

    presets = data.get("presets", ())
    for name in _duplicates(preset["id"] for preset in presets):
        errors.append(f"预设编号重复 {name}")
    for preset in presets:
        _check_targets(
            preset["rules"], rule_ids, f"预设 {preset['id']}", errors
        )
    return rule_ids, registry


def _check_inventory(rows, rule_ids, registry, errors):
    sequence = [row["序号"].strip() for row in rows]
    sources = [row["旧编号"].strip() for row in rows]
    expected = {str(number) for number in range(1, _HISTORICAL_COUNT + 1)}
    if len(rows) != _HISTORICAL_COUNT or set(sequence) != expected:
        errors.append(f"迁移表须恰好登记序号 1 至 {_HISTORICAL_COUNT}")
    for source in _duplicates(sources):
        errors.append(f"迁移表旧编号重复 {source}")
    for source in sorted(registry.keys() - set(sources)):
        errors.append(f"迁移表缺少已声明的旧编号 {source}")

    for row, source in zip(rows, sources):
        targets = [
            name.strip() for name in row["新规则"].split(";") if name.strip()
        ]
        action = row["处置"].strip()
        _check_targets(targets, rule_ids, f"迁移表 {source}", errors)
        if not source or source not in registry:
            errors.append(
                f"序号 {row['序号']} 的旧编号 {source!r} 缺少去向声明"
            )
        elif (action, frozenset(targets)) != registry[source]:
            errors.append(f"{source} 在迁移表的处置或目标与规则声明不一致")
        if len(targets) != len(set(targets)):
            errors.append(f"{source} 在迁移表重复列出目标")
        if action == "split" and not row["拆分部分"].strip():
            errors.append(f"{source} 在迁移表缺少拆分说明")
        if action == "move_out" and not row["迁移说明"].strip():
            errors.append(f"{source} 在迁移表缺少移出原因")


def validate_migration(declarations, migration):
    """Return all discrepancies between the rule YAML and the history CSV."""
    errors = []
    try:
        with Path(declarations).open(encoding="utf-8-sig") as stream:
            data = yaml.load(stream, Loader=_UniqueKeysLoader)
        rule_ids, registry = _declared_migrations(data, errors)
    except (
        OSError,
        KeyError,
        AttributeError,
        TypeError,
        ValueError,
        yaml.YAMLError,
    ) as exc:
        return [f"无法读取规则声明 {declarations}：{exc}"]

    try:
        with Path(migration).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            missing = _CSV_FIELDS - set(reader.fieldnames or ())
            if missing:
                return [*errors, f"迁移表缺少列 {', '.join(sorted(missing))}"]
            rows = list(reader)
        if any(
            row.get(None) or any(row[field] is None for field in _CSV_FIELDS)
            for row in rows
        ):
            return [*errors, f"迁移表 {migration} 存在列数不一致的行"]
    except (OSError, UnicodeError, csv.Error) as exc:
        return [*errors, f"无法读取迁移表 {migration}：{exc}"]
    _check_inventory(rows, rule_ids, registry, errors)
    return errors


def main(argv=None):
    """Validate the committed inventory or explicitly supplied files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declarations", type=Path, default=_DECLARATIONS)
    parser.add_argument("--migration", type=Path, default=_MIGRATION)
    args = parser.parse_args(argv)
    errors = validate_migration(args.declarations, args.migration)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Inspector 规则迁移校验通过，共 {_HISTORICAL_COUNT} 条历史明细。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
