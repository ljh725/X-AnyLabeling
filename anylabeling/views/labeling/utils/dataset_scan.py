"""Read annotation files into a cancellable, immutable dataset snapshot."""

import hashlib
import json
import os
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass
from threading import Event
from time import monotonic
from types import MappingProxyType
from typing import Mapping

from PyQt6 import QtCore

from ..image_shape_stats import group_key
from .shape import rectangle_from_diagonal
from .staged_annotation_loading import annotation_path


@dataclass(frozen=True, slots=True)
class ScanRequest:
    """Freeze the file list and annotation location before starting a scan."""

    request_id: int
    image_files: tuple[str, ...]
    output_dir: str | None
    supported_shapes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ShapeScanRecord:
    """One object with its source index and geometry fingerprint."""

    image_index_1based: int
    image_path: str
    display_filename: str
    shape_index: int
    shape_id: str | None
    label: str
    shape_type: str
    group_id: str | None
    difficult: bool
    score: float | None
    description: str
    flags_str: str
    kie_linking_str: str
    points_str: str
    points_bbox: tuple[float, float, float, float] | None
    points_signature: bytes


@dataclass(frozen=True, slots=True)
class ImageScanRecord:
    """Image counts and source objects, including an annotation read error."""

    index_1based: int
    image_path: str
    display_filename: str
    has_json: bool
    error: str | None
    total_shapes: int
    unique_labels: frozenset[str]
    unique_shape_types: frozenset[str]
    valid_group_ids: frozenset[str]
    difficult_count: int
    label_counts: Mapping[str, int]
    shape_type_counts: Mapping[str, int]
    shapes: tuple[ShapeScanRecord, ...]


@dataclass(frozen=True, slots=True)
class DatasetScanSnapshot:
    """Result of a completed pass over the full request."""

    request: ScanRequest
    records: tuple[ImageScanRecord, ...]
    error_count: int

    @property
    def incomplete(self):
        """Return whether any annotation file failed validation or reading."""
        return self.error_count > 0

    def with_replaced_image(self, record):
        """Return an updated snapshot sharing all other image records."""
        index = record.index_1based - 1
        if not 0 <= index < len(self.records):
            raise ValueError("Image index is outside the scan snapshot")
        old = self.records[index]
        if old.image_path != record.image_path:
            raise ValueError(
                "Replacement image path must match the scan snapshot"
            )
        records = (*self.records[:index], record, *self.records[index + 1 :])
        errors = (
            self.error_count
            - (old.error is not None)
            + (record.error is not None)
        )
        return DatasetScanSnapshot(self.request, records, errors)


@dataclass(frozen=True, slots=True)
class ShapeMatchResult:
    """Matched canvas objects in request order and the number left unmatched."""

    matched_shapes: tuple[object, ...]
    missing_count: int


def image_path_key(path):
    """Normalize a path for same-image comparisons in the overview."""
    return os.path.normcase(os.path.abspath(path))


@dataclass(frozen=True, slots=True)
class DatasetScanSlice:
    """Three aligned views of an inclusive one-based range."""

    images: tuple[ImageScanRecord, ...]
    objects: tuple[ShapeScanRecord, ...]
    labels: tuple[str, ...]
    shape_types: tuple[str, ...]
    observed_shape_types: tuple[str, ...]
    label_rows: tuple[tuple[str, tuple[int, ...]], ...]
    shape_totals: tuple[int, ...]


def aggregate_range(snapshot, start_index=1, end_index=None):
    """Aggregate a range from memory, reusing its immutable source records."""
    images = snapshot.records[max(0, start_index - 1) : end_index]
    objects = []
    by_label = defaultdict(Counter)
    by_type = Counter()
    for image in images:
        objects.extend(image.shapes)
        by_type.update(image.shape_type_counts)
    for shape in objects:
        by_label[shape.label][shape.shape_type] += 1
    labels = tuple(sorted(by_label, key=lambda name: (name.casefold(), name)))
    shape_types = tuple(
        dict.fromkeys((*snapshot.request.supported_shapes, *sorted(by_type)))
    )
    return DatasetScanSlice(
        images=images,
        objects=tuple(objects),
        labels=labels,
        shape_types=shape_types,
        observed_shape_types=tuple(
            kind for kind in shape_types if kind in by_type
        ),
        label_rows=tuple(
            (label, tuple(by_label[label][kind] for kind in shape_types))
            for label in labels
        ),
        shape_totals=tuple(by_type[kind] for kind in shape_types),
    )


def _point_coordinates(points):
    return tuple(
        (
            (float(point.x()), float(point.y()))
            if hasattr(point, "x")
            else (float(point[0]), float(point[1]))
        )
        for point in points
    )


def _signature(coordinates):
    digest = hashlib.blake2b(digest_size=16)
    for x, y in coordinates:
        digest.update(struct.pack("<dd", x or 0.0, y or 0.0))
    return digest.digest()


def compute_points_signature(points):
    """Return the same point signature for JSON pairs and canvas points."""
    return _signature(_point_coordinates(points))


def _shape_kind(shape):
    return shape.label, shape.shape_type


def _match_coordinates(points, shape_type):
    coordinates = _point_coordinates(points)
    if shape_type == "rectangle" and len(coordinates) == 2:
        # LabelFile expands legacy diagonal rectangles before they reach Canvas.
        return tuple(map(tuple, rectangle_from_diagonal(coordinates)))
    return coordinates


def _record_coordinates(record):
    try:
        return _match_coordinates(
            json.loads(record.points_str), record.shape_type
        )
    except (ValueError, TypeError, IndexError):
        return ()


def _near_coordinates(first, second):
    return len(first) == len(second) and all(
        abs(ax - bx) <= 0.01 and abs(ay - by) <= 0.01
        for (ax, ay), (bx, by) in zip(first, second)
    )


def _matches_verified_points(shape, record):
    signature = compute_points_signature(shape.points)
    if signature == record.points_signature:
        return True
    if shape.shape_type == "rectangle" and len(shape.points) == 4:
        return _signature(_record_coordinates(record)) == signature
    return False


def match_shapes_in_canvas(records, canvas_shapes):
    """Match by persistent ID, verified index, or unambiguous geometry."""
    records = tuple(records)
    shapes = tuple(canvas_shapes)
    matched = {}
    used = set()
    by_id = defaultdict(list)
    for shape in shapes:
        shape_id = getattr(shape, "xanylabeling_shape_id", None)
        if shape_id:
            by_id[shape_id].append(shape)

    # Reserve all explicit identities before id-less records can claim objects.
    for row, record in enumerate(records):
        if record.shape_id:
            shape = next(
                (
                    shape
                    for shape in by_id.get(record.shape_id, ())
                    if id(shape) not in used
                ),
                None,
            )
            if shape is not None:
                matched[row] = shape
                used.add(id(shape))

    for row, record in enumerate(records):
        if record.shape_id or not 0 <= record.shape_index < len(shapes):
            continue
        shape = shapes[record.shape_index]
        if (
            id(shape) not in used
            and _shape_kind(shape) == _shape_kind(record)
            and _matches_verified_points(shape, record)
        ):
            matched[row] = shape
            used.add(id(shape))

    unresolved = [
        (row, record)
        for row, record in enumerate(records)
        if row not in matched and not record.shape_id
    ]
    _match_remaining_geometry(unresolved, shapes, matched, used)
    return ShapeMatchResult(
        tuple(matched[row] for row in range(len(records)) if row in matched),
        len(records) - len(matched),
    )


def _match_remaining_geometry(unresolved, shapes, matched, used):
    if not unresolved:
        return
    pending = []
    duplicate_indices = defaultdict(set)
    for row, record in unresolved:
        coordinates = _record_coordinates(record)
        if coordinates:
            key = (_shape_kind(record), coordinates)
            pending.append((row, key))
            duplicate_indices[key].add(record.shape_index)

    requested = {kind for _, (kind, _) in pending}
    candidates_by_kind = defaultdict(list)
    for shape in shapes:
        kind = _shape_kind(shape)
        if id(shape) not in used and kind in requested:
            points = _match_coordinates(shape.points, shape.shape_type)
            candidates_by_kind[kind].append((shape, points))

    for row, key in pending:
        kind, points = key
        candidates = [
            (shape, coordinates)
            for shape, coordinates in candidates_by_kind[kind]
            if id(shape) not in used and _near_coordinates(points, coordinates)
        ]
        # A batch can consume exact duplicates, but a single ambiguous request
        # or multiple slightly different candidates cannot identify a target.
        if len(candidates) > 1 and (
            len(duplicate_indices[key]) < len(candidates)
            or any(coords != candidates[0][1] for _, coords in candidates[1:])
        ):
            continue
        if candidates:
            shape = candidates[0][0]
            matched[row] = shape
            used.add(id(shape))


def _shape_record(raw, index, path, filename, shape_index):
    label, shape_type = raw["label"], raw["shape_type"]
    if not isinstance(label, str) or not isinstance(shape_type, str):
        raise ValueError("Label and shape type must be strings")
    shape_id = raw.get("xanylabeling_shape_id")
    score = raw.get("score")
    points = raw.get("points", [])
    coordinates = _point_coordinates(points)
    bbox = None
    if coordinates:
        xs, ys = zip(*coordinates)
        bbox = (min(xs), min(ys), max(xs), max(ys))
    return ShapeScanRecord(
        index,
        path,
        filename,
        shape_index,
        str(shape_id) if shape_id else None,
        label,
        shape_type,
        group_key(raw.get("group_id")),
        bool(raw.get("difficult")),
        float(score) if score is not None else None,
        str(raw.get("description") or ""),
        str(raw.get("flags", {})),
        str(raw.get("kie_linking", [])),
        str(points),
        bbox,
        _signature(coordinates),
    )


def _scan_image(index, image_path, output_dir, cancelled):
    filename = os.path.basename(image_path)
    shapes = []
    error = None
    has_json = True
    path = annotation_path(image_path, output_dir)
    try:
        with open(path, encoding="utf-8-sig") as stream:
            data = json.load(stream)
        raw_shapes = data.get("shapes", [])
        if not isinstance(raw_shapes, list):
            raise ValueError("Expected a list of shapes")
        for offset, raw in enumerate(raw_shapes):
            if offset % 256 == 0 and cancelled.is_set():
                return None
            shapes.append(
                _shape_record(raw, index, image_path, filename, offset)
            )
    except FileNotFoundError:
        has_json = False
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
    ) as exc:
        error = f"{path}: {exc}"
        shapes.clear()

    labels = Counter(shape.label for shape in shapes)
    kinds = Counter(shape.shape_type for shape in shapes)
    return ImageScanRecord(
        index,
        image_path,
        filename,
        has_json,
        error,
        len(shapes),
        frozenset(labels),
        frozenset(kinds),
        frozenset(
            shape.group_id for shape in shapes if shape.group_id is not None
        ),
        sum(shape.difficult for shape in shapes),
        MappingProxyType(labels),
        MappingProxyType(kinds),
        tuple(shapes),
    )


def scan_single_image_record(image_path, output_dir=None, *, index_1based=1):
    """Read the current annotation for one image using the full scan rules."""
    return _scan_image(index_1based, image_path, output_dir, Event())


def scan_dataset(request, cancelled, progress):
    """Scan files read-only and return None if the request is cancelled."""
    start = monotonic()
    records = []
    errors = 0
    total = len(request.image_files)
    for index, path in enumerate(request.image_files, 1):
        if cancelled.is_set():
            return None
        record = _scan_image(index, path, request.output_dir, cancelled)
        if record is None or cancelled.is_set():
            return None
        records.append(record)
        errors += record.error is not None
        now = monotonic()
        if index == total or now - start >= 0.08:
            progress(request.request_id, index, total, errors)
            start = now
    if cancelled.is_set():
        return None
    return DatasetScanSnapshot(request, tuple(records), errors)


class _ScanThread(QtCore.QThread):
    progress = QtCore.pyqtSignal(int, int, int, int)
    result = QtCore.pyqtSignal(object)

    def __init__(self, request):
        super().__init__()
        self.request = request
        self.cancelled = Event()

    def run(self):
        result = scan_dataset(self.request, self.cancelled, self.progress.emit)
        if result is not None:
            self.result.emit(result)


# Closing an overview can leave a read in flight. The application owns these
# threads until finished, independent of the controller or window lifetime.
_live_threads = set()


def _join_scans_at_exit():
    for thread in tuple(_live_threads):
        thread.cancelled.set()
    for thread in tuple(_live_threads):
        thread.wait()


class ScanController(QtCore.QObject):
    """Manage a single current request and suppress stale callbacks."""

    progress = QtCore.pyqtSignal(int, int, int)
    completed = QtCore.pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None
        self._request_id = None

    def start(self, request):
        """Replace the active request and start reading in a new thread."""
        self.cancel()
        thread = _ScanThread(request)
        self._thread = thread
        self._request_id = request.request_id
        thread.progress.connect(self._receive_progress)
        thread.result.connect(self._receive_result)
        queued = QtCore.Qt.ConnectionType.QueuedConnection
        thread.finished.connect(lambda: _live_threads.discard(thread), queued)
        thread.finished.connect(thread.deleteLater)
        app = QtCore.QCoreApplication.instance()
        if not app.property("overviewScanExitHook"):
            app.aboutToQuit.connect(_join_scans_at_exit)
            app.setProperty("overviewScanExitHook", True)
        _live_threads.add(thread)
        thread.start()

    def cancel(self):
        """Invalidate queued signals and request cooperative cancellation."""
        if self._thread is not None:
            self._thread.cancelled.set()
        self._thread = None
        self._request_id = None

    @QtCore.pyqtSlot(int, int, int, int)
    def _receive_progress(self, request_id, scanned, total, errors):
        if request_id == self._request_id:
            self.progress.emit(scanned, total, errors)

    @QtCore.pyqtSlot(object)
    def _receive_result(self, result):
        if result.request.request_id == self._request_id:
            self._thread = None
            self._request_id = None
            self.completed.emit(result)
