"""Batch assignment and repair of persistent Shape IDs in annotation JSONs."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from stat import IO_REPARSE_TAG_MOUNT_POINT, S_ISREG
from typing import Any, Callable, Iterable, Optional

from anylabeling.annotation_schema import SHAPE_FIELDS, SHAPE_ID_FIELD
from anylabeling.services.json_storage import atomic_write_json
from anylabeling.views.labeling.shape_identity import (
    MISSING_SHAPE_ID,
    allocate_shape_id,
    new_shape_id,
    validate_shape_identities,
)

_RESERVED_FIELDS = (set(SHAPE_FIELDS) - {SHAPE_ID_FIELD}) | {
    "direction",
    "cuboid3d",
}


def validate_id_field(field: str) -> str:
    """Normalize an ID field name without allowing built-in data fields."""
    name = field.strip()
    if not name:
        raise ValueError("Shape ID field name must not be empty.")
    if name in _RESERVED_FIELDS:
        raise ValueError(
            "Use an ID field name that is not a built-in shape field."
        )
    return name


@dataclass(frozen=True)
class ShapeIdentityBatchOptions:
    """Configure independent Shape ID batch assignment behavior."""

    id_field: str = SHAPE_ID_FIELD
    repair_invalid: bool = True
    repair_duplicates: bool = True
    recursive: bool = True


@dataclass(frozen=True)
class ShapeIdentityBatchProgress:
    """Report live progress during batch Shape ID assignment."""

    files_completed: int
    files_total: int
    relative_path: Optional[str] = None
    files_updated: int = 0
    ids_assigned: int = 0


@dataclass(frozen=True)
class ShapeIdentityFileChange:
    """Record an updated annotation file and the number of IDs written."""

    path: Path
    assigned_count: int


@dataclass(frozen=True)
class ShapeIdentityBatchReport:
    """Summarize the completed or cancelled Shape ID batch run."""

    root: Optional[Path]
    id_field: str
    files_total: int
    files_scanned: int
    files_updated: int
    files_unchanged: int
    files_skipped: int
    ids_assigned: int
    cancelled: bool
    errors: tuple[tuple[str, str], ...] = ()
    updated_changes: tuple[ShapeIdentityFileChange, ...] = ()


def discover_json_files(
    root: Path | str,
    *,
    recursive: bool = True,
    cancelled: Callable[[], bool] = lambda: False,
    on_error: Optional[Callable[[Path, OSError], None]] = None,
) -> list[Path]:
    """Return sorted JSON paths without following links below the root."""
    root_path = Path(root).absolute()
    entries: list[Path] = []
    directories = [root_path]
    while directories and not cancelled():
        directory = directories.pop()
        try:
            with os.scandir(directory) as children:
                for child in children:
                    if cancelled():
                        break
                    try:
                        if child.is_dir(follow_symlinks=False):
                            if recursive and not _is_junction(child):
                                directories.append(Path(child.path))
                        elif child.name.lower().endswith(
                            ".json"
                        ) and child.is_file(follow_symlinks=False):
                            entries.append(Path(child.path))
                    except OSError as exc:
                        if on_error is not None:
                            on_error(Path(child.path), exc)
        except OSError as exc:
            if on_error is not None:
                on_error(directory, exc)
    return sorted(entries, key=lambda path: path.as_posix())


def _is_junction(entry: os.DirEntry) -> bool:
    return os.name == "nt" and (
        entry.stat(follow_symlinks=False).st_reparse_tag
        == IO_REPARSE_TAG_MOUNT_POINT
    )


def _assign_repairs(
    raw_values: tuple[Any, ...],
    options: ShapeIdentityBatchOptions,
    id_factory: Callable[[], str],
) -> dict[int, str]:
    """Return replacement IDs keyed by shape index."""
    unavailable = {
        value for value in raw_values if isinstance(value, str) and value
    }
    repairs = {}
    repair_reasons = {"missing"}
    if options.repair_invalid:
        repair_reasons.add("invalid")
    if options.repair_duplicates:
        repair_reasons.add("duplicate")

    for diagnostic in validate_shape_identities(raw_values):
        if diagnostic.reason in repair_reasons:
            assigned = allocate_shape_id(unavailable, id_factory)
            unavailable.add(assigned)
            repairs[diagnostic.index] = assigned

    return repairs


def _display_relative(path: Path, root_path: Optional[Path]) -> str:
    if root_path is None:
        return path.as_posix()
    try:
        return path.relative_to(root_path).as_posix()
    except ValueError:
        return path.as_posix()


def _process_file(
    file_path: Path,
    id_field: str,
    opts: ShapeIdentityBatchOptions,
    id_factory: Callable[[], str],
) -> ShapeIdentityFileChange | str | None:
    """Process one JSON file. Return change, error string, or None."""
    try:
        source_stat = file_path.lstat()
        if not S_ISREG(source_stat.st_mode):
            return "Not a regular annotation file"
        with file_path.open(encoding="utf-8-sig") as handle:
            document = json.load(handle)
    except (OSError, ValueError, RecursionError) as exc:
        return str(exc)

    if not isinstance(document, dict):
        return "Annotation JSON must contain an object"
    image_path = document.get("imagePath")
    if not isinstance(image_path, str) or not image_path.strip():
        return "Missing or invalid 'imagePath'"
    shapes = document.get("shapes")
    if not isinstance(shapes, list):
        return "Missing or invalid 'shapes' list"
    if any(not isinstance(shape, dict) for shape in shapes):
        return "Non-object entry inside 'shapes'"

    raw_values = tuple(
        shape.get(id_field, MISSING_SHAPE_ID) for shape in shapes
    )
    try:
        repairs = _assign_repairs(raw_values, opts, id_factory)
        if not repairs:
            return None
        for index, identity in repairs.items():
            shapes[index][id_field] = identity
        atomic_write_json(str(file_path), document, expected_stat=source_stat)
    except (OSError, ValueError, RecursionError, RuntimeError) as exc:
        return str(exc)
    return ShapeIdentityFileChange(
        path=file_path,
        assigned_count=len(repairs),
    )


def backfill_shape_identities(
    root: Path | str | None = None,
    *,
    files: Optional[Iterable[Path | str]] = None,
    options: Optional[ShapeIdentityBatchOptions] = None,
    on_progress: Optional[Callable[[ShapeIdentityBatchProgress], None]] = None,
    cancelled: Callable[[], bool] = lambda: False,
    id_factory: Callable[[], str] = new_shape_id,
) -> ShapeIdentityBatchReport:
    """Assign persistent unique IDs to JSON shapes missing them.

    Existing valid identities are preserved untouched. Files that require no
    changes are not rewritten so timestamps and scan caches remain intact.
    """
    opts = options or ShapeIdentityBatchOptions()
    id_field = validate_id_field(opts.id_field)

    root_path = Path(os.path.realpath(root)) if root is not None else None
    errors: list[tuple[str, str]] = []

    def record_error(path, error):
        errors.append((_display_relative(path, root_path), str(error)))

    if files is not None:
        target_files = list(dict.fromkeys(Path(p).absolute() for p in files))
    elif root_path is not None:
        target_files = discover_json_files(
            root_path,
            recursive=opts.recursive,
            cancelled=cancelled,
            on_error=record_error,
        )
    else:
        raise ValueError("Either root or files must be provided.")

    total = len(target_files)
    scanned = 0
    updated = 0
    unchanged = 0
    skipped = 0
    assigned_total = 0
    changes: list[ShapeIdentityFileChange] = []

    def _emit(rel=None):
        if on_progress is not None:
            on_progress(
                ShapeIdentityBatchProgress(
                    scanned, total, rel, updated, assigned_total
                )
            )

    stopped = files is None and cancelled()
    _emit()

    for file_path in target_files:
        if stopped or cancelled():
            stopped = True
            break
        rel_path = _display_relative(file_path, root_path)
        scanned += 1
        result = _process_file(file_path, id_field, opts, id_factory)
        if result is None:
            unchanged += 1
        elif isinstance(result, str):
            skipped += 1
            errors.append((rel_path, result))
        else:
            updated += 1
            assigned_total += result.assigned_count
            changes.append(result)
        _emit(rel_path)

    return ShapeIdentityBatchReport(
        root=root_path,
        id_field=id_field,
        files_total=total,
        files_scanned=scanned,
        files_updated=updated,
        files_unchanged=unchanged,
        files_skipped=skipped,
        ids_assigned=assigned_total,
        cancelled=stopped,
        errors=tuple(errors),
        updated_changes=tuple(changes),
    )
