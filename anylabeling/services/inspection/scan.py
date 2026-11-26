"""Scan and cache raw annotations within one Inspector session."""

import os
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from uuid import uuid4

from anylabeling.annotation_schema import SHAPE_ID_FIELD

from .engine import Annotation, RuleEngine, RuleResult, RuleStatus
from .rules import read_annotation as _load_annotation


@dataclass(frozen=True)
class FileResult:
    """Store rule results using the dataset-relative annotation path."""

    relative_path: str
    results: tuple[RuleResult, ...]
    image_path: str | None = None
    ambiguous_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ScanSample:
    """A detached annotation snapshot supplied for a current-image trial."""

    relative_path: str
    annotation: Annotation
    unsaved: bool = False


@dataclass(frozen=True)
class ScanProgress:
    """Report file counts, the active rule and an estimated duration."""

    files_completed: int
    files_total: int
    relative_path: str | None = None
    rules_completed: int = 0
    rules_total: int = 0
    rule_id: str | None = None
    rule_title: str | None = None
    remaining_seconds: float | None = None


@dataclass(frozen=True)
class ScanBatch:
    """Retain the scope and completed results of a full or stopped scan."""

    batch_id: str
    stage: str
    dataset_root: Path
    started_at: datetime
    rule_set_version: int
    rule_ids: tuple[str, ...]
    files: tuple[FileResult, ...]
    files_total: int
    cancelled: bool

    @property
    def status_counts(self):
        """Count each status across the completed files and rules."""
        counts = Counter({status: 0 for status in RuleStatus})
        counts.update(
            result.status for file in self.files for result in file.results
        )
        return counts

    @property
    def checked_count(self):
        """Count rule evaluations that passed or found an issue."""
        counts = self.status_counts
        return counts[RuleStatus.PASS] + counts[RuleStatus.HIT]

    @property
    def rule_statuses(self):
        """Summarize each rule with errors and hits taking precedence."""
        precedence = {
            status: index
            for index, status in enumerate(
                (
                    RuleStatus.NOT_APPLICABLE,
                    RuleStatus.NOT_EXECUTED,
                    RuleStatus.PASS,
                    RuleStatus.HIT,
                    RuleStatus.ERROR,
                )
            )
        }
        statuses = dict.fromkeys(self.rule_ids, RuleStatus.NOT_APPLICABLE)
        if not self.files and self.cancelled:
            return dict.fromkeys(self.rule_ids, RuleStatus.NOT_EXECUTED)
        for file in self.files:
            for result in file.results:
                if (
                    precedence[result.status]
                    > precedence[statuses[result.rule_id]]
                ):
                    statuses[result.rule_id] = result.status
        return statuses


def _raise_walk_error(error):
    raise error


def _json_paths(root, cancelled):
    paths = []
    for directory, _, names in os.walk(root, onerror=_raise_walk_error):
        if cancelled():
            break
        relative_dir = Path(directory).relative_to(root)
        paths.extend(
            (relative_dir / name).as_posix()
            for name in names
            if name.lower().endswith(".json")
        )
    return sorted(paths)


def _file_stamp(path):
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


def _image_path(annotation):
    if isinstance(annotation.document, dict):
        value = annotation.document.get("imagePath")
        if isinstance(value, str) and value.strip():
            return value
    return None


def ambiguous_shape_ids(annotation):
    """Identify repeated stable shape IDs for safe issue navigation."""
    counts = Counter(
        value
        for _, shape in annotation.objects()
        if isinstance(value := shape.get(SHAPE_ID_FIELD), str) and value
    )
    return frozenset(value for value, count in counts.items() if count > 1)


class ScanSession:
    """Reuse completed per-file rule results for a single dataset root."""

    def __init__(self, root, *, cache_files=12_000, cache_issues=50_000):
        self.root = Path(root).absolute()
        self._cache = {}
        self._cache_file_limit = cache_files
        self._cache_issue_limit = cache_issues
        self._cached_issue_count = 0
        self._lock = Lock()

    def scan(
        self,
        engine: RuleEngine,
        *,
        stage="pre",
        on_progress=None,
        on_file=None,
        cancelled=lambda: False,
        limit=None,
        sample: ScanSample | None = None,
    ) -> ScanBatch:
        """Scan the dataset and publish only fully evaluated files."""
        if stage not in ("pre", "post"):
            raise ValueError(f"未知检查阶段：{stage}")
        if limit is not None and (
            type(limit) is not int or limit < 1 or sample is not None
        ):
            raise ValueError("试跑须指定单图快照或正整数样本数")
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("此数据集已有扫描正在运行")
        try:
            return self._scan(
                engine,
                stage,
                on_progress,
                on_file,
                cancelled,
                limit,
                sample,
            )
        finally:
            self._lock.release()

    def _scan(
        self, engine, stage, on_progress, on_file, cancelled, limit, sample
    ):
        started_at = datetime.now(timezone.utc)
        paths = (
            [sample.relative_path]
            if sample is not None
            else _json_paths(self.root, cancelled)[:limit]
        )
        if sample is None and limit is None and not cancelled():
            for path in self._cache.keys() - set(paths):
                self._evict(path)
        rules = engine.rules
        keys = tuple(rule.cache_key for rule in rules)
        files = []
        total = len(paths)
        # Until stamps are checked the remaining cached and cold files cannot
        # be distinguished, so mixed scans have no comparable estimate.
        start = monotonic() if sample is None and not self._cache else None
        if on_progress:
            on_progress(ScanProgress(0, total, rules_total=len(rules)))
        for relative_path in paths:
            if cancelled():
                break
            remaining = None
            if files and start is not None:
                remaining = (
                    (monotonic() - start) / len(files) * (total - len(files))
                )
            result = self._scan_file(
                relative_path,
                rules,
                keys,
                len(files),
                total,
                remaining,
                on_progress,
                cancelled,
                sample,
            )
            if result is None:
                break
            files.append(result)
            if on_file:
                on_file(result)
            if on_progress:
                on_progress(
                    ScanProgress(
                        len(files),
                        total,
                        relative_path,
                        len(rules),
                        len(rules),
                        remaining_seconds=(
                            0.0 if len(files) == total else remaining
                        ),
                    )
                )
        return ScanBatch(
            uuid4().hex,
            stage,
            self.root,
            started_at,
            engine.version,
            tuple(rule.id for rule in rules),
            tuple(files),
            total,
            cancelled() and (len(files) < total or not paths),
        )

    def _scan_file(
        self,
        relative_path,
        rules,
        keys,
        completed,
        total,
        remaining,
        on_progress,
        cancelled,
        sample=None,
    ):
        path = self.root / relative_path
        cached = {}
        stamp = None
        if sample is None:
            try:
                stamp = _file_stamp(path)
            except OSError:
                pass
            old_stamp, previous, image_path, ambiguous_ids, _ = (
                self._cache.get(
                    relative_path, (None, {}, None, frozenset(), 0)
                )
            )
            if stamp is not None and stamp == old_stamp:
                cached = previous
            if all(key in cached for key in keys):
                return FileResult(
                    relative_path,
                    tuple(cached[key] for key in keys),
                    image_path,
                    ambiguous_ids,
                )

        annotation = (
            sample.annotation if sample is not None else _load_annotation(path)
        )
        results = {}
        for index, (rule, key) in enumerate(zip(rules, keys)):
            if cancelled():
                return None
            if key in cached:
                results[key] = cached[key]
                continue
            if on_progress:
                on_progress(
                    ScanProgress(
                        completed,
                        total,
                        relative_path,
                        index,
                        len(rules),
                        rule.id,
                        rule.title,
                        remaining,
                    )
                )
            if cancelled():
                return None
            results[key] = rule.evaluate(annotation)

        image_path = _image_path(annotation)
        ambiguous_ids = (
            ambiguous_shape_ids(annotation)
            if any(result.issues for result in results.values())
            else frozenset()
        )
        file = FileResult(
            relative_path,
            tuple(results.values()),
            image_path,
            ambiguous_ids,
        )
        if sample is None:
            self._remember_file(
                path, stamp, results, annotation.source_error, file
            )
        return file

    def _remember_file(self, path, stamp, results, source_error, file):
        self._evict(file.relative_path)
        if (
            source_error is not None
            or len(self._cache) >= self._cache_file_limit
        ):
            return
        cached = {
            key: result
            for key, result in results.items()
            if result.status is not RuleStatus.ERROR
        }
        issue_count = sum(len(result.issues) for result in cached.values())
        if self._cached_issue_count + issue_count > self._cache_issue_limit:
            return
        try:
            unchanged = stamp is not None and stamp == _file_stamp(path)
        except OSError:
            unchanged = False
        if unchanged:
            self._cache[file.relative_path] = (
                stamp,
                cached,
                file.image_path,
                file.ambiguous_ids,
                issue_count,
            )
            self._cached_issue_count += issue_count

    def _evict(self, path):
        previous = self._cache.pop(path, None)
        if previous is not None:
            self._cached_issue_count -= previous[-1]
