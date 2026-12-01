import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from anylabeling.services.inspection.batch_store import BatchRecord, BatchStore
from anylabeling.services.inspection.engine import RuleEngine
from anylabeling.services.inspection.scan import ScanSession


def build_batches(tmp_path):
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    (dataset / "problem.json").write_text("{bad", encoding="utf-8")
    engine = RuleEngine(settings={"json_structure": {}})
    batch = ScanSession(dataset).scan(engine)
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    for index in range(4):
        current = replace(
            batch,
            batch_id=f"batch-{index}",
            started_at=start + timedelta(days=index),
            stage="pre" if index < 2 else "post",
            cancelled=index == 0,
        )
        yield current, BatchRecord.from_scan(current, engine.rules)


def test_retention_keeps_an_earlier_comparable_baseline_and_removes_its_other_rows(tmp_path):
    path = tmp_path / "history.sqlite"
    store = BatchStore(path, retention_batches=2)
    for batch, record in build_batches(tmp_path):
        store.save(batch, record)
    records = store.records()
    assert [record.batch_id for record in records] == ["batch-3", "batch-2", "batch-1"]
    for record in records:
        assert len(store.load_findings(record)) == 1
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT batch_id FROM files ORDER BY batch_id").fetchall() == [
            ("batch-1",), ("batch-2",), ("batch-3",),
        ]


def test_old_store_is_readable_and_gets_version_on_next_atomic_save(tmp_path):
    path = tmp_path / "history.sqlite"
    store = BatchStore(path)
    batches = list(build_batches(tmp_path))
    store.save(*batches[0])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        db.execute("PRAGMA user_version = 0")
    assert [record.batch_id for record in store.records()] == ["batch-0"]
    store.save(*batches[1])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
    assert [record.batch_id for record in store.records()] == ["batch-1", "batch-0"]


def test_future_schema_is_rejected_without_rewriting_saved_history(tmp_path):
    path = tmp_path / "history.sqlite"
    store = BatchStore(path)
    batches = list(build_batches(tmp_path))
    store.save(*batches[0])
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA user_version = 42")
    with pytest.raises(ValueError, match="42"):
        store.records()
    with pytest.raises(ValueError, match="42"):
        store.save(*batches[1])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (42,)
        assert db.execute("SELECT id FROM batches").fetchall() == [("batch-0",)]
