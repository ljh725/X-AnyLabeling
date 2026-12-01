"""Non-modal Inspector scan, issue review and navigation window."""

import json
import os
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from sqlite3 import Error as DatabaseError
from zlib import error as CompressionError

from PyQt6 import QtCore, QtWidgets

from anylabeling.config import get_work_directory
from anylabeling.services.auto_labeling.types import AutoLabelingMode
from anylabeling.services.inspection.batch_store import BatchStore
from anylabeling.services.inspection.configuration import RuleConfiguration
from anylabeling.services.inspection.engine import RuleCatalog, RuleStatus
from anylabeling.services.inspection.live_recheck import LiveRecheck
from anylabeling.services.inspection.rules import Annotation, read_annotation
from anylabeling.services.inspection.scan import (
    FileResult,
    ScanSample,
    ScanSession,
    ambiguous_shape_ids,
)
from anylabeling.services.inspection.scan_worker import ScanWorker

from .i18n import text
from .navigation import OUTPUT_MISMATCH, navigate
from .results import (
    IGNORE_REASONS,
    SEVERITIES,
    IgnoreStore,
    ProblemFilter,
    ProblemModel,
    project_key,
    rows_for_file,
)
from .rule_config import RuleConfigurationDialog
from .rule_settings import ProjectRuleStore


class IssueTable(QtWidgets.QTableView):
    """Use native table navigation and activate the selected row on Enter."""

    enter = QtCore.pyqtSignal(QtCore.QModelIndex)

    def keyPressEvent(self, event):
        """Handle activation while leaving arrow movement to the table."""
        if event.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter):
            self.enter.emit(self.currentIndex())
            event.accept()
            return
        super().keyPressEvent(event)


class InspectorWindow(QtWidgets.QDialog):
    """Display dataset scan problems next to the labeling window."""

    def __init__(self, view, *, engine=None):
        super().__init__(view.window(), QtCore.Qt.WindowType.Window)
        self.view = view
        self.catalog = RuleCatalog.load()
        self._default_configuration = RuleConfiguration.defaults(self.catalog)
        self.configuration = self._default_configuration
        self._base_engine = engine or self.configuration.engine(self.catalog)
        self.engine = self._base_engine
        self.coverage = {}
        self.rule_dialog = None
        self._rule_store = None
        self._settings = view.settings
        self._language = view._config.get("language")
        self._session = None
        self._worker = None
        self._batch_store = None
        self._batch_records = []
        self._viewing_history = False
        self._titles = {}
        self._pending = []
        self._current = None
        self._history = []
        self._blocked_location = None
        self._exact_object = None
        self.dataset = None
        self._live_review = LiveRecheck()
        self._reviewed_images = set()
        self._pending_review = None
        self._review_timer = QtCore.QTimer(self)
        self._review_timer.setSingleShot(True)
        self._review_timer.setInterval(300)
        self._review_timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self._review_timer.timeout.connect(self._review_image)
        self.setWindowModality(QtCore.Qt.WindowModality.NonModal)
        self.setWindowTitle(self._text("Inspector"))
        self.resize(1120, 650)
        self._build()
        self._restore()
        self._refresh_controls()

    @property
    def is_scanning(self):
        """Return whether the scan still owns a worker."""
        return self._worker is not None or (
            self.rule_dialog is not None and self.rule_dialog.is_running
        )

    def _text(self, source):
        return text(self._language, source)

    def _button(self, label, slot):
        button = QtWidgets.QPushButton(self._text(label), self)
        button.clicked.connect(slot)
        button.setAutoDefault(False)
        return button

    def _combo(self, entries, label):
        widget = QtWidgets.QComboBox(self)
        widget.setAccessibleName(self._text(label))
        for title, value in entries:
            widget.addItem(self._text(title), value)
        return widget

    def _input(self, label, *, read_only=False):
        widget = QtWidgets.QLineEdit(self)
        widget.setAccessibleName(self._text(label))
        widget.setPlaceholderText(self._text(label))
        widget.setReadOnly(read_only)
        return widget

    def _build(self):
        layout = QtWidgets.QVBoxLayout(self)
        toolbar = QtWidgets.QHBoxLayout()
        self.dataset_input = self._input("Dataset", read_only=True)
        self.choose_button = self._button("Choose…", self._choose_dataset)
        self.stage = self._combo(
            [("Before editing", "pre"), ("After editing", "post")],
            "Stage",
        )
        self.start_button = self._button("Start scan", self.start_scan)
        self.shape_id_button = self._button(
            "Assign Shape IDs", self._open_shape_id_manager
        )
        self.config_button = self._button(
            "Rule configuration", self.open_rule_configuration
        )
        self.stop_button = self._button("Stop", self.stop_scan)
        toolbar.addWidget(self.dataset_input, 1)
        for control in (
            self.choose_button,
            self.stage,
            self.start_button,
            self.stop_button,
        ):
            toolbar.addWidget(control)
        layout.addLayout(toolbar)

        self.batch_selector = self._combo([], "Scan history")
        self.batch_selector.setPlaceholderText(self._text("Scan history"))
        self.batch_selector.currentIndexChanged.connect(self._browse_batch)
        self.progress = QtWidgets.QProgressBar(self)
        self.progress.hide()
        self.scan_status = QtWidgets.QLabel(
            self._text("Choose a dataset to scan."), self
        )
        self.scan_status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.scan_status.setWordWrap(True)
        status_line = QtWidgets.QHBoxLayout()
        status_line.addWidget(self.batch_selector)
        status_line.addWidget(self.scan_status, 1)
        status_line.addWidget(self.shape_id_button)
        status_line.addWidget(self.config_button)
        layout.addWidget(self.progress)
        layout.addLayout(status_line)
        self.live_status = QtWidgets.QLabel(self)
        self.live_status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.live_status.hide()
        layout.addWidget(self.live_status)
        layout.addLayout(self._build_filters())
        layout.addWidget(self._build_table(), 1)

        actions = QtWidgets.QHBoxLayout()
        self.back_button = self._button("Back to previous", self.go_back)
        self.ignore_button = self._button("Ignore…", self._toggle_ignore)
        self.details_toggle = QtWidgets.QToolButton(self)
        self.details_toggle.setText(self._text("Details"))
        self.details_toggle.setCheckable(True)
        self.details_toggle.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.details_toggle.setArrowType(QtCore.Qt.ArrowType.RightArrow)
        self.details_toggle.toggled.connect(self._toggle_details)
        actions.addWidget(self.details_toggle)
        actions.addStretch()
        actions.addWidget(self.ignore_button)
        actions.addWidget(self.back_button)
        layout.addLayout(actions)
        self.notice = QtWidgets.QLabel(self)
        self.notice.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.notice.hide()
        self.notice.setWordWrap(True)
        notice_line = QtWidgets.QHBoxLayout()
        notice_line.addWidget(self.notice, 1)
        self.open_annotation_button = self._button(
            "Open scanned annotation", self._open_scanned_annotation
        )
        self.open_annotation_button.hide()
        notice_line.addWidget(self.open_annotation_button)
        layout.addLayout(notice_line)
        self.details = QtWidgets.QPlainTextEdit(self)
        self.details.setReadOnly(True)
        self.details.setAccessibleName(self._text("Details"))
        self.details.setMaximumHeight(155)
        self.details.hide()
        layout.addWidget(self.details)

        self._flush_timer = QtCore.QTimer(self)
        self._flush_timer.setInterval(100)
        self._flush_timer.timeout.connect(self._flush)

    def _build_filters(self):
        line = QtWidgets.QHBoxLayout()
        self.severity_filter = self._combo(
            [
                ("All severities", ""),
                *((title, value) for value, title in SEVERITIES.items()),
            ],
            "Severity",
        )
        self.rule_filter = self._input("Rule name or ID")
        self.image_filter = self._input("Relative image path")
        self.object_filter = self._input("Object label or ID")
        self.status_filter = self._combo(
            [
                ("Pending", "pending"),
                ("Ignored", "ignored"),
                ("All statuses", "all"),
            ],
            "Status",
        )
        for combo in (self.severity_filter, self.status_filter):
            combo.currentIndexChanged.connect(self._filters_changed)
        for field in (self.rule_filter, self.image_filter, self.object_filter):
            field.textChanged.connect(self._filters_changed)
        for control in (
            self.severity_filter,
            self.rule_filter,
            self.image_filter,
            self.object_filter,
            self.status_filter,
        ):
            line.addWidget(control)
        return line

    def _build_table(self):
        self.problem_model = ProblemModel(self._text, self)
        self.proxy = ProblemFilter(self)
        self.proxy.setSourceModel(self.problem_model)
        self.table = IssueTable(self)
        self.table.setModel(self.proxy)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.verticalHeader().hide()
        self.table.setWordWrap(False)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, QtCore.Qt.SortOrder.DescendingOrder)
        widths = (80, 195, 175, 165, 255, 95, 105)
        for column, width in enumerate(widths):
            self.table.setColumnWidth(column, width)
        self.table.doubleClicked.connect(self._activate_index)
        self.table.enter.connect(self._activate_index)
        self.table.selectionModel().currentChanged.connect(
            self._selection_changed
        )
        self.table.setContextMenuPolicy(
            QtCore.Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.table.customContextMenuRequested.connect(self._object_menu)
        return self.table

    def _restore(self):
        geometry = self._settings.value("inspector/geometry")
        if isinstance(geometry, QtCore.QByteArray):
            self.restoreGeometry(geometry)
        widths = self._settings.value("inspector/column_widths")
        if (
            isinstance(widths, list)
            and len(widths) == self.problem_model.columnCount()
        ):
            for index, width in enumerate(widths):
                if isinstance(width, int) and width > 0:
                    self.table.setColumnWidth(index, width)
        current = self.view.image_path or self.view.filename
        candidates = (
            self._settings.value("inspector/dataset", ""),
            self.view.output_dir,
            self.view.last_open_dir,
            Path(current).parent if current else None,
        )
        for root in candidates:
            if root and Path(root).is_dir():
                self.set_dataset(root)
                break

    def _choose_dataset(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            self._text("Choose annotation directory"),
            str(self.dataset or ""),
        )
        if path:
            self.set_dataset(path)

    def set_dataset(self, root):
        """Choose the directory containing annotations to scan."""
        root = Path(root).absolute()
        if self.is_scanning or not root.is_dir() or self.dataset == root:
            return
        if self.rule_dialog is not None:
            self.rule_dialog.reject()
        self.annotation_unloaded()
        self._reviewed_images.clear()
        self.dataset = root
        self.dataset_input.setText(str(root))
        self.dataset_input.setToolTip(str(root))
        self._session = ScanSession(root)
        self._batch_store = BatchStore(
            Path(get_work_directory())
            / "inspector-batches-v1"
            / f"{project_key(root)}.sqlite"
        )
        self._viewing_history = False
        self._clear_results()
        self.coverage = {}
        self.configuration = self._default_configuration
        self.engine = self._base_engine
        self._rule_store = ProjectRuleStore(self._settings, root, self.catalog)
        self._restore_batches()
        try:
            saved = self._rule_store.load()
            if saved is not None:
                self.engine = saved.engine(self.catalog)
                self.configuration = saved
        except (OSError, ValueError) as exc:
            self.notice.setText(
                f"{self._text('Could not load project rule settings.')} {exc}"
            )
            self.notice.show()
        self._settings.setValue("inspector/dataset", str(root))
        self._refresh_controls()
        self.annotation_loaded()

    def open_rule_configuration(self):
        """Open the rule configuration for the selected annotation directory."""
        if self.dataset is None or self.is_scanning:
            return
        if self.rule_dialog is None:
            self.rule_dialog = RuleConfigurationDialog(self)
            self.rule_dialog.finished.connect(self._rule_dialog_finished)
        self.rule_dialog.open()

    def _open_shape_id_manager(self):
        """Open the standalone Shape ID manager with the selected dataset."""
        if self.is_scanning:
            return
        self.view.open_shape_id_manager(dataset_root=self.dataset)

    def _rule_dialog_finished(self):
        self.rule_dialog.deleteLater()
        self.rule_dialog = None

    def save_rule_configuration(self, configuration, *, engine=None):
        """Persist the validated configuration before using it for scans."""
        if engine is None:
            engine = configuration.engine(self.catalog)
        self._rule_store.save(configuration)
        self.configuration = configuration
        self.engine = engine

    def create_scan_worker(self, engine, *, parent, **scope):
        """Use the selected project session and phase for a scan or trial."""
        return ScanWorker(
            self._session,
            engine,
            stage=self.stage.currentData(),
            parent=parent,
            **scope,
        )

    def _restore_batches(self):
        try:
            self._batch_records = self._batch_store.records()
        except (OSError, DatabaseError, ValueError, TypeError) as exc:
            self._batch_records = []
            self.scan_status.setText(
                f"{self._text('Could not read scan history.')} {exc}"
            )
        else:
            if not self._batch_records:
                self.scan_status.setText(
                    self._text("No scans for this dataset.")
                )
        self._populate_batches()
        self._browse_batch()

    def _populate_batches(self, *, select_latest=True):
        with QtCore.QSignalBlocker(self.batch_selector):
            self.batch_selector.clear()
            for record in self._batch_records:
                stage = self._text(
                    "Before editing"
                    if record.stage == "pre"
                    else "After editing"
                )
                date = datetime.fromisoformat(record.started_at).astimezone()
                label = f"{stage} · {date:%Y-%m-%d %H:%M:%S} · {record.batch_id[:8]}"
                self.batch_selector.addItem(label, record.batch_id)
            self.batch_selector.setCurrentIndex(
                0 if select_latest and self._batch_records else -1
            )

    def _browse_batch(self):
        index = self.batch_selector.currentIndex()
        if self.is_scanning or index < 0:
            return
        record = self._batch_records[index]
        try:
            files = self._batch_store.load_findings(record)
        except (
            OSError,
            DatabaseError,
            ValueError,
            CompressionError,
            KeyError,
            TypeError,
        ) as exc:
            self.scan_status.setText(
                f"{self._text('Could not read scan history.')} {exc}"
            )
            return
        self.annotation_unloaded()
        self._clear_results()
        self._viewing_history = index != 0
        self._titles = record.rule_titles
        for file in files:
            self._queue_file(file)
        self._flush()
        self._show_batch_summary(record)
        self.annotation_loaded()

    @staticmethod
    def _relative_path(path, root):
        try:
            return Path(os.path.relpath(path, root)).as_posix()
        except ValueError:
            return Path(path).as_posix()

    def current_trial_sample(self):
        """Take a detached JSON snapshot of the current canvas for trial use."""
        view = self.view
        if not view.filename or not view.image_path or view.image.isNull():
            return None
        annotation_path = Path(view.get_label_file())
        document = {
            "imagePath": self._relative_path(
                view.image_path, annotation_path.parent
            ),
            "imageWidth": view.image.width(),
            "imageHeight": view.image.height(),
            "shapes": [
                (
                    shape.copy() if shape.shape_type == "cuboid" else shape
                ).to_dict()
                for shape in view.canvas.shapes
                if shape.label
                not in (
                    AutoLabelingMode.OBJECT,
                    AutoLabelingMode.ADD,
                    AutoLabelingMode.REMOVE,
                )
            ],
        }
        annotation = replace(
            Annotation.from_json(json.dumps(document)),
            saved_source=read_annotation(annotation_path),
        )
        return ScanSample(
            self._relative_path(annotation_path, self.dataset),
            annotation,
            bool(view.dirty),
        )

    def annotation_changed(self, *, saved=False):
        """Debounce a committed edit or a successful native save."""
        if self._can_review():
            self._reviewed_images.add(self.view.image_path)
            self._schedule_review(publish=True, saved=saved)

    def annotation_loaded(self):
        """Initialize the new image or refresh it after returning to it."""
        if self._can_review() and self._pending_review is None:
            publish = (
                self.view.dirty
                or self.view.image_path in self._reviewed_images
            )
            self._schedule_review(publish=publish, saved=not self.view.dirty)

    def annotation_unloaded(self):
        """Drop pending work and any overlay for an abandoned draft."""
        self._review_timer.stop()
        self._pending_review = None
        self._live_review.reset()
        self.live_status.hide()
        self.problem_model.discard_draft()

    def _can_review(self):
        return (
            self.dataset is not None
            and not self._viewing_history
            and self.isVisible()
            and bool(self.view.image_path)
        )

    def _schedule_review(self, *, publish, saved):
        self._pending_review = (publish, saved)
        self._review_timer.start()

    def _review_image(self):
        if self._pending_review is None:
            return
        publish, saved = self._pending_review
        self._pending_review = None
        if not self._can_review():
            return
        if not self.view.filename:
            return
        path = Path(
            self._relative_path(self.view.get_label_file(), self.dataset)
        )
        if path.is_absolute() or path.drive or path.parts[:1] == ("..",):
            self.live_status.setText(
                self._text(
                    "The annotation is outside the selected dataset. Current image recheck skipped."
                )
            )
            self.live_status.show()
            return
        sample = self.current_trial_sample()
        if sample is None:
            return
        unsaved = not saved
        results = self._live_review.evaluate(
            sample.annotation, self.engine, saved=not unsaved
        )
        if publish:
            self._show_review(sample, results, unsaved)

    def _show_review(self, sample, results, unsaved):
        file = FileResult(
            sample.relative_path,
            results,
            sample.annotation.document["imagePath"],
            ambiguous_shape_ids(sample.annotation),
        )
        source = "Unsaved annotation" if unsaved else "Current image recheck"
        titles = {rule.id: rule.title for rule in self.engine.rules}
        rows = [
            (
                replace(row, source="Saved annotation")
                if row.rule_id == "json_structure"
                else row
            )
            for row in rows_for_file(self.dataset, file, titles, source=source)
        ]
        self.problem_model.apply_recheck(
            file.relative_path, rows, unsaved=unsaved
        )
        self.live_status.setText(
            f"{self._text(source)} · {sample.relative_path}"
        )
        self.live_status.setVisible(unsaved)

    def _clear_results(self):
        self._blocked_location = None
        self.open_annotation_button.hide()
        self._current = None
        self._history.clear()
        self._pending.clear()
        self.notice.hide()
        self.live_status.hide()
        self.problem_model.reset(IgnoreStore(self._settings, self.dataset))
        self._selection_changed()

    def start_scan(self):
        """Scan the selected dataset on the worker thread."""
        if not self._session or self.is_scanning:
            return
        self._viewing_history = False
        with QtCore.QSignalBlocker(self.batch_selector):
            self.batch_selector.setCurrentIndex(-1)
        self._clear_results()
        if self.view.dirty:
            self.annotation_changed()
        self.status_filter.setCurrentIndex(
            self.status_filter.findData("pending")
        )
        self._titles = {rule.id: rule.title for rule in self.engine.rules}
        self._worker = self.create_scan_worker(
            self.engine, parent=self, batch_store=self._batch_store
        )
        self._worker.progress.connect(self._scan_progress)
        self._worker.file_completed.connect(self._queue_file)
        self._worker.completed.connect(self._scan_completed)
        self._worker.failed.connect(self._scan_failed)
        self._worker.finished.connect(self._scan_finished)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.scan_status.setText(self._text("Scanning…"))
        self._flush_timer.start()
        self._refresh_controls()
        self._worker.start()

    def stop_scan(self):
        """Request cancellation without blocking either window."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.stop()
            self.scan_status.setText(self._text("Stopping…"))
            self.stop_button.setEnabled(False)
        elif self.rule_dialog is not None:
            self.rule_dialog.stop_trial()

    def _queue_file(self, file):
        self._pending.extend(rows_for_file(self.dataset, file, self._titles))

    def _flush(self):
        self.problem_model.append(self._pending)
        self._pending.clear()

    def _scan_progress(self, progress):
        self.progress.setRange(0, max(1, progress.files_total))
        self.progress.setValue(progress.files_completed)
        parts = [f"{progress.files_completed}/{progress.files_total}"]
        if progress.rule_title:
            parts.append(
                f"{self._text('rule')} {progress.rules_completed + 1}/{progress.rules_total} · {progress.rule_title}"
            )
        if progress.remaining_seconds is not None:
            parts.append(
                f"{self._text('remaining')} {progress.remaining_seconds:.0f} s"
            )
        self.scan_status.setText("  ·  ".join(parts))

    def _scan_completed(self, _batch):
        self._flush()
        record = self._worker.batch_record
        if self._worker.archive_error is None:
            self._batch_records = self._worker.history_records
            self._populate_batches()
        self._show_batch_summary(record)
        if self._worker.archive_error is not None:
            self.scan_status.setText(
                f"{self.scan_status.text()} · "
                f"{self._text('Could not save scan history.')} "
                f"{self._worker.archive_error}"
            )

    def _show_batch_summary(self, record):
        self.coverage = record.coverage
        if self.rule_dialog is not None:
            self.rule_dialog.refresh_batch_coverage()
        status = self._text(
            "Scan stopped" if record.cancelled else "Scan complete"
        )
        counts = Counter(record.rule_statuses.values())
        checked = counts[RuleStatus.PASS] + counts[RuleStatus.HIT]
        parts = [
            f"{status} {record.files_completed}/{record.files_total}",
            f"{self._text('Rules checked')} {checked}/{len(record.rule_titles)}",
            f"{self._text('Rules with findings')} {counts[RuleStatus.HIT]}",
            f"{self._text('Rules not executed')} {counts[RuleStatus.NOT_EXECUTED]}",
            f"{self._text('Rules not applicable')} {counts[RuleStatus.NOT_APPLICABLE]}",
            f"{self._text('Rules with errors')} {counts[RuleStatus.ERROR]}",
            f"{self._text('Findings')} {record.issue_count}",
        ]
        previous = record.comparison_baseline(self._batch_records)
        if previous is not None:
            delta = record.issue_count - previous.issue_count
            parts.append(
                f"{self._text('Findings versus before editing')} "
                f"{previous.batch_id[:8]} · "
                f"{previous.issue_count} → {record.issue_count} ({delta:+d})"
            )
        self.scan_status.setText("  ·  ".join(parts))

    def _scan_failed(self, reason):
        self.scan_status.setText(f"{self._text('Scan failed')} · {reason}")

    def _scan_finished(self):
        self._flush_timer.stop()
        self._flush()
        self._worker.deleteLater()
        self._worker = None
        self.progress.hide()
        self._refresh_controls()

    def _filters_changed(self):
        self.proxy.severity = self.severity_filter.currentData()
        self.proxy.status = self.status_filter.currentData()
        self.proxy.rule = self.rule_filter.text().strip().casefold()
        self.proxy.image = self.image_filter.text().strip().casefold()
        self.proxy.objects = self.object_filter.text().strip().casefold()
        self.proxy.object_id = (
            self._exact_object
            if self.object_filter.text() == self._exact_object
            else None
        )
        self.proxy.invalidateFilter()
        self._selection_changed()

    def _object_menu(self, position):
        row = self._row(self.table.indexAt(position))
        ids = row.stable_ids if row else None
        if not ids:
            return
        menu = QtWidgets.QMenu(self)
        for ref in row.references:
            action = menu.addAction(
                f"{self._text('Filter by object')} · {ref.label or ref.shape_id}"
            )
            action.setData(ref.shape_id)
        chosen = menu.exec(self.table.viewport().mapToGlobal(position))
        if chosen:
            self._exact_object = chosen.data()
            self.object_filter.setText(self._exact_object)
            self._filters_changed()

    def _row(self, proxy_index):
        source = self.proxy.mapToSource(proxy_index)
        return (
            self.problem_model.rows[source.row()] if source.isValid() else None
        )

    def _selection_changed(self):
        row = self._row(self.table.currentIndex())
        ignored = self.problem_model.ignored
        restored = (
            row is not None and ignored is not None and ignored.reason(row)
        )
        self.ignore_button.setText(
            self._text("Restore" if restored else "Ignore…")
        )
        self.ignore_button.setEnabled(
            row is not None and row.stable_ids is not None
        )
        if not row:
            self.details.clear()
            return
        lines = [row.issue.reason]
        if row.references:
            lines.append(f"{self._text('Objects')} · {row.object_text}")
        if row.coverage_reason:
            lines.append(row.coverage_reason)
        for branch in row.issue.branches:
            lines.append(
                f"\n{branch.name} · {self._text(SEVERITIES[branch.severity])}"
            )
            for heading, values in (
                ("Actual", branch.metrics),
                ("Thresholds", branch.thresholds),
            ):
                evidence = ", ".join(
                    f"{name} = {value:g}" for name, value in values
                )
                lines.append(f"{self._text(heading)} · {evidence}")
        if row.issue.suggested_owners:
            owners = ", ".join(
                f"{ref.label} [{ref.shape_id or '—'}]"
                for ref in row.issue.suggested_owners
            )
            lines.append(f"\n{self._text('Suggested owners')} · {owners}")
        self.details.setPlainText("\n".join(lines))

    def _toggle_details(self, expanded):
        self.details_toggle.setArrowType(
            QtCore.Qt.ArrowType.DownArrow
            if expanded
            else QtCore.Qt.ArrowType.RightArrow
        )
        self.details.setVisible(expanded)

    def _toggle_ignore(self):
        index = self.proxy.mapToSource(self.table.currentIndex())
        if not index.isValid():
            return
        row = self.problem_model.rows[index.row()]
        if self.problem_model.ignored.reason(row):
            self.problem_model.set_reason(index, None)
        else:
            labels = {
                self._text(title): reason
                for reason, title in IGNORE_REASONS.items()
            }
            label, accepted = QtWidgets.QInputDialog.getItem(
                self,
                self._text("Ignore…"),
                self._text("Reason for ignoring"),
                list(labels),
                0,
                False,
            )
            if accepted:
                self.problem_model.set_reason(index, labels[label])
        self.proxy.invalidateFilter()
        self._selection_changed()
        self.table.setFocus()

    def _activate_index(self, index):
        row = self._row(index)
        if row is not None and self._navigate(row):
            self._remember_location(row)

    def _remember_location(self, row):
        if self._current is not None and self._current != row:
            self._history.append(self._current)
        self._current = row
        self._refresh_controls()

    def _open_scanned_annotation(self):
        row = self._blocked_location
        if row is not None and self._navigate(
            row, use_scanned_annotation=True
        ):
            self._remember_location(row)

    def _navigate(self, row, *, use_scanned_annotation=False):
        success, reason = navigate(
            self.view,
            self.dataset,
            row,
            use_scanned_annotation=use_scanned_annotation,
        )
        can_open = reason == OUTPUT_MISMATCH or (
            not success
            and use_scanned_annotation
            and row == self._blocked_location
        )
        self._blocked_location = row if can_open else None
        self.open_annotation_button.setVisible(can_open)
        self.notice.setText(self._text(reason) if reason else "")
        self.notice.setVisible(bool(reason))
        self.raise_()
        self.activateWindow()
        self.table.setFocus()
        return success

    def go_back(self):
        """Return to the previous successful Inspector location."""
        if not self._history:
            return
        row = self._history[-1]
        if self._navigate(row, use_scanned_annotation=True):
            self._current = self._history.pop()
            position = next(
                (
                    index
                    for index, current in enumerate(self.problem_model.rows)
                    if current == row
                    or (
                        current.annotation == row.annotation
                        and row.ignore_key is not None
                        and current.ignore_key == row.ignore_key
                    )
                ),
                -1,
            )
            source = self.problem_model.index(position, 0)
            index = self.proxy.mapFromSource(source)
            if index.isValid():
                self.table.setCurrentIndex(index)
            self._refresh_controls()

    def _refresh_controls(self):
        scanning = self.is_scanning
        self.choose_button.setEnabled(not scanning)
        self.batch_selector.setEnabled(
            bool(self._batch_records) and not scanning
        )
        self.stage.setEnabled(not scanning)
        self.start_button.setEnabled(self.dataset is not None and not scanning)
        self.shape_id_button.setEnabled(not scanning)
        self.config_button.setEnabled(
            self.dataset is not None and not scanning
        )
        self.stop_button.setEnabled(scanning)
        self.back_button.setEnabled(bool(self._history))
        self._selection_changed()

    def keyPressEvent(self, event):
        """Close with Escape using the ordinary persisted window-close path."""
        if event.key() == QtCore.Qt.Key.Key_Escape:
            self.close()
            event.accept()
        else:
            super().keyPressEvent(event)

    def showEvent(self, event):
        """Prepare live review when Inspector becomes visible."""
        super().showEvent(event)
        self.annotation_loaded()

    def closeEvent(self, event):
        """Remember layout and request a non-blocking stop on close."""
        self._settings.setValue("inspector/geometry", self.saveGeometry())
        self._settings.setValue(
            "inspector/column_widths",
            [
                self.table.columnWidth(index)
                for index in range(self.problem_model.columnCount())
            ],
        )
        self._settings.sync()
        self.annotation_unloaded()
        self.stop_scan()
        if self.rule_dialog is not None:
            self.rule_dialog.reject()
        super().closeEvent(event)
