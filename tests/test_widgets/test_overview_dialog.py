"""Drive the overview from the real labeling window with isolated settings."""

import csv
import io
import json
from pathlib import Path
from threading import Event
from zipfile import ZipFile

import pytest
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
from PyQt6.QtCore import Qt

from anylabeling.config import get_config
from anylabeling.resources import resources
from anylabeling.views.labeling.utils import dataset_scan
from anylabeling.views.labeling.widgets import overview_dialog
from anylabeling.views.labeling.widgets.overview_dialog import (
    TAB_IMAGES, TAB_LABELS, TAB_OBJECTS,
)
from anylabeling.views.labeling.widgets.overview_models import CollectionFilter
from anylabeling.views.mainwindow import MainWindow


@pytest.fixture
def view(qt_application, tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("auto_save: false\n", encoding="utf-8")
    window = MainWindow(qt_application, config=get_config(str(config_path), show_msg=False))
    window.show()
    qt_application.processEvents()
    view = window.labeling_widget.view
    yield view
    view.set_clean()
    window.close()
    _wait(qt_application, lambda: not window.isVisible())
    qt_application.removeEventFilter(view)
    window.deleteLater()
    qt_application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def _wait(app, predicate, milliseconds=4500):
    deadline = QtCore.QDeadlineTimer(milliseconds)
    while not predicate() and not deadline.hasExpired():
        app.processEvents()
        QtTest.QTest.qWait(5)
    assert predicate()


def _shape(label, kind, **fields):
    points = [[10, 10], [20, 20], [30, 10]]
    return dict(
        label=label, shape_type=kind,
        points=points[:{"point": 1, "rectangle": 2}.get(kind, 3)],
        group_id=None, description="", flags={}, **fields,
    )


def _dataset(directory):
    directory.mkdir(exist_ok=True)
    files = []
    for name, shapes in {
        "car": [_shape("rectangle", "rectangle"), _shape("person", "point")],
        "empty": None,
        "extra": [_shape("bicycle", "polygon", difficult=True)],
        "person": [_shape("person", "rectangle")],
    }.items():
        file = directory / f"{name}.png"
        image = QtGui.QImage(80, 80, QtGui.QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        assert image.save(str(file))
        if shapes is not None:
            file.with_suffix(".json").write_text(json.dumps({
                "version": "4.2.1", "imagePath": file.name, "imageData": None,
                "imageWidth": 80, "imageHeight": 80, "flags": {}, "shapes": shapes,
            }), encoding="utf-8")
        files.append(str(file))
    return tuple(files)


def _install_list(view, paths):
    view.file_list_widget.addItems(paths)
    view.fn_to_index = {path: i for i, path in enumerate(paths)}


def _click_cell(table, index):
    table.scrollTo(index)
    rect = table.visualRect(index)
    assert rect.isValid()
    point = rect.center()
    QtTest.QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=point)
    QtTest.QTest.mouseDClick(table.viewport(), Qt.MouseButton.LeftButton, pos=point)


def test_opens_once_and_waits_for_list_before_starting_worker(
    view, tmp_path, qt_application, monkeypatch
):
    paths = _dataset(tmp_path / "dataset")
    _install_list(view, paths)
    ready = False
    read_started = Event()
    read_cancelled = Event()
    requests = []

    def read(request, cancelled, progress):
        requests.append(request)
        read_started.set()
        if cancelled.wait(4):
            read_cancelled.set()
        return None

    monkeypatch.setattr(view, "_overview_image_files", lambda: paths if ready else None)
    monkeypatch.setattr(dataset_scan, "scan_dataset", read)
    view.overview()
    dialog = view._overview_dialog
    assert dialog.isWindow() and not dialog.isModal() and dialog.isVisible()
    assert view.window().isEnabled()
    assert not read_started.is_set()
    view.detach_to_companion_bar()
    dialog.showMinimized()
    view._companion_bar.filter_bar.overview.click()
    assert view._overview_dialog is dialog and not dialog.isMinimized()
    qt_application.processEvents()
    assert not read_started.is_set()
    ready = True
    _wait(qt_application, read_started.is_set)
    assert requests[0].image_files == paths
    dialog.cancel_button.click()
    assert read_cancelled.wait(2)
    assert dialog._snapshot is None and not dialog.export_button.isEnabled()
    assert "cancelled" in dialog.status_label.text()
    dialog.rescan_button.click()
    _wait(qt_application, lambda: len(requests) == 2)
    dialog.close()
    assert view._overview_dialog is None
    _wait(qt_application, lambda: not dataset_scan._live_threads)


def test_three_tabs_filter_drill_navigate_and_export_full_snapshot(
    view, tmp_path, qt_application, monkeypatch
):
    paths = _dataset(tmp_path / "dataset")
    _install_list(view, paths)
    scan = dataset_scan.scan_dataset
    requests = []

    def read(request, cancelled, progress):
        requests.append(request.request_id)
        return scan(request, cancelled, progress)

    monkeypatch.setattr(dataset_scan, "scan_dataset", read)
    view.overview()
    dialog = view._overview_dialog
    _wait(qt_application, lambda: dialog.export_button.isEnabled())
    assert dialog.tab_widget.count() == 3
    assert dialog.image_proxy.rowCount() == 4
    assert dialog.object_proxy.rowCount() == 4
    assert dialog.image_proxy.index(1, 2).data() == 0

    header = dialog.image_table.horizontalHeader()
    assert header.sectionsMovable()
    header.moveSection(1, 0)
    assert header.logicalIndex(0) == 1
    dialog.image_table.sortByColumn(2, Qt.SortOrder.DescendingOrder)
    assert dialog.image_proxy.index(0, 2).data() == 2
    dialog.image_filters.minimum.setValue(2)
    assert dialog.image_proxy.rowCount() == 1
    dialog.image_filters.reset_button.click()
    dialog.image_filters.labels.set_selection(("rectangle", "person"), outside=True)
    assert dialog.image_proxy.index(0, 1).data() == "extra.png"
    dialog.image_filters.reset_button.click()
    dialog.image_filters.kinds.set_selection(("rectangle", "point"), outside=True)
    assert dialog.image_proxy.index(0, 1).data() == "extra.png"
    dialog.image_filters.reset_button.click()

    dialog.tab_widget.setCurrentIndex(TAB_LABELS)
    dialog.object_filters.text.setText("impossible")
    person = next(
        row for row in range(dialog.label_proxy.rowCount())
        if dialog.label_proxy.index(row, 0).data() == "person"
    )
    point = dialog.label_model.shape_types.index("point") + 1
    qt_application.processEvents()
    _click_cell(dialog.label_table, dialog.label_proxy.index(person, point))
    assert dialog.tab_widget.currentIndex() == TAB_OBJECTS
    assert dialog.object_filters.labels.selection() == CollectionFilter(frozenset({"person"}))
    assert dialog.object_filters.kinds.selection() == CollectionFilter(frozenset({"point"}))
    assert dialog.object_filters.text.text() == ""
    assert dialog.object_proxy.rowCount() == 1
    qt_application.processEvents()
    _click_cell(dialog.object_table, dialog.object_proxy.index(0, 0))
    assert view.filename == paths[0]

    dialog.object_filters.reset()
    dialog.tab_widget.setCurrentIndex(TAB_IMAGES)
    dialog.from_input.setValue(2)
    dialog.to_input.setValue(3)
    dialog.range_button.click()
    assert dialog.image_proxy.rowCount() == 2 and dialog.object_proxy.rowCount() == 1
    dialog.image_filters.empty_only.setChecked(True)
    assert dialog.image_proxy.rowCount() == 1
    assert requests == [1]
    target = tmp_path / "export"
    target.mkdir()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *_: str(target))
    dialog.export_button.click()
    _wait(qt_application, lambda: dialog.export_button.isEnabled())
    assert dialog.isVisible()
    with ZipFile(target / "export_data.zip") as bundle:
        assert set(bundle.namelist()) == {"image_infos.csv", "label_infos.csv", "shape_infos.csv", "classes.txt"}
        image_rows = list(csv.DictReader(io.StringIO(bundle.read("image_infos.csv").decode("utf-8-sig"))))
        shape_rows = list(csv.DictReader(io.StringIO(bundle.read("shape_infos.csv").decode("utf-8-sig"))))
        assert [row["Filename"] for row in image_rows] == [Path(path).name for path in paths]
        assert [int(row["Objects"]) for row in image_rows] == [2, 0, 1, 1]
        assert len(shape_rows) == 4
        assert bundle.read("classes.txt").decode() == "bicycle\nperson\nrectangle"
    assert list(target.iterdir()) == [target / "export_data.zip"]
    assert requests == [1]


def test_invalid_annotation_blocks_export_and_source_change_requires_rescan(
    view, tmp_path, qt_application, monkeypatch
):
    paths = _dataset(tmp_path / "dataset")
    Path(paths[1]).with_suffix(".json").write_text("{broken", encoding="utf-8")
    _install_list(view, paths)
    view.overview()
    dialog = view._overview_dialog
    _wait(qt_application, lambda: dialog._snapshot is not None)
    assert dialog._snapshot.error_count == 1
    assert "Incomplete scan: 1" in dialog.status_label.text()
    assert not dialog.export_button.isEnabled()
    monkeypatch.setattr(
        QtWidgets.QFileDialog, "getExistingDirectory",
        lambda *_: pytest.fail("An incomplete snapshot must not open the export chooser"),
    )
    dialog.export_to_csv()

    next_dir = tmp_path / "next"
    next_paths = _dataset(next_dir)
    view.import_image_folder(str(next_dir))
    assert "changed" in dialog.status_label.text()
    assert not dialog.export_button.isEnabled()
    dialog.rescan_button.click()
    assert dialog._state == "waiting"
    _wait(qt_application, lambda: dialog.export_button.isEnabled())
    assert dialog._snapshot.request.image_files == next_paths


def test_export_failure_keeps_existing_bundle(view, tmp_path, qt_application, monkeypatch):
    paths = _dataset(tmp_path / "dataset")
    _install_list(view, paths)
    view.overview()
    dialog = view._overview_dialog
    _wait(qt_application, lambda: dialog.export_button.isEnabled())
    existing = tmp_path / "export_data.zip"
    existing.write_bytes(b"previous export")

    def fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(overview_dialog, "_write_csv", fail)
    with pytest.raises(OSError, match="disk full"):
        overview_dialog.export_dataset_snapshot(dialog._snapshot, tmp_path)
    assert existing.read_bytes() == b"previous export"
    assert not list(tmp_path.glob("*.zip.tmp"))


def test_overview_chinese_labels(qt_application):
    translator = QtCore.QTranslator()
    assert translator.load(":/languages/translations/zh_CN.qm")
    assert qt_application.installTranslator(translator)
    try:
        translate = QtCore.QCoreApplication.translate
        assert translate("OverviewDialog", "Images") == "图片统计"
        assert translate("OverviewDialog", "Objects") == "对象明细"
        assert translate("ImageStatsTableModel", "Label: %s") == "类别: %s"
        assert translate("ImageStatsTableModel", "Type: %s") == "形状: %s"
        assert translate("MultiSelectFilterControl", "Outside Whitelist") == "白名单外"
    finally:
        qt_application.removeTranslator(translator)


def test_closing_dialog_during_background_export_cleans_up_safely(
    view, tmp_path, qt_application, monkeypatch
):
    paths = _dataset(tmp_path / "dataset")
    _install_list(view, paths)
    view.overview()
    dialog = view._overview_dialog
    _wait(qt_application, lambda: dialog.export_button.isEnabled())
    export_dir = tmp_path / "out"
    export_dir.mkdir()
    started = Event()
    release = Event()
    real_export = overview_dialog.export_dataset_snapshot

    def slow_export(snapshot, directory):
        started.set()
        release.wait(4)
        return real_export(snapshot, directory)

    monkeypatch.setattr(
        QtWidgets.QFileDialog,
        "getExistingDirectory",
        lambda *_args: str(export_dir),
    )
    monkeypatch.setattr(overview_dialog, "export_dataset_snapshot", slow_export)
    try:
        dialog.export_to_csv()
        assert started.wait(2)
        assert overview_dialog._live_exports
        dialog.close()
        qt_application.processEvents()
        release.set()
        _wait(qt_application, lambda: not overview_dialog._live_exports)
        assert (export_dir / "export_data.zip").is_file()
    finally:
        release.set()
