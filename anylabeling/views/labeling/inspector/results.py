"""Represent, filter and persist review state for Inspector findings."""

import hashlib
import json
import os
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from PyQt6 import QtCore, QtGui

from anylabeling.services.inspection.pair_rules import SEVERITY_ORDER
from anylabeling.services.inspection.rules import Issue, ShapeReference

_DISPLAY = QtCore.Qt.ItemDataRole.DisplayRole
_SORT = QtCore.Qt.ItemDataRole.UserRole
COLUMNS = (
    "Severity",
    "Rule",
    "Image",
    "Objects",
    "Reason",
    "Status",
    "Source",
)
SEVERITIES = {"red": "Red", "yellow": "Yellow", "hint": "Hint"}
IGNORE_REASONS = {
    "normal": "Data is valid",
    "false_positive": "False positive",
}
_STATUS = {"all": "All statuses", "pending": "Pending", "ignored": "Ignored"}
_COLORS = {"red": "#d84040", "yellow": "#b67a00"}


def _digest(value):
    encoded = json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def path_key(path):
    """Normalize a path for comparison in the current filesystem."""
    return os.path.normcase(os.path.realpath(path))


def project_key(root):
    """Return the project digest used by Inspector settings."""
    return _digest(path_key(root))


def relative_image(root, file):
    """Return the stored image path in the coordinate system of the scan."""
    if not file.image_path:
        return None
    image = (
        root
        / Path(file.relative_path).parent
        / file.image_path.replace("\\", "/")
    )
    try:
        return Path(os.path.relpath(image, root)).as_posix()
    except (
        ValueError
    ):  # A saved annotation may reference another Windows drive.
        return image.as_posix()


@dataclass(frozen=True)
class IssueRow:
    """Bind a rule issue to its original annotation and image addresses."""

    annotation: str
    image: str | None
    rule_id: str
    rule_title: str
    severity: str
    issue: Issue
    ambiguous_ids: frozenset[str]
    coverage_reason: str | None = None
    source: str = "Dataset scan"

    @cached_property
    def references(self):
        """Expose all affected shape references, including single-shape issues."""
        if self.issue.related_shapes:
            return self.issue.related_shapes
        if self.issue.shape_index is not None:
            return (
                ShapeReference(
                    self.issue.shape_index,
                    self.issue.shape_id,
                    self.issue.shape_label,
                    self.issue.group_id,
                ),
            )
        return ()

    @cached_property
    def stable_ids(self):
        """Return an empty tuple for file findings or None for ambiguous objects."""
        ids = tuple(ref.shape_id for ref in self.references)
        if any(not value or value in self.ambiguous_ids for value in ids):
            return None
        if len(set(ids)) != len(ids):
            return None
        return ids

    @property
    def image_text(self):
        """Display the annotation path when the image association is unavailable."""
        return self.image or self.annotation

    @cached_property
    def object_text(self):
        """Show the label and stable identifier of each affected object."""
        return (
            " / ".join(
                f"{ref.label or '—'} [{ref.shape_id or '—'}]"
                for ref in self.references
            )
            or "—"
        )

    @cached_property
    def ignore_key(self):
        """Key an ignore by annotation, rule and sorted stable object IDs."""
        return self._ignore_key(self.annotation)

    @cached_property
    def legacy_ignore_key(self):
        """Find an existing ignore stored under the old image path key."""
        return self._ignore_key(self.image_text)

    def _ignore_key(self, path):
        ids = self.stable_ids
        if ids is None:
            return None
        return _digest(
            (
                os.path.normcase(os.path.normpath(path)),
                self.rule_id,
                sorted(ids),
            )
        )


def rows_for_file(root, file, titles, *, source="Dataset scan"):
    """Yield review rows for a completed file."""
    if not any(result.issues for result in file.results):
        return
    image = relative_image(root, file)
    for result in file.results:
        for issue in result.issues:
            yield IssueRow(
                file.relative_path,
                image,
                result.rule_id,
                titles.get(result.rule_id, result.rule_id),
                issue.severity or result.severity,
                issue,
                file.ambiguous_ids,
                result.reason,
                source,
            )


class IgnoreStore:
    """Store project-scoped ignore reasons in the current QSettings profile."""

    def __init__(self, settings, root):
        self._settings = settings
        self._legacy_prefix = f"inspector/ignored/{project_key(root)}"
        self._prefix = f"{self._legacy_prefix}/by_annotation"
        self._values = self._load(self._prefix)
        self._legacy = self._load(self._legacy_prefix)

    def _load(self, prefix):
        settings = self._settings
        settings.beginGroup(prefix)
        try:
            return {key: settings.value(key) for key in settings.childKeys()}
        finally:
            settings.endGroup()

    def adopt_legacy(self, row):
        """Migrate a legacy reason while the original image is identifiable."""
        if not self._legacy:
            return
        old_key = row.legacy_ignore_key
        reason = self._legacy.get(old_key)
        if not isinstance(reason, str) or reason not in IGNORE_REASONS:
            return
        if row.ignore_key not in self._values:
            self.set_reason(row, reason)
        if self._settings.status() != QtCore.QSettings.Status.NoError:
            return
        self._settings.remove(f"{self._legacy_prefix}/{old_key}")
        self._settings.sync()
        self._legacy.pop(old_key)

    def reason(self, row):
        """Read the saved reason code for a row."""
        return self._values.get(row.ignore_key) if self._values else None

    def set_reason(self, row, reason):
        """Write or remove a reason for an unambiguously identified row."""
        key = row.ignore_key
        if key is None or (
            reason is not None and reason not in IGNORE_REASONS
        ):
            return False
        path = f"{self._prefix}/{key}"
        if reason is None:
            self._settings.remove(path)
            self._values.pop(key, None)
        else:
            self._settings.setValue(path, reason)
            self._values[key] = reason
        self._settings.sync()
        return True


@dataclass
class _DraftFindings:
    annotation: str
    saved_rows: list[IssueRow]


class ProblemModel(QtCore.QAbstractTableModel):
    """Present stable issue records as a sortable seven-column table."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.text = text
        self.rows = []
        self.ignored = None
        self._saved_rechecks = set()
        self._draft = None

    def reset(self, ignored):
        """Replace the project and clear the previous scan."""
        self.beginResetModel()
        self.rows.clear()
        self.ignored = ignored
        self._saved_rechecks.clear()
        self._draft = None
        self.endResetModel()

    def append(self, rows):
        """Append completed rows as one table-model insertion."""
        scanned = []
        for row in rows:
            if self.ignored is not None:
                self.ignored.adopt_legacy(row)
            if row.annotation in self._saved_rechecks:
                continue
            if (
                self._draft is not None
                and self._draft.annotation == row.annotation
            ):
                self._draft.saved_rows.append(row)
            else:
                scanned.append(row)
        rows = scanned
        if rows:
            start = len(self.rows)
            self.beginInsertRows(
                QtCore.QModelIndex(), start, start + len(rows) - 1
            )
            self.rows.extend(rows)
            self.endInsertRows()

    def apply_recheck(self, path, rows, *, unsaved):
        """Overlay a draft or replace the saved findings for one annotation."""
        if self._draft is not None and path != self._draft.annotation:
            self.discard_draft()
        if unsaved and self._draft is None:
            self._draft = _DraftFindings(
                path,
                [row for row in self.rows if row.annotation == path],
            )
        elif not unsaved:
            self._draft = None
            self._saved_rechecks.add(path)
        if self.ignored is not None:
            for row in rows:
                self.ignored.adopt_legacy(row)
        self._replace_file(path, rows)

    def discard_draft(self):
        """Restore the saved findings when leaving a draft's image."""
        if self._draft is not None:
            draft = self._draft
            self._draft = None
            self._replace_file(draft.annotation, draft.saved_rows)

    def _replace_file(self, path, rows):
        first = next(
            (
                index
                for index, row in enumerate(self.rows)
                if row.annotation == path
            ),
            len(self.rows),
        )
        end = first
        while end < len(self.rows) and self.rows[end].annotation == path:
            end += 1
        parent = QtCore.QModelIndex()
        if end > first:
            self.beginRemoveRows(parent, first, end - 1)
            del self.rows[first:end]
            self.endRemoveRows()
        if rows:
            self.beginInsertRows(parent, first, first + len(rows) - 1)
            self.rows[first:first] = rows
            self.endInsertRows()

    def set_reason(self, index, reason):
        """Persist and refresh the shared ignored state for matching rows."""
        if index.isValid() and self.ignored.set_reason(
            self.rows[index.row()], reason
        ):
            self.dataChanged.emit(
                self.index(0, 5), self.index(len(self.rows) - 1, 5)
            )

    def rowCount(self, parent=QtCore.QModelIndex()):
        """Return the visible source record count."""
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QtCore.QModelIndex()):
        """Return the seven review columns."""
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=_DISPLAY):
        """Return the human-facing column title."""
        if (
            role == _DISPLAY
            and orientation == QtCore.Qt.Orientation.Horizontal
        ):
            return self.text(COLUMNS[section])
        return None

    def data(self, index, role=_DISPLAY):
        """Provide display, sort and severity color roles."""
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        column = index.column()
        if role == QtCore.Qt.ItemDataRole.ForegroundRole and column == 0:
            color = _COLORS.get(row.severity)
            return QtGui.QColor(color) if color else None
        if role == _SORT and column == 0:
            return SEVERITY_ORDER.get(row.severity, -1)
        if role not in (_DISPLAY, _SORT, QtCore.Qt.ItemDataRole.ToolTipRole):
            return None
        values = (
            lambda: self.text(SEVERITIES.get(row.severity, "Hint")),
            lambda: f"{row.rule_title} ({row.rule_id})",
            lambda: row.image_text,
            lambda: row.object_text,
            lambda: row.issue.reason,
            lambda: self._status(row),
            lambda: self.text(row.source),
        )
        return values[column]()

    def _status(self, row):
        reason = self.ignored.reason(row)
        if reason in IGNORE_REASONS:
            return f"{self.text(_STATUS['ignored'])} ({self.text(IGNORE_REASONS[reason])})"
        return self.text(_STATUS["pending"])


class ProblemFilter(QtCore.QSortFilterProxyModel):
    """Filter by status, severity, rule, image and referenced object."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.severity = ""
        self.status = "pending"
        self.rule = ""
        self.image = ""
        self.objects = ""
        self.object_id = None
        self.setSortRole(_SORT)
        self.setSortCaseSensitivity(QtCore.Qt.CaseSensitivity.CaseInsensitive)

    def filterAcceptsRow(self, index, parent):
        """Keep rows matching the active filters."""
        model = self.sourceModel()
        row = model.rows[index]
        ignored = bool(model.ignored.reason(row))
        if self.status != "all" and (self.status == "ignored") != ignored:
            return False
        if self.object_id is not None and self.object_id not in (
            row.stable_ids or ()
        ):
            return False
        return (
            (not self.severity or row.severity == self.severity)
            and (
                not self.rule
                or self.rule in f"{row.rule_title} {row.rule_id}".casefold()
            )
            and (not self.image or self.image in row.image_text.casefold())
            and (
                not self.objects or self.objects in row.object_text.casefold()
            )
        )
