"""Reuse unaffected findings from the current image after an edit."""

from dataclasses import replace

from anylabeling.annotation_schema import SHAPE_ID_FIELD

from .engine import RuleStatus
from .group_rules import is_valid_group_id, orphan_recheck_indices


def _same_value(before, after):
    # Python considers True and 1 equal, but rules distinguish their types.
    if type(before) is not type(after):
        return False
    if isinstance(before, dict):
        return before.keys() == after.keys() and all(
            _same_value(value, after[key]) for key, value in before.items()
        )
    if isinstance(before, list):
        return len(before) == len(after) and all(
            _same_value(old, new) for old, new in zip(before, after)
        )
    return before == after


def _changes(before, after):
    changes = {}
    for index in before.keys() | after.keys():
        if index not in before or index not in after:
            changes[index] = None
            continue
        old, new = before[index], after[index]
        fields = {
            key
            for key in old.keys() | new.keys()
            if not _same_value(old.get(key), new.get(key))
        }
        if fields:
            changes[index] = fields
    return changes


def _affected(rule, changes):
    fields = rule.declaration.recheck_fields
    if fields is None:
        return set(changes)
    fields = {*fields, SHAPE_ID_FIELD}
    if rule.id == "required_fields":
        fields.update(rule.params["fields"])
    elif rule.id == "attribute_consistency":
        fields.update(rule.params["keypoint_attributes"])
        fields.add(rule.params["orphan_flag"])
    return {
        index
        for index, edited in changes.items()
        if edited is None or fields.intersection(edited)
    }


def _remember_changes(remembered, changes):
    for index, fields in changes.items():
        if index not in remembered:
            remembered[index] = fields
        elif remembered[index] is None or fields is None:
            remembered[index] = None
        else:
            remembered[index] = remembered[index] | fields


def _affected_groups(indices, before, after):
    return {
        group_id
        for source in (before, after)
        for index in indices
        if is_valid_group_id(group_id := source.get(index, {}).get("group_id"))
    }


def _uses_index(issue, indices):
    return issue.shape_index in indices or any(
        ref.shape_index in indices for ref in issue.related_shapes
    )


def _has_coverage_note(result):
    return bool(result.reason) and result.status in (
        RuleStatus.PASS,
        RuleStatus.HIT,
    )


def _merge(rule, annotation, fresh, retained):
    issues = retained + fresh.issues
    cap = rule.params.get("max_pairs", len(issues))
    if (
        fresh.status is RuleStatus.ERROR
        or _has_coverage_note(fresh)
        or len(issues) > cap
    ):
        return rule.evaluate(annotation)
    if issues:
        return replace(
            fresh, issues=issues, status=RuleStatus.HIT, reason=None
        )
    return fresh


def _recheck(rule, annotation, old, positions, before, after, scope):
    declaration = rule.declaration
    if (
        declaration.recheck_fields is None
        or _has_coverage_note(old)
        or old.status is RuleStatus.ERROR
    ):
        return rule.evaluate(annotation)
    if rule.id == "group_orphan":
        positions = orphan_recheck_indices(
            before, after, positions, rule.params
        )
        if not positions:
            return old
        fresh = rule.evaluate(annotation, involving=positions & after.keys())
        retained = tuple(
            issue for issue in old.issues if not _uses_index(issue, positions)
        )
    elif scope == "pair":
        fresh = rule.evaluate(annotation, involving=positions & after.keys())
        retained = tuple(
            issue for issue in old.issues if not _uses_index(issue, positions)
        )
    elif scope == "group":
        groups = _affected_groups(positions, before, after)
        if rule.id == "corner_completeness" and any(
            not is_valid_group_id(record.get("group_id"))
            for source in (before, after)
            for position in positions
            if (record := source.get(position)) is not None
        ):
            return rule.evaluate(annotation)
        members = [
            index
            for index, shape in after.items()
            if is_valid_group_id(group_id := shape.get("group_id"))
            and group_id in groups
        ]
        fresh = rule.evaluate(annotation, indices=members)
        retained = tuple(
            issue for issue in old.issues if issue.group_id not in groups
        )
    else:
        fresh = rule.evaluate(annotation, indices=positions & after.keys())
        retained = tuple(
            issue
            for issue in old.issues
            if issue.shape_index is not None
            and issue.shape_index not in positions
        )
    return _merge(rule, annotation, fresh, retained)


def _has_same_structure(before, after):
    return all(
        type(old) is type(new)
        for old, new in zip(before.shapes or (), after.shapes or ())
    ) and (
        (before.shapes is not None) == (after.shapes is not None)
        and len(before.shapes or ()) == len(after.shapes or ())
        and type(before.document) is type(after.document)
        and before.parse_error == after.parse_error
        and before.source_error == after.source_error
    )


def _same_sources(rule, previous, annotation):
    if rule.id == "json_structure":
        previous = previous.saved_source or previous
        annotation = annotation.saved_source or annotation
    if rule.declaration.scope == "file":
        return _has_same_structure(previous, annotation)
    if "image_size" in rule.declaration.requires_source:
        return all(
            _same_value(
                previous.document.get(field), annotation.document.get(field)
            )
            for field in ("imageWidth", "imageHeight")
        )
    return True


def _scope(rule):
    if rule.id == "count_constraint" and all(
        row.get("scope", "image") == "group" for row in rule.params["counts"]
    ):
        return "group"
    return rule.declaration.scope


class LiveRecheck:
    """Keep current-image findings and track what needs checking after save."""

    def __init__(self):
        self.reset()

    def reset(self):
        """Release the snapshot and findings when the image changes."""
        self._annotation = None
        self._engine = None
        self._results = ()
        self._draft_changes = {}

    def evaluate(self, annotation, engine, *, saved=False):
        """Refresh findings, retaining unrelated evidence at current positions."""
        previous = self._annotation
        if (
            engine is not self._engine
            or previous.shapes is None
            or annotation.shapes is None
        ):
            results = engine.evaluate(annotation)
        else:
            current = dict(annotation.objects())
            before = dict(previous.objects())
            changes = _changes(before, current)
            _remember_changes(self._draft_changes, changes)
            if saved:
                changes = self._draft_changes
            results = tuple(
                self._review_rule(
                    rule,
                    annotation,
                    old,
                    previous,
                    changes,
                    before,
                    current,
                )
                for rule, old in zip(engine.rules, self._results)
            )
        if saved:
            self._draft_changes.clear()
        self._annotation = annotation
        self._engine = engine
        self._results = results
        return results

    @staticmethod
    def _review_rule(
        rule,
        annotation,
        old,
        previous,
        changes,
        before,
        current,
    ):
        if not rule.enabled:
            return old
        if not _same_sources(rule, previous, annotation):
            return rule.evaluate(annotation)
        positions = _affected(rule, changes)
        scope = _scope(rule)
        if not positions or scope == "file":
            return old
        if scope == "image":
            return rule.evaluate(annotation)
        return _recheck(
            rule, annotation, old, positions, before, current, scope
        )
