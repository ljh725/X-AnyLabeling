"""Exercise the scanner, cached slices, and request cancellation."""

import json
from threading import Event

import pytest
from PyQt6 import QtCore, QtTest

from anylabeling.views.labeling.utils import dataset_scan as scan


def _shape(label, kind="rectangle", **extra):
    return {
        "label": label, "shape_type": kind, "points": [[1, 2], [9, 10]], **extra,
    }


def _fixture_request(tmp_path):
    output = tmp_path / "annotations"
    output.mkdir()
    (output / "first.json").write_text(
        json.dumps({"shapes": [
            _shape("rectangle", xanylabeling_shape_id="first-id", group_id=3, difficult=True),
            _shape("car", "circle", group_id=""),
        ]}), encoding="utf-8",
    )
    (output / "second.json").write_text(
        json.dumps({"shapes": [_shape("car", "point", group_id=0)]}),
        encoding="utf-8",
    )
    (output / "broken.json").write_text("{bad", encoding="utf-8")
    return scan.ScanRequest(
        9, tuple(str(tmp_path / f"{name}.jpg") for name in ("first", "missing", "second", "broken")),
        str(output), ("rectangle", "point"),
    )


def test_scanner_and_cached_slice(tmp_path):
    request = _fixture_request(tmp_path)
    progress = []
    snapshot = scan.scan_dataset(request, Event(), lambda *args: progress.append(args))
    assert snapshot.incomplete and snapshot.error_count == 1
    assert progress[-1] == (9, 4, 4, 1)
    first, missing, second, broken = snapshot.records
    assert first.has_json and first.total_shapes == 2
    assert first.label_counts == {"rectangle": 1, "car": 1}
    assert first.valid_group_ids == {"3"}
    assert first.difficult_count == 1
    assert not missing.has_json and missing.total_shapes == 0 and missing.error is None
    assert second.valid_group_ids == {"0"}
    assert broken.has_json and broken.error
    with pytest.raises(TypeError):
        first.label_counts["car"] = 0

    shape = first.shapes[0]
    assert shape.shape_id == "first-id"
    assert shape.shape_index == 0 and shape.image_index_1based == 1
    assert shape.points_bbox == (1, 2, 9, 10)
    assert shape.points_signature == scan.compute_points_signature(
        [QtCore.QPointF(1, 2), QtCore.QPointF(9, 10)]
    )
    assert shape.points_signature != scan.compute_points_signature([[1, 2], [9, 11]])

    selected = scan.aggregate_range(snapshot, 2, 3)
    assert selected.images == (missing, second)
    assert selected.objects == second.shapes
    assert selected.shape_types == ("rectangle", "point")
    assert selected.label_rows == (("car", (0, 1)),)
    assert selected.shape_totals == (0, 1)
    full = scan.aggregate_range(snapshot)
    assert full.observed_shape_types == ("rectangle", "point", "circle")
    assert full.shape_totals == (1, 1, 1)


def test_missing_and_bad_files_both_advance_progress(tmp_path, monkeypatch):
    request = _fixture_request(tmp_path)
    clock = iter((0, 0.09, 0.18, 0.27, 0.36))
    monkeypatch.setattr(scan, "monotonic", lambda: next(clock))
    progress = []
    scan.scan_dataset(request, Event(), lambda *args: progress.append(args))
    assert progress == [(9, 1, 4, 0), (9, 2, 4, 0), (9, 3, 4, 0), (9, 4, 4, 1)]


def test_cancels_inside_long_shapes_array(tmp_path, monkeypatch):
    image = tmp_path / "image.jpg"
    image.with_suffix(".json").write_text(
        json.dumps({"shapes": [_shape("car")] * 1000}), encoding="utf-8",
    )
    cancel = Event()
    read = []
    parse = scan._shape_record

    def parse_shape(*args):
        read.append(args[-1])
        if len(read) == 3:
            cancel.set()
        return parse(*args)

    monkeypatch.setattr(scan, "_shape_record", parse_shape)
    request = scan.ScanRequest(1, (str(image),), None, ("rectangle",))
    assert scan.scan_dataset(request, cancel, lambda *_: pytest.fail("partial result")) is None
    assert len(read) == 256


def test_replaced_request_cannot_publish_stale_snapshot(qt_application, monkeypatch):
    first_started = Event()
    first_release = Event()

    def read(request, cancelled, progress):
        if request.request_id == 1:
            first_started.set()
            first_release.wait(5)
        progress(request.request_id, request.request_id, 2, 0)
        return scan.DatasetScanSnapshot(request, (), 0)

    monkeypatch.setattr(scan, "scan_dataset", read)
    controller = scan.ScanController()
    completed = QtTest.QSignalSpy(controller.completed)
    progress = QtTest.QSignalSpy(controller.progress)
    try:
        controller.start(scan.ScanRequest(1, (), None, ()))
        assert first_started.wait(2)
        controller.start(scan.ScanRequest(2, (), None, ()))
        first_release.set()
        assert completed.wait(2000)
        deadline = QtCore.QDeadlineTimer(2000)
        while scan._live_threads and not deadline.hasExpired():
            qt_application.processEvents()
            QtTest.QTest.qWait(1)
        assert not scan._live_threads
        assert [args[0].request.request_id for args in completed] == [2]
        assert list(progress) == [[2, 2, 0]]
    finally:
        first_release.set()
        controller.cancel()
