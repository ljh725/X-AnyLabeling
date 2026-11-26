import json
import os
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QTimer, Qt

from anylabeling.services.inspection import scan as scan_module
from anylabeling.services.inspection.engine import Annotation, RuleEngine, RuleStatus
from anylabeling.services.inspection.scan import ScanSession
from anylabeling.services.inspection.scan_worker import ScanWorker


def payload(size=1):
    return json.dumps({
        "imageWidth": 100,
        "imageHeight": 50,
        "shapes": [{"label": "student", "shape_type": "rectangle",
                    "points": [[0, 0], [100, 50]]}] * size,
    })


def write(root, relative_path, content):
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def count_parses(monkeypatch):
    actual = Annotation.from_json
    calls = []

    def parse(text):
        calls.append(threading.get_ident())
        return actual(text)

    monkeypatch.setattr(Annotation, "from_json", staticmethod(parse))
    return calls


def test_stopping_mid_file_resumes_only_unfinished_files(tmp_path, monkeypatch):
    write(tmp_path, "a/same.json", payload())
    write(tmp_path, "b/same.json", payload())
    write(tmp_path, "c.json", payload())
    parsed = count_parses(monkeypatch)
    engine = RuleEngine()
    session = ScanSession(tmp_path)
    stop = threading.Event()
    progress = []

    def update(event):
        progress.append(event)
        if event.relative_path == "b/same.json" and event.rules_completed == 1:
            stop.set()

    first = session.scan(engine, on_progress=update, cancelled=stop.is_set)
    assert first.cancelled
    assert [item.relative_path for item in first.files] == ["a/same.json"]
    assert progress[-1].files_completed == 1
    assert progress[-1].files_total == first.files_total == 3
    assert any(event.rule_title for event in progress)
    before_resume = len(parsed)
    assert 2 <= before_resume <= 3
    assert set(session._cache) == {"a/same.json"}

    second = session.scan(engine, stage="post")
    assert not second.cancelled
    assert [item.relative_path for item in second.files] == [
        "a/same.json", "b/same.json", "c.json",
    ]
    assert len(parsed) == before_resume + 2
    assert second.batch_id != first.batch_id
    assert second.stage == "post"
    assert second.status_counts[RuleStatus.PASS] == 18
    assert second.checked_count == 18


def test_cache_keys_include_file_size_mtime_and_effective_rule_parameters(tmp_path, monkeypatch):
    from anylabeling.services.inspection import engine as rules

    source = write(tmp_path, "data.json", payload())
    parsed = count_parses(monkeypatch)
    checked = []
    actual = rules.CHECKS["json_structure"]

    def structure(*args):
        checked.append(True)
        return actual(*args)

    monkeypatch.setitem(rules.CHECKS, "json_structure", structure)
    session = ScanSession(tmp_path)
    engine = RuleEngine(settings={"json_structure": {}, "bbox_geometry_valid": {}})
    assert session.scan(engine).status_counts[RuleStatus.PASS] == 2
    assert session.scan(engine).status_counts[RuleStatus.PASS] == 2
    assert len(parsed) == len(checked) == 1

    changed = RuleEngine(settings={"json_structure": {},
                                   "bbox_geometry_valid": {"min_area": 6000}})
    assert session.scan(changed).status_counts[RuleStatus.HIT] == 1
    assert len(parsed) == 2
    assert len(checked) == 1

    stat = source.stat()
    source.write_text(payload() + "\n", encoding="utf-8")
    os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    session.scan(changed)
    assert len(parsed) == 3
    stat = source.stat()
    os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    session.scan(changed)
    assert len(parsed) == 4


def test_bad_json_preserves_other_files_and_coverage_statuses(tmp_path):
    write(tmp_path, "good.json", payload())
    write(tmp_path, "bad.JSON", "{bad")
    write(tmp_path, "skip.txt", payload())
    batch = ScanSession(tmp_path).scan(RuleEngine())
    assert [file.relative_path for file in batch.files] == ["bad.JSON", "good.json"]
    assert batch.status_counts[RuleStatus.PASS] == 6
    assert batch.status_counts[RuleStatus.HIT] == 1
    assert batch.checked_count == 7
    assert batch.rule_statuses["json_structure"] is RuleStatus.HIT
    assert batch.rule_statuses["points_count"] is RuleStatus.PASS
    assert all(
        result.status is RuleStatus.NOT_EXECUTED
        for result in batch.files[0].results
        if result.rule_id != "json_structure"
    )


def test_older_files_and_cache_hits_do_not_issue_separate_stat(tmp_path, monkeypatch):
    older = write(tmp_path, "sub/older.json", payload())
    now = time.time_ns()
    os.utime(older, ns=(now, now - 30_000_000_000))
    recent = write(tmp_path, "recent.JSON", payload())
    calls = []
    actual = scan_module._file_stamp

    def probe(path):
        calls.append(path)
        return actual(path)

    monkeypatch.setattr(scan_module, "_file_stamp", probe)
    # Align the scan clock with the mtime written above.
    monkeypatch.setattr(scan_module, "time_ns", lambda: now)
    session = ScanSession(tmp_path)
    engine = RuleEngine()
    first = session.scan(engine)
    assert [file.relative_path for file in first.files] == ["recent.JSON", "sub/older.json"]
    assert calls == [recent]
    calls.clear()
    assert session.scan(engine).files == first.files
    assert not calls


def test_recent_file_changed_during_read_is_not_cached(tmp_path, monkeypatch):
    path = write(tmp_path, "recent.json", payload())
    now = time.time_ns()
    os.utime(path, ns=(now, now))
    monkeypatch.setattr(scan_module, "time_ns", lambda: now)
    actual = scan_module._load_annotation
    reads = []

    def read(file):
        data = actual(file)
        if not reads:
            file.write_text("{bad", encoding="utf-8")
            os.utime(file, ns=(now, now + 1_000_000_000))
        reads.append(file)
        return data

    monkeypatch.setattr(scan_module, "_load_annotation", read)
    session = ScanSession(tmp_path)
    engine = RuleEngine()
    assert session.scan(engine).rule_statuses["json_structure"] is RuleStatus.PASS
    assert session.scan(engine).rule_statuses["json_structure"] is RuleStatus.HIT
    assert reads == [path, path]


def test_reads_are_parallel_and_bounded_but_files_publish_in_path_order(tmp_path, monkeypatch):
    for index in range(40):
        write(tmp_path, f"{index:02}.json", payload())
    actual = scan_module._load_annotation
    following_read = threading.Event()
    lock = threading.Lock()
    reads = []
    first_output_read_count = []
    published = []

    def read(path):
        with lock:
            reads.append(path.name)
        if path.name == "00.json":
            assert following_read.wait(2), "No subsequent read while first read was pending"
        else:
            following_read.set()
        return actual(path)

    def on_file(file):
        if not published:
            with lock:
                first_output_read_count.append(len(reads))
        published.append(file.relative_path)

    monkeypatch.setattr(scan_module, "_load_annotation", read)
    result = ScanSession(tmp_path).scan(RuleEngine(), on_file=on_file)
    assert published == [f"{index:02}.json" for index in range(40)]
    assert len(result.files) == len(reads) == 40
    assert 2 <= first_output_read_count[0] <= 16


def test_eta_is_hidden_on_rescans_with_reusable_cached_files(tmp_path):
    write(tmp_path, "a.json", payload())
    changed = write(tmp_path, "b.json", payload())
    write(tmp_path, "c.json", payload())
    session = ScanSession(tmp_path)
    engine = RuleEngine()
    cold = []
    session.scan(engine, on_progress=cold.append)
    assert any(
        0 < event.files_completed < event.files_total
        and event.remaining_seconds is not None
        for event in cold
    )
    changed.write_text(payload(2), encoding="utf-8")
    warm = []
    session.scan(engine, on_progress=warm.append)
    assert all(
        event.remaining_seconds is None
        for event in warm if event.files_completed < event.files_total
    )
    assert warm[-1].remaining_seconds == 0


def test_cache_limits_files_and_issue_evidence_without_truncating_scan(
    tmp_path, monkeypatch,
):
    write(tmp_path, "a.json", payload(2))
    write(tmp_path, "b.json", payload(2))
    write(tmp_path, "c.json", payload(4))
    parsed = count_parses(monkeypatch)
    engine = RuleEngine(settings={"duplicate_boxes": {}})
    limited = ScanSession(tmp_path, cache_files=10, cache_issues=1)
    first = limited.scan(engine)
    assert sum(len(row.issues) for file in first.files for row in file.results) == 8
    assert len(limited._cache) == 1
    assert len(parsed) == 3
    assert limited.scan(engine).files == first.files
    assert len(parsed) == 5

    limited = ScanSession(tmp_path, cache_files=1, cache_issues=100)
    assert limited.scan(engine).files == first.files
    assert len(limited._cache) == 1
    assert limited.scan(engine).files == first.files
    assert len(parsed) == 10


def run_worker(worker, timeout_ms=300_000, heartbeat=None):
    loop = QEventLoop()
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    batches = []
    errors = []
    worker.completed.connect(batches.append)
    worker.failed.connect(errors.append)
    worker.finished.connect(loop.quit)
    if heartbeat is not None:
        heartbeat.start(15)
    deadline.start(timeout_ms)
    worker.start()
    loop.exec()
    completed_in_time = deadline.isActive()
    deadline.stop()
    if heartbeat is not None:
        heartbeat.stop()
    worker.stop()
    assert worker.wait(10_000)
    assert completed_in_time
    assert not errors
    assert len(batches) == 1
    return batches[0]


def test_worker_emits_progress_and_honors_stop(tmp_path, monkeypatch):
    write(tmp_path, "a.json", payload())
    write(tmp_path, "b.json", payload())
    parsed = count_parses(monkeypatch)
    worker = ScanWorker(ScanSession(tmp_path), RuleEngine())
    events = []
    worker.progress.connect(events.append)
    # Direct connection makes the stop request deterministic at the file boundary.
    worker.file_completed.connect(lambda *_: worker.stop(), Qt.ConnectionType.DirectConnection)
    batch = run_worker(worker, timeout_ms=10_000)
    assert batch.cancelled
    assert len(batch.files) == 1
    assert 1 <= len(parsed) <= 2
    assert all(thread != threading.get_ident() for thread in parsed)
    assert any(event.rule_title for event in events)
    assert events[-1].files_completed == 1


def test_9395_files_scan_cache_and_qt_heartbeat(isolated_user_configuration, monkeypatch):
    root = Path(isolated_user_configuration) / "dataset"
    root.mkdir()
    # Keep the same annotation density with distinct boxes.
    annotation = json.loads(payload(12))
    for index, shape in enumerate(annotation["shapes"]):
        x, y = (index % 4) * 25, (index // 4) * 15
        shape["points"] = [[x, y], [x + 20, y + 12]]
    data = json.dumps(annotation)
    for index in range(9395):
        (root / f"{index:05}.json").write_text(data, encoding="utf-8")
    session = ScanSession(root)
    engine = RuleEngine()
    parsed = count_parses(monkeypatch)
    beats = []
    heartbeat = QTimer()
    heartbeat.timeout.connect(lambda: beats.append(time.perf_counter()))

    start = time.perf_counter()
    first = run_worker(ScanWorker(session, engine), heartbeat=heartbeat)
    first_time = time.perf_counter() - start
    assert len(first.files) == len(parsed) == 9395
    assert len(beats) >= 2
    max_gap = max(b - a for a, b in zip([start] + beats, beats + [start + first_time]))
    assert first_time <= 300
    assert max_gap <= 0.2

    start = time.perf_counter()
    second = run_worker(ScanWorker(session, engine), timeout_ms=30_000)
    cached_time = time.perf_counter() - start
    assert cached_time <= 30
    assert first.files == second.files
    assert len(parsed) == 9395
    print(f"9395 files: cold={first_time:.3f}s cached={cached_time:.3f}s "
          f"max heartbeat={max_gap * 1000:.1f}ms")
