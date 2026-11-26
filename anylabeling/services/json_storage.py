"""Shared persistence for JSON documents."""

import json
import os
import tempfile
from typing import Any, Mapping


def atomic_write_json(
    path: str,
    payload: Mapping[str, Any],
    *,
    expected_stat: os.stat_result | None = None,
) -> str:
    """Atomically replace JSON unless the optional source stat has changed."""
    directory = os.path.dirname(os.path.abspath(path))
    if expected_stat is None:
        os.makedirs(directory, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".json_", suffix=".tmp", dir=directory
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        if expected_stat is not None:
            current = os.stat(path, follow_symlinks=False)
            if (
                not os.path.samestat(current, expected_stat)
                or current.st_size != expected_stat.st_size
                or current.st_mtime_ns != expected_stat.st_mtime_ns
                or current.st_ctime_ns != expected_stat.st_ctime_ns
            ):
                raise OSError("Annotation changed during processing")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return path
