"""Non-modal dataset statistics backed by a single annotation scan."""

import csv
import io
import os
import tempfile
import zipfile
from itertools import islice
from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..logger import logger
from ..utils.dataset_scan import (
    ScanController,
    ScanRequest,
    aggregate_range,
    image_path_key,
    scan_single_image_record,
)
from ..utils.qt import new_icon_path
from ..utils.style import get_dialog_style, get_progress_dialog_style
from .overview_filters import ImageFilterBar, ObjectFilterBar
from .overview_models import (
    IMAGE_COLUMNS,
    OBJECT_COLUMNS,
    ImageStatsProxyModel,
    ImageStatsTableModel,
    LabelStatsProxyModel,
    LabelStatsTableModel,
    ShapeDetailsProxyModel,
    ShapeDetailsTableModel,
    image_csv_row,
    object_csv_row,
)
from .popup import Popup

TAB_IMAGES, TAB_LABELS, TAB_OBJECTS = range(3)


def _write_csv(archive, name, header, rows):
    with archive.open(name, "w") as entry:
        with io.TextIOWrapper(
            entry, encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)


def export_dataset_snapshot(snapshot, directory):
    """Atomically replace the full export bundle after successful writing."""
    if snapshot.incomplete:
        raise ValueError("Cannot export an incomplete annotation scan")
    data = aggregate_range(snapshot)
    destination = Path(directory) / "export_data.zip"
    descriptor, temporary = tempfile.mkstemp(
        prefix=".export_data-", suffix=".zip.tmp", dir=destination.parent
    )
    os.close(descriptor)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            labels, kinds = data.labels, data.observed_shape_types
            _write_csv(
                archive,
                "image_infos.csv",
                (
                    *IMAGE_COLUMNS,
                    *(f"Label: {label}" for label in labels),
                    *(f"Type: {kind}" for kind in kinds),
                ),
                (image_csv_row(image, labels, kinds) for image in data.images),
            )
            _write_csv(
                archive,
                "label_infos.csv",
                ("Label", *data.shape_types, "Total"),
                (
                    (label, *counts, sum(counts))
                    for label, counts in (
                        *data.label_rows,
                        ("Total", data.shape_totals),
                    )
                ),
            )
            _write_csv(
                archive,
                "shape_infos.csv",
                OBJECT_COLUMNS,
                map(object_csv_row, data.objects),
            )
            archive.writestr("classes.txt", "\n".join(labels))
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return destination


_live_exports = set()


class _ExportResult(QtCore.QObject):
    done = QtCore.pyqtSignal(object, object)


class _ExportTask(QtCore.QRunnable):
    def __init__(self, snapshot, directory):
        super().__init__()
        self._snapshot = snapshot
        self._directory = directory
        self.result = _ExportResult()

    def run(self):
        try:
            path = export_dataset_snapshot(self._snapshot, self._directory)
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
            self.result.done.emit(None, exc)
        else:
            self.result.done.emit(path, None)


class OverviewDialog(QtWidgets.QWidget):
    """Show image, category and object statistics without blocking labeling."""

    closed = QtCore.pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent.window(), Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(self.tr("Overview"))
        self.resize(1180, 680)
        self._view = parent
        self._scan = ScanController(self)
        self._scan.progress.connect(self._update_progress)
        self._scan.completed.connect(self._accept_snapshot)
        self._ready_timer = QtCore.QTimer(self, singleShot=True)
        self._ready_timer.timeout.connect(self._start_when_ready)
        self._request_id = 0
        self._snapshot = None
        self._state = "initial"
        self._exporting = False
        file_model = parent.file_list_widget.model()
        file_model.rowsInserted.connect(self._file_list_changed)
        file_model.rowsRemoved.connect(self._file_list_changed)
        file_model.modelReset.connect(self._file_list_changed)

        self.image_model = ImageStatsTableModel(self)
        self.label_model = LabelStatsTableModel(self)
        self.object_model = ShapeDetailsTableModel(self)
        self.image_proxy = ImageStatsProxyModel(self.image_model, self)
        self.label_proxy = LabelStatsProxyModel(self.label_model, self)
        self.object_proxy = ShapeDetailsProxyModel(self.object_model, self)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(self._make_scan_bar())
        layout.addLayout(self._make_range_bar())
        self.tab_widget = QtWidgets.QTabWidget()
        self.image_filters = ImageFilterBar()
        self.object_filters = ObjectFilterBar()
        self.jump_button = QtWidgets.QPushButton(self.tr("Jump and Select"))
        self.jump_button.clicked.connect(self.jump_to_selected_objects)
        self.image_filters.changed.connect(self._apply_image_filters)
        self.object_filters.changed.connect(self._apply_object_filters)
        self.image_table = self._add_tab(
            self.tr("Images"), self.image_proxy, self.image_filters
        )
        self.label_table = self._add_tab(self.tr("Labels"), self.label_proxy)
        self.object_table = self._add_tab(
            self.tr("Objects"),
            self.object_proxy,
            self.object_filters,
            action=self.jump_button,
        )
        self.object_table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.object_table.selectionModel().selectionChanged.connect(
            self._sync_jump_button
        )
        self.object_proxy.modelReset.connect(self._sync_jump_button)
        self._jump_shortcuts = [
            self._make_jump_shortcut(key)
            for key in (Qt.Key.Key_Enter, Qt.Key.Key_Return)
        ]
        self.image_table.horizontalHeader().setSectionsMovable(True)
        self.image_table.doubleClicked.connect(
            lambda index: self._navigate(index, self.image_proxy)
        )
        self.object_table.doubleClicked.connect(
            lambda index: self._navigate(index, self.object_proxy)
        )
        self.label_table.doubleClicked.connect(self._drill_down)
        layout.addWidget(self.tab_widget, 1)
        self.setStyleSheet(get_dialog_style())
        self._sync_buttons()

    def _make_scan_bar(self):
        row = QtWidgets.QHBoxLayout()
        self.status_label = QtWidgets.QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(get_progress_dialog_style(height=12))
        self.progress_bar.hide()
        self.cancel_button = QtWidgets.QPushButton(self.tr("Cancel"))
        self.rescan_button = QtWidgets.QPushButton(self.tr("Rescan"))
        self.refresh_button = QtWidgets.QPushButton(
            self.tr("Refresh Current Image")
        )
        self.cancel_button.clicked.connect(self.cancel_scan)
        self.rescan_button.clicked.connect(self.request_scan)
        self.refresh_button.clicked.connect(self.refresh_current_image)
        row.addWidget(self.status_label, 2)
        row.addWidget(self.progress_bar, 1)
        row.addWidget(self.cancel_button)
        row.addWidget(self.refresh_button)
        row.addWidget(self.rescan_button)
        return row

    def _make_range_bar(self):
        row = QtWidgets.QHBoxLayout()
        self.from_input = QtWidgets.QSpinBox()
        self.to_input = QtWidgets.QSpinBox()
        for caption, control in (
            (self.tr("From"), self.from_input),
            (self.tr("To"), self.to_input),
        ):
            label = QtWidgets.QLabel(caption)
            label.setBuddy(control)
            control.setRange(1, 1)
            row.addWidget(label)
            row.addWidget(control)
        self.range_button = QtWidgets.QPushButton(self.tr("Go"))
        self.range_button.clicked.connect(self.update_range)
        row.addWidget(self.range_button)
        row.addStretch()
        self.export_button = QtWidgets.QPushButton(self.tr("Export"))
        self.export_button.clicked.connect(self.export_to_csv)
        row.addWidget(self.export_button)
        return row

    def _add_tab(self, name, proxy, filters=None, *, action=None):
        container = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(container)
        if filters is not None:
            layout.addWidget(filters)
        else:
            row = QtWidgets.QHBoxLayout()
            row.addStretch()
            reset = QtWidgets.QPushButton(self.tr("Reset Filters"))
            reset.clicked.connect(self._reset_label_view)
            row.addWidget(reset)
            layout.addLayout(row)
        if action is not None:
            layout.addWidget(action, alignment=Qt.AlignmentFlag.AlignRight)
        table = QtWidgets.QTableView()
        table.setModel(proxy)
        table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Interactive
        )
        table.horizontalHeader().setDefaultSectionSize(110)
        table.horizontalHeader().setSortIndicator(
            0, Qt.SortOrder.AscendingOrder
        )
        table.setHorizontalScrollMode(
            QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        table.setSortingEnabled(True)
        table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        table.verticalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Fixed
        )
        layout.addWidget(table)
        self.tab_widget.addTab(container, name)
        return table

    def _make_jump_shortcut(self, key):
        shortcut = QtGui.QShortcut(QtGui.QKeySequence(key), self.object_table)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.setAutoRepeat(False)
        shortcut.activated.connect(self.jump_to_selected_objects)
        return shortcut

    def showEvent(self, event):
        """Schedule the first scan after showing the independent window."""
        super().showEvent(event)
        if self._state == "initial":
            self.request_scan()

    def request_scan(self):
        """Cancel any obsolete request and wait until the file list is ready."""
        self._scan.cancel()
        self._request_id += 1
        self._state = "waiting"
        self.status_label.setText(self.tr("Preparing the file list…"))
        self.status_label.setToolTip("")
        self.progress_bar.hide()
        self._sync_buttons()
        self._ready_timer.start(0)

    def _start_when_ready(self):
        if self._state != "waiting":
            return
        image_files = self._view._overview_image_files()
        if image_files is None:
            self._ready_timer.start(50)
            return
        if not image_files:
            self._state = "empty"
            self.status_label.setText(
                self.tr("No images in the current file list")
            )
            self._sync_buttons()
            return
        request = ScanRequest(
            self._request_id,
            image_files,
            self._view.output_dir,
            tuple(self._view.supported_shape),
        )
        self._state = "scanning"
        self._update_progress(0, len(image_files), 0)
        self.progress_bar.show()
        self._scan.start(request)

    def _update_progress(self, scanned, total, errors):
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(scanned)
        percent = scanned * 100 // total
        self.status_label.setText(
            self.tr("Scanning %d/%d (%d%%) · Errors: %d")
            % (
                scanned,
                total,
                percent,
                errors,
            )
        )

    def _end_scan(self, state, text):
        self._ready_timer.stop()
        self._scan.cancel()
        self._state = state
        self.progress_bar.hide()
        self.status_label.setText(text)
        self.status_label.setToolTip("")
        self._sync_buttons()

    def cancel_scan(self):
        """Cancel current work without presenting partial data as a result."""
        self._end_scan(
            "cancelled", self.tr("Scan cancelled. Rescan to export.")
        )

    def source_changed(self):
        """Invalidate work tied to the old file list or annotation directory."""
        self._end_scan(
            "stale",
            self.tr(
                "File list or annotation directory changed. Rescan to update."
            ),
        )

    @QtCore.pyqtSlot()
    def _file_list_changed(self):
        if (
            self._state not in ("stale", "closed")
            and not self._view._view_timer.isActive()
        ):
            self.source_changed()

    def _accept_snapshot(self, snapshot):
        self._snapshot = snapshot
        self._state = "ready"
        self.progress_bar.hide()
        total = len(snapshot.records)
        for control in (self.from_input, self.to_input):
            control.setRange(1, total)
        self.from_input.setValue(1)
        self.to_input.setValue(total)
        self._apply_slice()
        self._show_snapshot_status(self.tr("Scan complete: %d images") % total)
        self._sync_buttons()

    def _show_snapshot_status(self, success_text):
        snapshot = self._snapshot
        if snapshot.incomplete:
            self.status_label.setText(
                self.tr(
                    "Incomplete scan: %d unreadable or damaged annotations. Repair them and rescan to export."
                )
                % snapshot.error_count
            )
            errors = islice(
                (row.error for row in snapshot.records if row.error), 5
            )
            self.status_label.setToolTip("\n".join(errors))
        else:
            self.status_label.setText(success_text)
            self.status_label.setToolTip("")

    def _sync_buttons(self):
        self.cancel_button.setEnabled(self._state in ("waiting", "scanning"))
        self.range_button.setEnabled(self._snapshot is not None)
        self.refresh_button.setEnabled(self._state == "ready")
        self._sync_jump_button()
        self.export_button.setEnabled(self._can_export())
        self.export_button.setToolTip(
            ""
            if self._can_export()
            else self.tr(
                "A complete scan of the current file list is required."
            )
        )

    def _sync_jump_button(self):
        selection = self.object_table.selectionModel()
        self.jump_button.setEnabled(
            self._state == "ready" and bool(selection.selectedRows())
        )

    def update_range(self):
        """Apply the requested inclusive image range without rereading files."""
        if self.from_input.value() > self.to_input.value():
            self.from_input.setValue(1)
            self.to_input.setValue(self.to_input.maximum())
        self._apply_slice()

    def _apply_slice(self):
        if self._snapshot is None:
            return
        data = aggregate_range(
            self._snapshot, self.from_input.value(), self.to_input.value()
        )
        for controls in (self.image_filters, self.object_filters):
            controls.labels.set_options(data.labels)
            controls.kinds.set_options(data.observed_shape_types)
        self.object_filters.set_groups(
            group for record in data.images for group in record.valid_group_ids
        )
        self.image_proxy.set_slice(data)
        self.label_model.set_slice(data)
        self.object_proxy.set_slice(data)

    def _apply_image_filters(self):
        self.image_proxy.set_filters(self.image_filters.criteria())

    def _apply_object_filters(self):
        self.object_proxy.set_filters(self.object_filters.criteria())

    def _reset_label_view(self):
        self.from_input.setValue(1)
        self.to_input.setValue(self.to_input.maximum())
        self.label_table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.update_range()

    def _drill_down(self, index):
        if not index.isValid() or index.column() == 0 or index.data() <= 0:
            return
        source = self.label_proxy.mapToSource(index)
        label, _counts = self.label_model.record_at(source.row())
        if label is None:
            return
        column = source.column() - 1
        types = self.label_model.shape_types
        kind = types[column] if column < len(types) else None
        self.object_filters.reset(label=label, kind=kind)
        self.tab_widget.setCurrentIndex(TAB_OBJECTS)

    def _navigate(self, index, proxy):
        if index.isValid() and self._state == "ready":
            record = proxy.record_at(index)
            if proxy is self.object_proxy:
                self._jump_to_objects(record.image_path, (record,))
            else:
                self._view.jump_and_select_from_overview(record.image_path)

    def jump_to_selected_objects(self):
        """Jump from the object table to the selected rows on a single image."""
        if self._state != "ready":
            return
        indices = self.object_table.selectionModel().selectedRows()
        if not indices:
            return
        records = tuple(
            self.object_proxy.record_at(index) for index in indices
        )
        source = records[0].image_path
        key = image_path_key(source)
        if any(
            image_path_key(record.image_path) != key for record in records[1:]
        ):
            self._show_notice(
                self.tr(
                    "Batch selection is only available for objects in the same image."
                )
            )
            return
        self._jump_to_objects(source, records)

    def _jump_to_objects(self, source, records):
        result = self._view.jump_and_select_from_overview(source, records)
        if result is None or not result.missing_count:
            return
        if result.matched_shapes:
            text = self.tr(
                "Selected %d objects. Skipped %d changed or deleted objects. Refresh Current Image or rescan."
            ) % (len(result.matched_shapes), result.missing_count)
        else:
            text = self.tr(
                "Target objects changed or were deleted. Refresh Current Image or rescan."
            )
        self._show_notice(text)

    def _show_notice(self, text):
        popup = Popup(text, self, msec=5000)
        popup.show_popup(self, position="center")

    def _current_image_key(self):
        path = self._view.image_path or self._view.filename
        return image_path_key(path) if path else None

    def refresh_current_image(self):
        """Replace the current image record from disk and preserve the view."""
        old = self._snapshot
        if self._state != "ready" or old is None:
            return
        current_key = self._current_image_key()
        record = (
            next(
                (
                    entry
                    for entry in old.records
                    if image_path_key(entry.image_path) == current_key
                ),
                None,
            )
            if current_key is not None
            else None
        )
        if record is None:
            self._show_notice(
                self.tr("The current image is not in this scan.")
            )
            return
        if self._view.dirty:
            if not self._view.may_continue():
                return
            if self._view.dirty:
                self._show_notice(
                    self.tr(
                        "Save changes to the current image before refreshing statistics."
                    )
                )
                return
        if (
            self._state != "ready"
            or self._snapshot is not old
            or self._current_image_key() != current_key
        ):
            return
        new_record = scan_single_image_record(
            record.image_path,
            old.request.output_dir,
            index_1based=record.index_1based,
        )
        state = self._capture_table_views()
        self._snapshot = old.with_replaced_image(new_record)
        self._apply_slice()
        self._restore_table_views(state)
        self._show_snapshot_status(self.tr("Current image refreshed"))
        self._sync_buttons()

    def _capture_table_views(self):
        states = []
        for table in (self.image_table, self.label_table, self.object_table):
            header = table.horizontalHeader()
            column = header.sortIndicatorSection()
            title = (
                table.model().headerData(column, Qt.Orientation.Horizontal)
                if column >= 0
                else None
            )
            states.append(
                (
                    table,
                    column,
                    title,
                    header.sortIndicatorOrder(),
                    table.horizontalScrollBar().value(),
                    table.verticalScrollBar().value(),
                )
            )
        return states

    @staticmethod
    def _restore_table_views(states):
        for table, old_column, title, order, horizontal, vertical in states:
            if title is not None:
                model = table.model()
                column = next(
                    (
                        i
                        for i in range(model.columnCount())
                        if model.headerData(i, Qt.Orientation.Horizontal)
                        == title
                    ),
                    0,
                )
                header = table.horizontalHeader()
                if (
                    column != old_column
                    or column != header.sortIndicatorSection()
                    or order != header.sortIndicatorOrder()
                ):
                    table.sortByColumn(column, order)
            if horizontal or vertical:
                table.doItemsLayout()
            table.horizontalScrollBar().setValue(horizontal)
            table.verticalScrollBar().setValue(vertical)

    def _can_export(self):
        return (
            not self._exporting
            and self._state == "ready"
            and self._snapshot is not None
            and not self._snapshot.incomplete
        )

    def export_to_csv(self):
        """Export the complete cached dataset to a user-selected directory."""
        if not self._can_export():
            self.status_label.setToolTip(
                self.tr(
                    "A complete scan of the current file list is required."
                )
            )
            return
        snapshot = self._snapshot
        directory = QtWidgets.QFileDialog.getExistingDirectory(
            self, self.tr("Select Directory")
        )
        if (
            not directory
            or not self._can_export()
            or snapshot is not self._snapshot
        ):
            return
        self._exporting = True
        self._sync_buttons()
        task = _ExportTask(snapshot, directory)
        result = task.result
        _live_exports.add(result)
        queued = QtCore.Qt.ConnectionType.QueuedConnection
        result.done.connect(
            lambda *_args, emitter=result: _live_exports.discard(emitter),
            queued,
        )
        result.done.connect(self._finish_export)
        QtCore.QThreadPool.globalInstance().start(task)

    @QtCore.pyqtSlot(object, object)
    def _finish_export(self, path, error):
        if self._state == "closed":
            return
        self._exporting = False
        self._sync_buttons()
        if error is not None:
            logger.error("Error occurred while exporting overview: %s", error)
            text = self.tr(
                "Error occurred while exporting annotations statistics file."
            )
            icon = "error"
        else:
            text = (
                self.tr(
                    "Exporting annotations successfully!\nResults have been saved to:\n%s"
                )
                % path
            )
            icon = "copy-green"
        popup = Popup(text, self, msec=5000, icon=new_icon_path(icon, "svg"))
        popup.show_popup(self, popup_height=65, position="center")

    def closeEvent(self, event):
        """Cancel pending work before allowing the window to be deleted."""
        self._ready_timer.stop()
        self._scan.cancel()
        self._state = "closed"
        self.closed.emit()
        super().closeEvent(event)
