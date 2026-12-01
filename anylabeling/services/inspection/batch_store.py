"""Persist completed and stopped Inspector scans in the local project history."""

import json
import sqlite3
import zlib
from collections import Counter
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from .engine import RuleResult, RuleStatus
from .rules import BranchEvidence, Issue, ShapeReference
from .scan import FileResult

_SCHEMA_VERSION = 1
_SCHEMA = (
    """
CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY, started_at TEXT NOT NULL, record TEXT NOT NULL
)""",
    """
CREATE TABLE IF NOT EXISTS files (
    batch_id TEXT NOT NULL REFERENCES batches(id),
    path TEXT NOT NULL, result BLOB NOT NULL,
    PRIMARY KEY (batch_id, path)
)""",
    "CREATE INDEX IF NOT EXISTS batch_order ON batches(started_at DESC, id DESC)",
)


def rule_coverage(batch):
    """Summarize file-level rule statuses and reasons by rule ID."""
    summaries = {rule_id: (Counter(), Counter()) for rule_id in batch.rule_ids}
    skipped = {
        RuleStatus.NOT_EXECUTED,
        RuleStatus.NOT_APPLICABLE,
        RuleStatus.ERROR,
    }
    for file in batch.files:
        for result in file.results:
            counts, reasons = summaries[result.rule_id]
            counts[result.status] += 1
            if result.status in skipped and result.reason:
                reasons[result.status, result.reason] += 1
    return summaries


@dataclass(frozen=True)
class BatchRecord:
    """List batch scope and counts without reading all findings."""

    batch_id: str
    stage: str
    dataset_root: str
    started_at: str
    rule_set_version: int
    rule_titles: dict
    rule_statuses: dict
    coverage_data: dict
    rule_signature: str
    files_completed: int
    files_total: int
    cancelled: bool
    issue_count: int

    @classmethod
    def from_scan(cls, batch, rules):
        """Capture the scan and the effective configuration used for it."""
        keys = json.dumps([rule.cache_key for rule in rules]).encode("utf-8")
        coverage = {
            rule_id: [
                dict(counts),
                [
                    [status, reason, count]
                    for (status, reason), count in reasons.items()
                ],
            ]
            for rule_id, (counts, reasons) in rule_coverage(batch).items()
        }
        return cls(
            batch.batch_id,
            batch.stage,
            str(batch.dataset_root),
            batch.started_at.isoformat(),
            batch.rule_set_version,
            {rule.id: rule.title for rule in rules},
            batch.rule_statuses,
            coverage,
            sha256(keys).hexdigest(),
            len(batch.files),
            batch.files_total,
            batch.cancelled,
            sum(
                len(result.issues)
                for file in batch.files
                for result in file.results
            ),
        )

    @property
    def coverage(self):
        """Restore per-rule file counts and reasons for the rule panel."""
        return {
            rule_id: (
                Counter(
                    {
                        RuleStatus(status): count
                        for status, count in counts.items()
                    }
                ),
                Counter(
                    {
                        (RuleStatus(status), reason): count
                        for status, reason, count in reasons
                    }
                ),
            )
            for rule_id, (counts, reasons) in self.coverage_data.items()
        }

    def comparison_baseline(self, records):
        """Find the most recent completed, comparable before-editing batch."""
        if self.stage != "post" or self.cancelled:
            return None
        return next(
            (
                record
                for record in records
                if record.stage == "pre"
                and not record.cancelled
                and record.started_at <= self.started_at
                and record.rule_signature == self.rule_signature
            ),
            None,
        )


def _file_payload(file):
    data = (
        file.image_path,
        sorted(file.ambiguous_ids),
        [asdict(result) for result in file.results if result.issues],
    )
    return zlib.compress(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def _read_issue(data):
    for name in ("related_shapes", "suggested_owners"):
        data[name] = tuple(ShapeReference(**shape) for shape in data[name])
    branches = data["branches"]
    for branch in branches:
        for name in ("metrics", "thresholds"):
            branch[name] = tuple(map(tuple, branch[name]))
    data["branches"] = tuple(BranchEvidence(**branch) for branch in branches)
    return Issue(**data)


def _read_file(path, payload):
    image, ambiguous, results = json.loads(zlib.decompress(payload))
    for result in results:
        result["status"] = RuleStatus(result["status"])
        result["issues"] = tuple(map(_read_issue, result["issues"]))
    return FileResult(
        path,
        tuple(RuleResult(**result) for result in results),
        image,
        frozenset(ambiguous),
    )


class BatchStore:
    """Store annotated findings and an independently readable batch index."""

    def __init__(self, path, *, retention_batches=100):
        if type(retention_batches) is not int or retention_batches < 1:
            raise ValueError("retention_batches must be a positive integer")
        self.path = Path(path).absolute()
        self.retention_batches = retention_batches

    @staticmethod
    def _version(db):
        (version,) = db.execute("PRAGMA user_version").fetchone()
        if version not in (0, _SCHEMA_VERSION):
            raise ValueError(f"Unsupported Inspector history schema {version}")
        return version

    def _reader(self):
        return sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)

    @staticmethod
    def _records(db):
        return [
            BatchRecord(**json.loads(row[0]))
            for row in db.execute(
                "SELECT record FROM batches ORDER BY started_at DESC, id DESC"
            )
        ]

    def _retain_recent(self, db):
        records = self._records(db)
        recent = records[: self.retention_batches]
        keep = {record.batch_id for record in recent}
        latest_pre = next(
            (
                record
                for record in records
                if record.stage == "pre" and not record.cancelled
            ),
            None,
        )
        if latest_pre is not None:
            keep.add(latest_pre.batch_id)
        # Retain the same reference batch used by the history comparison.
        for record in recent:
            baseline = record.comparison_baseline(records)
            if baseline is not None:
                keep.add(baseline.batch_id)
        expired = [
            (record.batch_id,)
            for record in records
            if record.batch_id not in keep
        ]
        db.executemany("DELETE FROM files WHERE batch_id = ?", expired)
        db.executemany("DELETE FROM batches WHERE id = ?", expired)
        return [record for record in records if record.batch_id in keep]

    def save(self, batch, record):
        """Commit findings and the corresponding batch summary together."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if self._version(db) == 0:
                    for statement in _SCHEMA:
                        db.execute(statement)
                    db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
                db.execute(
                    "INSERT INTO batches VALUES (?, ?, ?)",
                    (
                        record.batch_id,
                        record.started_at,
                        json.dumps(asdict(record), ensure_ascii=False),
                    ),
                )
                db.executemany(
                    "INSERT INTO files VALUES (?, ?, ?)",
                    (
                        (
                            record.batch_id,
                            file.relative_path,
                            _file_payload(file),
                        )
                        for file in batch.files
                        if any(result.issues for result in file.results)
                    ),
                )
                return self._retain_recent(db)

    def records(self):
        """Return the latest batch first, without loading its files."""
        if not self.path.is_file():
            return []
        with closing(self._reader()) as db:
            self._version(db)
            return self._records(db)

    def load_findings(self, record):
        """Restore files with findings for the selected batch."""
        with closing(self._reader()) as db:
            self._version(db)
            files = tuple(
                _read_file(*row)
                for row in db.execute(
                    "SELECT path, result FROM files WHERE batch_id = ? ORDER BY path",
                    (record.batch_id,),
                )
            )
        if (
            sum(
                len(result.issues) for file in files for result in file.results
            )
            != record.issue_count
        ):
            raise ValueError("Incomplete Inspector batch")
        return files
