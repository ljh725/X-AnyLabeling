"""Check numeric ordering, stable totals, and audit filter semantics."""

import json
from threading import Event

from PyQt6 import QtCore, QtTest
from PyQt6.QtCore import Qt

from anylabeling.views.labeling.utils.dataset_scan import (
    ScanRequest, aggregate_range, scan_dataset,
)
from anylabeling.views.labeling.widgets.overview_filters import (
    ImageFilterBar, ObjectFilterBar,
)
from anylabeling.views.labeling.widgets.overview_models import (
    CollectionFilter, ImageFilters, ImageStatsProxyModel, ImageStatsTableModel,
    LabelStatsProxyModel, LabelStatsTableModel, NUMERIC_SORT_ROLE,
    ObjectFilters, ShapeDetailsProxyModel, ShapeDetailsTableModel,
)


def _data(tmp_path):
    paths = []
    for count in (15, 0, 68, 2):
        path = tmp_path / f"image-{count}.png"
        paths.append(str(path))
        shapes = [{"label": "rectangle", "shape_type": "rectangle"}] * count
        if count == 15:
            shapes[0] = {"label": "bicycle", "shape_type": "polygon", "difficult": True,
                         "group_id": 15, "description": "Check wheel"}
        if count == 2:
            shapes[0] = {"label": "person", "shape_type": "point", "group_id": 2}
        path.with_suffix(".json").write_text(json.dumps({"shapes": shapes}), encoding="utf-8")
    request = ScanRequest(1, tuple(paths), None, ("rectangle", "point", "polygon"))
    return aggregate_range(scan_dataset(request, Event(), lambda *_: None))


def _column(model, column):
    return [model.index(row, column).data() for row in range(model.rowCount())]


def test_numbers_prefixes_and_total_anchor(tmp_path):
    data = _data(tmp_path)
    images = ImageStatsTableModel()
    proxy = ImageStatsProxyModel(images)
    proxy.set_slice(data)
    assert "Label: rectangle" in images.headers and "Type: rectangle" in images.headers
    assert images.headers.index("Label: rectangle") != images.headers.index("Type: rectangle")
    assert images.index(0, 2).data(NUMERIC_SORT_ROLE) == 15
    for direction, expected in (
        (Qt.SortOrder.AscendingOrder, [0, 2, 15, 68]),
        (Qt.SortOrder.DescendingOrder, [68, 15, 2, 0]),
    ):
        proxy.sort(2, direction)
        assert _column(proxy, 2) == expected

    matrix = LabelStatsTableModel()
    totals = LabelStatsProxyModel(matrix)
    matrix.set_slice(data)
    for column in (0, 1, matrix.columnCount() - 1):
        for order in (Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder):
            totals.sort(column, order)
            assert totals.index(totals.rowCount() - 1, 0).data() == "Total"
            assert totals.index(totals.rowCount() - 1, matrix.columnCount() - 1).data() == 85


def test_image_review_filters(tmp_path):
    proxy = ImageStatsProxyModel(ImageStatsTableModel())
    proxy.set_slice(_data(tmp_path))
    cases = (
        (ImageFilters(minimum=2, maximum=15), [15, 2]),
        (ImageFilters(empty_only=True), [0]),
        (ImageFilters(categories_over=1), [15, 2]),
        (ImageFilters(text="IMAGE-68"), [68]),
        (ImageFilters(labels=CollectionFilter(frozenset({"person"}))), [2]),
        (ImageFilters(labels=CollectionFilter(frozenset({"rectangle", "person"}), True)), [15]),
        (ImageFilters(kinds=CollectionFilter(frozenset({"point"}))), [2]),
        (ImageFilters(kinds=CollectionFilter(frozenset({"rectangle", "point"}), True)), [15]),
        (ImageFilters(kinds=CollectionFilter(outside=True)), [15, 68, 2]),
    )
    for rules, expected in cases:
        proxy.set_filters(rules)
        assert _column(proxy, 2) == expected


def test_object_filters_and_group_order(tmp_path):
    proxy = ShapeDetailsProxyModel(ShapeDetailsTableModel())
    proxy.set_slice(_data(tmp_path))
    proxy.sort(4, Qt.SortOrder.DescendingOrder)
    assert _column(proxy, 4)[:3] == ["15", "2", ""]
    proxy.set_filters(ObjectFilters(
        text="WHEEL", group_id="15", difficult=True,
        labels=CollectionFilter(frozenset({"rectangle", "person"}), True),
        kinds=CollectionFilter(frozenset({"rectangle", "point"}), True),
    ))
    assert _column(proxy, 1) == ["bicycle"]
    assert proxy.index(0, 0).data(Qt.ItemDataRole.BackgroundRole) is not None
    proxy.set_filters(ObjectFilters(
        labels=CollectionFilter(frozenset({"person"})), kinds=CollectionFilter(frozenset({"point"})),
    ))
    assert _column(proxy, 1) == ["person"]
    proxy.set_filters(ObjectFilters(group_id="", difficult=False))
    assert proxy.rowCount() == 83


def test_filter_controls_emit_one_reset(qt_application):
    images = ImageFilterBar()
    images.labels.set_options(("person", "rectangle"))
    images.labels._populate_menu()
    menu = images.labels.menu()
    menu.actions()[1].trigger()
    menu.actions()[3].trigger()
    assert images.labels.selection() == CollectionFilter(frozenset({"person"}), True)
    assert "Outside Whitelist (1)" in images.labels.text()
    images.minimum.setValue(15)
    updates = QtTest.QSignalSpy(images.changed)
    images.reset_button.click()
    assert len(updates) == 1 and images.criteria() == ImageFilters()

    objects = ObjectFilterBar()
    objects.text.setText("wheel")
    objects.difficult.setCurrentIndex(2)
    updates = QtTest.QSignalSpy(objects.changed)
    objects.reset(label="person", kind="point")
    assert len(updates) == 1
    assert objects.criteria() == ObjectFilters(
        labels=CollectionFilter(frozenset({"person"})),
        kinds=CollectionFilter(frozenset({"point"})),
    )
