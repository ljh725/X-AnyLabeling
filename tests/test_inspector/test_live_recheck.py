from time import monotonic

from PyQt6 import QtCore, QtTest, QtWidgets

from anylabeling.services.inspection.engine import CHECKS, RuleEngine
from anylabeling.services.inspection.rules import Annotation
from tests.test_inspector.test_window import (
    inspector_labeling,
    shape,
    wait_for,
    write_annotation,
)


def rectangle(identity, left=4, *, group=None, label="student"):
    points = [[left, 4], [left + 8, 4], [left + 8, 12], [left, 12]]
    return shape(identity, label, points) | {"group_id": group}


def setup_current(view, application, root, records, *, settings=None):
    image, label = write_annotation(root, "a.json", records)
    assert view.load_file(str(image))
    view._config["auto_save"] = False
    view.actions.open_inspector.trigger()
    inspector = view.inspector_window
    inspector.set_dataset(root)
    if settings:
        inspector.engine = RuleEngine(settings=settings)
    inspector.start_scan()
    wait_for(application, lambda: not inspector.is_scanning)
    QtTest.QTest.qWait(330)
    return inspector, image, label


def review_calls(monkeypatch, inspector):
    calls = []
    original = inspector._live_review.evaluate

    def evaluate(annotation, engine, **options):
        calls.append(annotation.document["imagePath"])
        return original(annotation, engine, **options)

    monkeypatch.setattr(inspector._live_review, "evaluate", evaluate)
    return calls


def rule_rows(inspector, rule_id, path="a.json"):
    return [
        row for row in inspector.problem_model.rows
        if row.annotation == path and row.rule_id == rule_id
    ]


def move(view, target, dx):
    offset = QtCore.QPointF(dx, 0)
    target.points = [point + offset for point in target.points]
    view.canvas.store_shapes()
    view.canvas.shape_moved.emit()


def test_recheck_explains_annotation_outside_selected_dataset(
    labeling, qt_application, tmp_path,
):
    dataset = tmp_path / "inspected"
    dataset.mkdir()
    image, label = write_annotation(
        tmp_path / "annotations", "a.json", [rectangle("object")],
        images=tmp_path / "images",
    )
    labeling.output_dir = str(label.parent)
    assert labeling.load_file(str(image))
    labeling._config["auto_save"] = False
    labeling.actions.open_inspector.trigger()
    inspector = labeling.inspector_window
    inspector.set_dataset(dataset)
    move(labeling, labeling.canvas.shapes[0], 60)
    wait_for(qt_application, inspector.live_status.isVisible)
    assert inspector.live_status.text() == inspector._text(
        "The annotation is outside the selected dataset. Current image recheck skipped."
    )
    assert not inspector.problem_model.rows


def test_structural_findings_follow_disk_until_the_current_document_is_saved(
    labeling, qt_application, tmp_path,
):
    inspector, _, label = setup_current(
        labeling, qt_application, tmp_path, [rectangle("first")],
    )
    label.write_text("{broken", encoding="utf-8")
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    assert rule_rows(inspector, "json_structure")

    move(labeling, labeling.canvas.shapes[0], 55)
    wait_for(qt_application, lambda: rule_rows(inspector, "image_bounds"))
    assert rule_rows(inspector, "json_structure")
    assert label.read_text(encoding="utf-8") == "{broken"
    labeling.actions.save.trigger()
    wait_for(qt_application, lambda: not rule_rows(inspector, "json_structure"))
    assert rule_rows(inspector, "image_bounds")


def test_edit_reviews_current_image_and_successful_save_clears_unsaved_source(
    labeling, qt_application, tmp_path, monkeypatch,
):
    inspector, _, label = setup_current(
        labeling, qt_application, tmp_path, [rectangle("first", 35)],
    )
    _, other_label = write_annotation(tmp_path, "b.json", [rectangle("other", 50)])
    inspector.start_scan()
    wait_for(qt_application, lambda: not inspector.is_scanning)
    other_findings = rule_rows(inspector, "image_bounds", "b.json")
    assert len(other_findings) == 1
    original = label.read_bytes()
    started = monotonic()
    move(labeling, labeling.canvas.shapes[0], 11)
    wait_for(qt_application, lambda: rule_rows(inspector, "image_bounds"), timeout=0.5)
    assert monotonic() - started <= 0.5
    finding = rule_rows(inspector, "image_bounds")[0]
    model = inspector.problem_model
    index = model.index(model.rows.index(finding), 6)
    assert model.data(index) == inspector._text("Unsaved annotation")
    assert label.read_bytes() == original
    assert other_label.is_file()
    assert rule_rows(inspector, "image_bounds", "b.json")[0] is other_findings[0]

    calls = review_calls(monkeypatch, inspector)
    labeling.actions.save.trigger()
    wait_for(qt_application, lambda: bool(calls))
    assert calls == ["a.png"]
    finding = rule_rows(inspector, "image_bounds")[0]
    assert model.data(model.index(model.rows.index(finding), 6)) == inspector._text("Current image recheck")
    assert not labeling.dirty
    assert label.read_bytes() != original


def test_ten_geometry_commits_coalesce_and_view_operations_do_not_review(
    labeling, qt_application, tmp_path, monkeypatch,
):
    inspector, _, _ = setup_current(
        labeling, qt_application, tmp_path, [rectangle("target", 32)],
    )
    calls = review_calls(monkeypatch, inspector)
    target = labeling.canvas.shapes[0]
    labeling.canvas.select_shapes([target])
    labeling.canvas.select_shapes([])
    labeling.set_zoom(150)
    labeling.canvas.pan_offset = QtCore.QPointF(4, 3)
    labeling.toggle_visibility_shapes(False)
    labeling.toggle_visibility_shapes(True)
    inspector.open_rule_configuration()
    inspector.rule_dialog.reject()
    QtTest.QTest.qWait(330)
    assert calls == []

    for _ in range(10):
        move(labeling, target, 1)
        QtTest.QTest.qWait(12)
    assert calls == []
    wait_for(qt_application, lambda: bool(calls), timeout=0.5)
    assert "50.0" in rule_rows(inspector, "image_bounds")[0].issue.reason
    QtTest.QTest.qWait(330)
    assert calls == ["a.png"]


def test_delete_undo_and_redo_update_pair_findings(
    labeling, qt_application, tmp_path,
):
    inspector, _, _ = setup_current(
        labeling, qt_application, tmp_path, [rectangle("a"), rectangle("b")],
    )
    assert len(rule_rows(inspector, "duplicate_boxes")) == 1
    assert len(labeling.canvas.shapes) == 2
    labeling.canvas.select_shapes([labeling.canvas.shapes[0]])
    labeling.delete_selected_shape()
    wait_for(qt_application, lambda: not rule_rows(inspector, "duplicate_boxes"))
    assert [len(batch) for batch in labeling.canvas.shapes_backups[-2:]] == [2, 1]
    labeling.undo_shape_edit()
    assert len(labeling.canvas.shapes) == 2
    wait_for(qt_application, lambda: bool(rule_rows(inspector, "duplicate_boxes")), timeout=0.7)
    assert set(rule_rows(inspector, "duplicate_boxes")[0].stable_ids) == {"a", "b"}
    labeling.redo_shape_edit()
    wait_for(qt_application, lambda: not rule_rows(inspector, "duplicate_boxes"))


def test_switch_discards_pending_recheck_and_return_checks_restored_image(
    labeling, qt_application, tmp_path, monkeypatch,
):
    inspector, first, _ = setup_current(
        labeling, qt_application, tmp_path, [rectangle("a", 35)],
    )
    second, _ = write_annotation(tmp_path, "b.json", [rectangle("b")])
    calls = review_calls(monkeypatch, inspector)
    move(labeling, labeling.canvas.shapes[0], 15)
    assert labeling.load_file(str(second))
    QtTest.QTest.qWait(365)
    assert "a.png" not in calls
    assert not rule_rows(inspector, "image_bounds")
    assert labeling.load_file(str(first))
    wait_for(qt_application, lambda: "a.png" in calls)
    assert not rule_rows(inspector, "image_bounds")
    move(labeling, labeling.canvas.shapes[0], 15)
    wait_for(qt_application, lambda: bool(rule_rows(inspector, "image_bounds")))
    assert labeling.load_file(str(second))
    assert not rule_rows(inspector, "image_bounds")


def test_batch_fields_creation_and_attribute_panel_follow_normal_edit_paths(
    labeling, qt_application, tmp_path, monkeypatch,
):
    inspector, _, label = setup_current(
        labeling, qt_application, tmp_path,
        [rectangle("a", group=0), rectangle("b", 20, group=1)],
        settings={
            "label_allowlist": {"allowlist": ["student"]},
            "group_member_unique": {"unique_labels": ["bad"]},
            "attribute_consistency": {
                "keypoint_attributes": ["pose"],
                "orphan_flag": "stray",
                "head_labels": ["head"],
            },
        },
    )
    calls = review_calls(monkeypatch, inspector)
    first, second = labeling.canvas.shapes
    labeling.canvas.select_shapes([first, second])
    labeling.toggle_selected_shapes_lock(True)
    labeling.toggle_selected_shapes_lock(False)
    assert labeling._apply_field_patch(
        [first, second], {"label": "bad", "group_id": 0}, {"label", "group_id"},
    )
    wait_for(qt_application, lambda: len(rule_rows(inspector, "label_allowlist")) == 2)
    assert len(rule_rows(inspector, "group_member_unique")) == 1
    assert calls == ["a.png"]
    assert labeling._apply_field_patch([first], {"flags": {"stray": True}}, {"flags"})
    wait_for(qt_application, lambda: bool(rule_rows(inspector, "attribute_consistency")))
    labeling.canvas.select_shapes([first])
    labeling.duplicate_selected_shape()
    wait_for(qt_application, lambda: len(rule_rows(inspector, "label_allowlist")) == 3)
    entry = QtWidgets.QLineEdit("new")
    labeling.attribute_line_changed(0, "pose", entry)
    wait_for(qt_application, lambda: len(calls) == 4)
    assert '"pose": "new"' in label.read_text(encoding="utf-8")
    assert not inspector.live_status.isVisible()

    labeling.set_clean()
    before = label.read_bytes()
    monkeypatch.setattr(labeling, "save_attributes", lambda _shapes: False)
    entry.setText("failed")
    labeling.attribute_line_changed(0, "pose", entry)
    wait_for(qt_application, lambda: len(calls) == 5)
    assert inspector.live_status.isVisible()
    assert label.read_bytes() == before


def test_keyboard_nudge_with_autosave_reviews_the_saved_annotation(
    labeling, qt_application, tmp_path, monkeypatch,
):
    inspector, _, label = setup_current(
        labeling, qt_application, tmp_path, [rectangle("a"), rectangle("b")],
    )
    labeling._config["auto_save"] = True
    calls = review_calls(monkeypatch, inspector)
    before = label.read_bytes()
    labeling.canvas.select_shapes([labeling.canvas.shapes[0]])
    QtTest.QTest.keyClick(labeling.canvas, QtCore.Qt.Key.Key_Right)
    wait_for(qt_application, lambda: bool(calls), timeout=0.5)
    assert calls == ["a.png"]
    assert label.read_bytes() != before
    assert not labeling.dirty
    assert rule_rows(inspector, "duplicate_boxes")[0].source == "Current image recheck"


def test_unsaved_new_annotation_can_be_located_without_reloading(
    labeling, qt_application, tmp_path, monkeypatch,
):
    from anylabeling.views.labeling.shape import Shape

    inspector, image, label = setup_current(labeling, qt_application, tmp_path, [])
    label.unlink()
    assert labeling.load_file(str(image))
    assert labeling.label_file is None
    target = Shape().load_from_dict(rectangle("new", 46))
    labeling.load_shapes([target], replace=False)
    labeling.set_dirty()
    wait_for(qt_application, lambda: bool(rule_rows(inspector, "image_bounds")))
    finding = rule_rows(inspector, "image_bounds")[0]

    def unexpected_save_prompt():
        raise AssertionError("The current image must not reload")

    with monkeypatch.context() as patch:
        patch.setattr(labeling, "may_continue", unexpected_save_prompt)
        assert inspector._navigate(finding)
        assert labeling.canvas.selected_shapes == [target]
        move(labeling, target, -20)
        wait_for(qt_application, lambda: not rule_rows(inspector, "image_bounds"))
        inspector._history.append(finding)
        inspector.go_back()
        assert labeling.canvas.selected_shapes == [target]
        assert not label.exists()


def findings(results):
    return {result.rule_id: set(result.issues) for result in results if result.issues}


def test_incremental_geometry_and_group_review_match_full_engine(monkeypatch):
    from anylabeling.services.inspection import pair_rules
    from anylabeling.services.inspection.live_recheck import LiveRecheck

    engine = RuleEngine(settings={
        "image_bounds": {}, "duplicate_boxes": {},
        "label_allowlist": {"allowlist": ["student"]},
        "group_member_unique": {"unique_labels": ["student"]},
    })
    recheck = LiveRecheck()
    start = [
        rectangle("a", group=0), rectangle("b", group=0),
        rectangle("c", 20, group=1), rectangle("d", 20, group=1),
        rectangle("e", 34, group=2),
    ]

    def annotation(shapes):
        return Annotation({"imageWidth": 48, "imageHeight": 48, "shapes": shapes})

    recheck.evaluate(annotation(start), engine)
    seen = {}
    for name in ("image_bounds", "label_allowlist", "group_member_unique"):
        def track(data, params, name=name, original=CHECKS[name]):
            seen[name] = set(index for index, _ in data.objects())
            return original(data, params)
        monkeypatch.setitem(CHECKS, name, track)

    compared = []
    original = pair_rules.duplicate_evidence

    def compare(first, second, *args, **kwargs):
        compared.append({first.ref.shape_id, second.ref.shape_id})
        return original(first, second, *args, **kwargs)

    monkeypatch.setattr(pair_rules, "duplicate_evidence", compare)
    moved = [rectangle("a", 20, group=0), *start[1:]]
    output = recheck.evaluate(annotation(moved), engine)
    assert seen == {"image_bounds": {0}}
    assert compared == [{"a", "c"}, {"a", "d"}]
    assert findings(output) == findings(engine.evaluate(annotation(moved)))

    seen.clear()
    regrouped = [rectangle("a", 20, group=1), *start[1:]]
    output = recheck.evaluate(annotation(regrouped), engine)
    assert seen == {"group_member_unique": {0, 1, 2, 3}}
    assert findings(output) == findings(engine.evaluate(annotation(regrouped)))


def test_incremental_delete_keeps_pair_cap_and_reindexes_other_findings():
    from anylabeling.services.inspection.live_recheck import LiveRecheck

    engine = RuleEngine(settings={"duplicate_boxes": {"max_pairs": 1}, "image_bounds": {}})
    data = [
        rectangle("a"), rectangle("b"), rectangle("c", 20),
        rectangle("d", 20), rectangle("outside", 49),
    ]
    recheck = LiveRecheck()
    recheck.evaluate(Annotation({"shapes": data, "imageWidth": 48, "imageHeight": 48}), engine)
    deleted = Annotation({"shapes": data[1:], "imageWidth": 48, "imageHeight": 48})
    assert findings(recheck.evaluate(deleted, engine)) == findings(engine.evaluate(deleted))


def test_owner_geometry_rechecks_only_keypoints_with_changed_context(monkeypatch):
    from anylabeling.services.inspection.live_recheck import LiveRecheck

    engine = RuleEngine(settings={"group_orphan": {
        "owner_labels": ["student"], "keypoint_labels": ["nose"],
    }})
    owners = [rectangle("owner", group=0), rectangle("far-owner", 34, group=1)]
    keypoints = [
        {"xanylabeling_shape_id": name, "label": "nose", "shape_type": "point",
         "points": [[x, 6]], "group_id": None}
        for name, x in (("near", 6), ("far", 38))
    ]
    live = LiveRecheck()
    live.evaluate(Annotation({"shapes": owners + keypoints}), engine)
    original = CHECKS["group_orphan"]
    checked = []

    def evaluate(annotation, params, *, involving=None):
        checked.append(involving)
        return original(annotation, params, involving=involving)

    monkeypatch.setitem(CHECKS, "group_orphan", evaluate)
    edited = Annotation({"shapes": [rectangle("owner", 20, group=0), owners[1], *keypoints]})
    result = live.evaluate(edited, engine)
    assert checked == [{2}]
    assert findings(result) == findings(engine.evaluate(edited))
