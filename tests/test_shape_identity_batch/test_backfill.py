"""Tests for the independent batch Shape ID assignment service and dialog."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from threading import Event

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from anylabeling.annotation_schema import SHAPE_ID_FIELD
from anylabeling.services import shape_identity_batch
from anylabeling.services.shape_identity_batch import (
    ShapeIdentityBatchOptions,
    backfill_shape_identities,
    discover_json_files,
)
from anylabeling.views.labeling.shape_identity import MISSING_SHAPE_ID


def _annotation(shapes, image="img.png"):
    return {
        "version": "4.2.1",
        "imagePath": image,
        "imageData": None,
        "imageWidth": 48,
        "imageHeight": 48,
        "shapes": shapes,
        "flags": {},
    }


def _shape(label="obj", shape_id=MISSING_SHAPE_ID, **extra):
    data = {
        "label": label,
        "score": None,
        "points": [[10, 10], [30, 10], [30, 30], [10, 30]],
        "group_id": None,
        "description": "",
        "difficult": False,
        "shape_type": "rectangle",
        "flags": {},
        "attributes": {},
        "kie_linking": [],
    }
    if shape_id is not MISSING_SHAPE_ID:
        data[SHAPE_ID_FIELD] = shape_id
    data.update(extra)
    return data


def _write(directory, name, shapes, **kwargs):
    path = os.path.join(directory, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_annotation(shapes, **kwargs), f)
    return path


def _read_shapes(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)["shapes"]


class TestDiscoverJsonFiles(unittest.TestCase):
    def test_finds_json_files_recursively(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "a.json", [])
            _write(root, "sub/b.json", [])
            Path(root, "not.txt").write_text("x")
            found = discover_json_files(root)
            names = [p.name for p in found]
            self.assertIn("a.json", names)
            self.assertIn("b.json", names)
            self.assertNotIn("not.txt", names)

    def test_non_recursive_skips_subdirectories(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "top.json", [])
            _write(root, "sub/deep.json", [])
            found = discover_json_files(root, recursive=False)
            names = [p.name for p in found]
            self.assertIn("top.json", names)
            self.assertNotIn("deep.json", names)

    def test_cancellation_stops_enumeration(self):
        with tempfile.TemporaryDirectory() as root:
            for i in range(10):
                _write(root, f"{i}.json", [])
            stop = Event()
            stop.set()
            found = discover_json_files(root, cancelled=stop.is_set)
            self.assertEqual(found, [])


class TestBackfillShapeIdentities(unittest.TestCase):
    def test_assigns_missing_ids_and_skips_existing(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "a.json", [
                _shape("x", "keep-me"),
                _shape("y"),
            ])
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_updated, 1)
            self.assertEqual(report.files_unchanged, 0)
            self.assertEqual(report.ids_assigned, 1)
            self.assertFalse(report.cancelled)
            shapes = _read_shapes(os.path.join(root, "a.json"))
            self.assertEqual(shapes[0][SHAPE_ID_FIELD], "keep-me")
            new_id = shapes[1][SHAPE_ID_FIELD]
            self.assertIsInstance(new_id, str)
            self.assertEqual(len(new_id), 32)

    def test_all_ids_present_does_not_rewrite(self):
        with tempfile.TemporaryDirectory() as root:
            path = _write(root, "clean.json", [
                _shape("a", "id1"),
                _shape("b", "id2"),
            ])
            stat_before = os.stat(path)
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_updated, 0)
            self.assertEqual(report.files_unchanged, 1)
            self.assertEqual(report.ids_assigned, 0)
            stat_after = os.stat(path)
            self.assertEqual(stat_before.st_mtime_ns, stat_after.st_mtime_ns)

    def test_repairs_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "dups.json", [
                _shape("a", "dup"),
                _shape("b", "dup"),
            ])
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_updated, 1)
            self.assertEqual(report.ids_assigned, 1)
            shapes = _read_shapes(os.path.join(root, "dups.json"))
            self.assertEqual(shapes[0][SHAPE_ID_FIELD], "dup")
            self.assertNotEqual(shapes[1][SHAPE_ID_FIELD], "dup")

    def test_repairs_invalid_ids(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "bad.json", [
                _shape("a", ""),
                _shape("b", None),
                _shape("c", 42),
            ])
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_updated, 1)
            self.assertEqual(report.ids_assigned, 3)
            shapes = _read_shapes(os.path.join(root, "bad.json"))
            ids = [s[SHAPE_ID_FIELD] for s in shapes]
            self.assertEqual(len(set(ids)), 3)
            for shape_id in ids:
                self.assertIsInstance(shape_id, str)
                self.assertTrue(len(shape_id) > 0)

    def test_skips_malformed_json(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "bad.json")
            Path(path).write_text("{not valid json", encoding="utf-8")
            _write(root, "ok.json", [_shape("a")])
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_skipped, 1)
            self.assertEqual(report.files_updated, 1)
            self.assertEqual(len(report.errors), 1)
            self.assertIn("bad.json", report.errors[0][0])

    def test_skips_no_shapes_key(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "noshapes.json")
            Path(path).write_text('{"version":"1"}', encoding="utf-8")
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_skipped, 1)

    def test_cancellation_reports_partial_progress(self):
        with tempfile.TemporaryDirectory() as root:
            for i in range(10):
                _write(root, f"{i}.json", [_shape(f"obj{i}")])
            stop = Event()

            def on_progress(progress):
                if progress.files_completed == 1:
                    stop.set()

            report = backfill_shape_identities(
                root, cancelled=stop.is_set, on_progress=on_progress
            )
            self.assertTrue(report.cancelled)
            self.assertEqual(report.files_scanned, 1)
            self.assertEqual(report.files_updated, 1)
            self.assertIn(
                SHAPE_ID_FIELD, _read_shapes(Path(root, "0.json"))[0]
            )
            self.assertNotIn(
                SHAPE_ID_FIELD, _read_shapes(Path(root, "1.json"))[0]
            )

    def test_progress_callback_invoked(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "a.json", [_shape("x")])
            _write(root, "b.json", [_shape("y", "already")])
            events = []
            report = backfill_shape_identities(
                root, on_progress=events.append
            )
            self.assertEqual(report.files_scanned, 2)
            self.assertGreater(len(events), 0)
            self.assertEqual(events[0].files_completed, 0)
            self.assertEqual(events[-1].files_completed, 2)

    def test_explicit_file_list(self):
        with tempfile.TemporaryDirectory() as root:
            path_a = _write(root, "a.json", [_shape("x")])
            _write(root, "b.json", [_shape("y")])
            report = backfill_shape_identities(
                root, files=[path_a]
            )
            self.assertEqual(report.files_total, 1)
            self.assertEqual(report.files_updated, 1)

    def test_custom_id_field(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "c.json", [_shape("x")])
            opts = ShapeIdentityBatchOptions(id_field="my_custom_id")
            report = backfill_shape_identities(root, options=opts)
            self.assertEqual(report.files_updated, 1)
            self.assertEqual(report.id_field, "my_custom_id")
            shapes = _read_shapes(os.path.join(root, "c.json"))
            self.assertIn("my_custom_id", shapes[0])
            self.assertIsInstance(shapes[0]["my_custom_id"], str)

    def test_preserves_other_fields(self):
        with tempfile.TemporaryDirectory() as root:
            path = _write(root, "full.json", [
                _shape("obj", description="important note"),
            ])
            backfill_shape_identities(root)
            shapes = _read_shapes(path)
            self.assertEqual(shapes[0]["description"], "important note")
            self.assertEqual(shapes[0]["label"], "obj")
            self.assertIn(SHAPE_ID_FIELD, shapes[0])

    def test_empty_directory(self):
        with tempfile.TemporaryDirectory() as root:
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_total, 0)
            self.assertEqual(report.files_scanned, 0)
            self.assertFalse(report.cancelled)

    def test_empty_shapes_list(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "empty.json", [])
            report = backfill_shape_identities(root)
            self.assertEqual(report.files_unchanged, 1)
            self.assertEqual(report.files_updated, 0)

    def test_report_updated_changes_contain_changed_files(self):
        with tempfile.TemporaryDirectory() as root:
            _write(root, "a.json", [_shape("x")])
            _write(root, "b.json", [_shape("y", "exists")])
            report = backfill_shape_identities(root)
            self.assertEqual(len(report.updated_changes), 1)
            change = report.updated_changes[0]
            self.assertEqual(change.path.name, "a.json")
            self.assertEqual(change.assigned_count, 1)


@pytest.mark.parametrize("repair_invalid", [False, True])
@pytest.mark.parametrize("repair_duplicates", [False, True])
def test_repairs_are_independent(tmp_path, repair_invalid, repair_duplicates):
    path = _write(
        tmp_path,
        "a.json",
        [
            _shape(),
            _shape(shape_id=None),
            _shape(shape_id="dup"),
            _shape(shape_id="dup"),
        ],
    )
    options = ShapeIdentityBatchOptions(
        repair_invalid=repair_invalid,
        repair_duplicates=repair_duplicates,
    )
    candidates = iter(["dup", "assigned", "invalid", "duplicate"])
    report = backfill_shape_identities(
        tmp_path, options=options, id_factory=lambda: next(candidates)
    )
    values = [shape[SHAPE_ID_FIELD] for shape in _read_shapes(path)]
    assert values[0] == "assigned"
    assert values[2] == "dup"
    assert (values[1] is not None) == repair_invalid
    assert (values[3] != "dup") == repair_duplicates
    assert report.ids_assigned == 1 + repair_invalid + repair_duplicates


def test_cancelled_during_discovery_before_first_file(tmp_path):
    _write(tmp_path, "a.json", [_shape()])
    report = backfill_shape_identities(tmp_path, cancelled=lambda: True)
    assert report.cancelled
    assert report.files_scanned == 0


def test_missing_directory_is_reported(tmp_path):
    report = backfill_shape_identities(tmp_path / "absent")
    assert report.files_scanned == 0
    assert len(report.errors) == 1
    assert report.errors[0][0] == "."


def test_links_do_not_expand_the_target_directory(tmp_path):
    root = tmp_path / "labels"
    root.mkdir()
    outside = tmp_path / "outside"
    outside_path = _write(outside, "no-write.json", [_shape()])
    link = root / "linked"
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)
    _write(root, "update.json", [_shape()])

    report = backfill_shape_identities(root)

    assert report.files_updated == report.files_total == 1
    assert SHAPE_ID_FIELD not in _read_shapes(outside_path)[0]


def test_non_annotation_and_builtin_field_are_protected(tmp_path):
    unrelated = tmp_path / "unrelated.json"
    original = '{"shapes":[{"points":[]}]}'
    unrelated.write_text(original, encoding="utf-8")
    annotation = Path(_write(tmp_path, "a.json", [_shape()]))
    before = annotation.read_bytes()
    options = ShapeIdentityBatchOptions(id_field=" points ")
    with pytest.raises(ValueError, match="built-in shape field"):
        backfill_shape_identities(tmp_path, options=options)
    assert annotation.read_bytes() == before

    report = backfill_shape_identities(tmp_path)
    assert report.files_skipped == report.files_updated == 1
    assert unrelated.read_text(encoding="utf-8") == original


def test_file_changed_before_replace_is_skipped(tmp_path, monkeypatch):
    edited = Path(_write(tmp_path, "a.json", [_shape()]))
    _write(tmp_path, "b.json", [_shape()])
    actual_write = shape_identity_batch.atomic_write_json
    changed = json.dumps(_annotation([_shape("edited elsewhere")]))

    def write(path, document, **kwargs):
        if Path(path) == edited:
            edited.write_text(changed, encoding="utf-8")
        return actual_write(path, document, **kwargs)

    monkeypatch.setattr(shape_identity_batch, "atomic_write_json", write)
    report = backfill_shape_identities(tmp_path)
    assert report.files_updated == report.files_skipped == 1
    assert report.errors == (
        ("a.json", "Annotation changed during processing"),
    )
    assert edited.read_text(encoding="utf-8") == changed
    assert not list(tmp_path.glob(".json_*.tmp"))
