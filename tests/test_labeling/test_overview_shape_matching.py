"""Verify overview identities, stale indices and single-image refreshes."""

import json
from threading import Event

import pytest
from PyQt6 import QtCore

from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.utils.dataset_scan import (
    ScanRequest,
    aggregate_range,
    match_shapes_in_canvas,
    scan_dataset,
    scan_single_image_record,
)
from anylabeling.views.labeling.utils.shape import rectangle_from_diagonal


def _write(path, shapes):
    path.with_suffix(".json").write_text(json.dumps({"shapes": shapes}), encoding="utf-8")


def _raw(x, label="object", **extra):
    return dict(label=label, shape_type="rectangle", points=[[x, 0], [x + 5, 10]], **extra)


def _canvas_shape(raw, *, expand=False):
    shape = Shape(label=raw["label"], shape_type=raw["shape_type"])
    points = rectangle_from_diagonal(raw["points"]) if expand else raw["points"]
    shape.points = [QtCore.QPointF(x, y) for x, y in points]
    shape.xanylabeling_shape_id = raw.get("xanylabeling_shape_id")
    return shape


def _records(tmp_path, *raw):
    path = tmp_path / "image.png"
    _write(path, raw)
    return scan_single_image_record(str(path)).shapes


def test_id_identifies_moved_relabelled_object_and_reserves_it(tmp_path):
    raw = _raw(5, xanylabeling_shape_id="stable")
    without_id = _raw(1)
    old, persistent = _records(tmp_path, without_id, raw)
    impostor = _canvas_shape(_raw(1, xanylabeling_shape_id="different"))
    target = _canvas_shape(_raw(70, "renamed", xanylabeling_shape_id="stable"))
    result = match_shapes_in_canvas((old, persistent), [target, impostor])
    assert result.matched_shapes == (impostor, target)
    assert result.missing_count == 0

    result = match_shapes_in_canvas((persistent,), [_canvas_shape(_raw(5))])
    assert not result.matched_shapes and result.missing_count == 1


def test_verified_index_precedes_geometry_and_legacy_rectangle_can_shift(tmp_path):
    first, second, third = _records(tmp_path, _raw(1), _raw(20), _raw(50))
    shifted = _canvas_shape(_raw(20.005), expand=True)
    neighbor = _canvas_shape(_raw(50), expand=True)
    result = match_shapes_in_canvas((second, first, third), [shifted, neighbor])
    assert result.matched_shapes == (shifted, neighbor)
    assert result.missing_count == 1

    same = _canvas_shape(_raw(20))
    duplicate = _canvas_shape(_raw(20))
    result = match_shapes_in_canvas((second,), [duplicate, same])
    assert result.matched_shapes == (same,)


def test_exact_duplicates_are_consumed_in_batch_but_not_guessed_in_single_jump(tmp_path):
    records = _records(tmp_path, _raw(1), _raw(2), _raw(20), _raw(20))
    duplicates = [_canvas_shape(_raw(20), expand=True) for _ in range(2)]
    result = match_shapes_in_canvas(records[2:], duplicates)
    assert result.matched_shapes[0] is duplicates[0]
    assert result.matched_shapes[1] is duplicates[1]
    assert result.missing_count == 0
    single = match_shapes_in_canvas(records[2:3], duplicates)
    assert not single.matched_shapes and single.missing_count == 1


def test_stale_type_or_ambiguous_nearby_objects_remain_unmatched(tmp_path):
    _, _, record = _records(tmp_path, _raw(1), _raw(2), _raw(20))
    renamed = _canvas_shape(_raw(20, "other"))
    wrong_type = _canvas_shape(_raw(20))
    wrong_type.shape_type = "polygon"
    result = match_shapes_in_canvas((record,), [renamed, wrong_type])
    assert not result.matched_shapes and result.missing_count == 1
    close = [_canvas_shape(_raw(x)) for x in (19.995, 20.005)]
    result = match_shapes_in_canvas((record,), close)
    assert not result.matched_shapes and result.missing_count == 1


def test_single_image_refresh_updates_counts_and_error_gate(tmp_path):
    first, second = (tmp_path / f"{index}.png" for index in (1, 2))
    _write(first, [_raw(1)])
    second.with_suffix(".json").write_text("{broken", encoding="utf-8")
    request = ScanRequest(3, (str(first), str(second)), None, ("rectangle",))
    before = scan_dataset(request, Event(), lambda *_: None)
    assert before.incomplete and before.error_count == 1

    _write(second, [_raw(1, "other"), _raw(2, "other")])
    updated = scan_single_image_record(str(second), index_1based=2)
    after = before.with_replaced_image(updated)
    assert after.records[0] is before.records[0]
    assert not after.incomplete and after.error_count == 0
    assert aggregate_range(after).label_rows == (("object", (1,)), ("other", (2,)))
    assert [row.shape_index for row in aggregate_range(after, 2, 2).objects] == [0, 1]
    assert aggregate_range(before).shape_totals == (1,)
    with pytest.raises(ValueError, match="path"):
        before.with_replaced_image(scan_single_image_record(str(second)))
    with pytest.raises(ValueError, match="index"):
        before.with_replaced_image(scan_single_image_record(str(second), index_1based=3))


def test_legacy_two_point_rectangle_matches_verified_index_directly(tmp_path):
    records = _records(tmp_path, _raw(20), _raw(20))
    shapes = [_canvas_shape(_raw(20), expand=True) for _ in range(2)]
    result = match_shapes_in_canvas((records[1],), shapes)
    assert result.matched_shapes == (shapes[1],)
    assert result.missing_count == 0
