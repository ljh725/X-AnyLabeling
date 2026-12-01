"""Independent dialog and worker for batch Shape unique ID assignment."""

from __future__ import annotations

import os
from pathlib import Path
from threading import Event
from time import monotonic

from PyQt6 import QtCore, QtWidgets

from anylabeling.annotation_schema import SHAPE_ID_FIELD
from anylabeling.services.shape_identity_batch import (
    ShapeIdentityBatchOptions,
    ShapeIdentityBatchReport,
    backfill_shape_identities,
    validate_id_field,
)
from anylabeling.views.labeling.utils.style import get_dialog_style

_ZH = {
    "Shape ID Manager": "对象唯一 ID 管理",
    "Assign persistent unique IDs to annotation shapes": (
        "为标注对象批量生成或补全持久化唯一 ID"
    ),
    "Annotation directory": "标注目录",
    "Browse…": "浏览…",
    "Choose annotation directory": "选择标注目录",
    "Unique ID Parameters": "唯一 ID 参数",
    "ID field name": "ID 字段名",
    "Default": "恢复默认",
    "Include subdirectories": "包含子目录",
    "Repair empty or invalid IDs": "修复空值或无效 ID",
    "Repair duplicate IDs within each file": "修复同文件内重复 ID",
    "Existing valid unique IDs are skipped; unchanged files are not rewritten.": (
        "已有合法唯一 ID 的对象将被跳过；无需修改的文件不会重写。"
    ),
    "Assign Unique IDs": "补全唯一 ID",
    "Stop": "停止",
    "Close": "关闭",
    "Choose an annotation directory to process.": "请选择要处理的标注目录。",
    "Shape ID field name must not be empty.": "ID 字段名不能为空。",
    "Use an ID field name that is not a built-in shape field.": (
        "请选择其他 ID 字段名，内置标注字段不可用。"
    ),
    "Stop the Inspector scan before assigning IDs.": (
        "请先停止 Inspector 扫描，再补全唯一 ID。"
    ),
    "Processing…": "正在处理…",
    "Stopping…": "正在停止…",
    "updated": "已更新",
    "IDs assigned": "已补全 ID",
    "Stopped": "已停止",
    "Complete": "已完成",
    "Completed with errors": "已完成，部分项目出错",
    "Failed": "失败",
    "Scanned": "扫描",
    "Updated": "更新",
    "Unchanged": "未修改",
    "Skipped/Errors": "跳过/异常",
    "Errors": "异常明细",
    "Could not reload the current annotation.": "未能重新加载当前标注。",
    "{count} more errors": "另有 {count} 项异常",
}


def shape_id_text(language: str | None, source: str) -> str:
    """Resolve UI text for the Shape ID manager in the active language."""
    if language == "zh_CN":
        return _ZH.get(source, source)
    return QtCore.QCoreApplication.translate("ShapeIdentityDialog", source)


def _path_key(path: Path | str) -> str:
    return os.path.normcase(os.path.realpath(path))


def _is_under_root(path: Path, root: Path, *, recursive: bool) -> bool:
    resolved_path = Path(os.path.realpath(path))
    resolved_root = Path(os.path.realpath(root))
    if recursive:
        try:
            resolved_path.relative_to(resolved_root)
            return True
        except ValueError:
            return False
    return resolved_path.parent == resolved_root


class ShapeIdentityWorker(QtCore.QThread):
    """Run batch Shape ID assignment on a background thread."""

    progress = QtCore.pyqtSignal(object)
    completed = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)

    def __init__(
        self,
        root: Path,
        options: ShapeIdentityBatchOptions,
        *,
        parent=None,
    ):
        super().__init__(parent)
        self._root = root
        self._options = options
        self._stop = Event()

    def stop(self):
        """Signal cooperative cancellation."""
        self._stop.set()

    def run(self):
        """Execute batch Shape ID assignment and emit throttled progress."""
        latest_progress = None
        emitted_progress = None
        last_emitted = 0.0

        def report_progress(progress):
            nonlocal latest_progress, emitted_progress, last_emitted
            latest_progress = progress
            now = monotonic()
            if (
                progress.files_completed == 0
                or progress.files_completed == progress.files_total
                or now - last_emitted >= 0.05
            ):
                self.progress.emit(progress)
                emitted_progress = progress
                last_emitted = now

        try:
            report = backfill_shape_identities(
                self._root,
                options=self._options,
                on_progress=report_progress,
                cancelled=self._stop.is_set,
            )
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return

        if (
            latest_progress is not None
            and latest_progress is not emitted_progress
        ):
            self.progress.emit(latest_progress)
        self.completed.emit(report)


class ShapeIdentityDialog(QtWidgets.QDialog):
    """Standalone dialog for assigning persistent unique IDs to shapes."""

    batch_completed = QtCore.pyqtSignal(object)

    def __init__(self, view=None, *, dataset_root=None, parent=None):
        super().__init__(
            parent or (view.window() if view is not None else None),
            QtCore.Qt.WindowType.Window,
        )
        self.view = view
        self._language = (
            view._config.get("language")
            if view is not None and hasattr(view, "_config")
            else None
        )
        self._worker: ShapeIdentityWorker | None = None
        self._stopping = False
        self._close_when_finished = False
        self.last_report: ShapeIdentityBatchReport | None = None
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(self._text("Shape ID Manager"))
        self.setStyleSheet(get_dialog_style())
        self.resize(560, 420)
        self._build_ui()
        self.set_directory(
            dataset_root if dataset_root is not None else self._default_root()
        )
        self._refresh_controls()

    @property
    def is_running(self) -> bool:
        """Return whether a batch ID assignment worker is currently active."""
        return self._worker is not None

    def _text(self, source: str) -> str:
        return shape_id_text(self._language, source)

    def _default_root(self) -> str:
        if self.view is None:
            return ""
        candidates = (
            getattr(self.view, "output_dir", None),
            (
                Path(self.view.get_label_file()).parent
                if getattr(self.view, "filename", None)
                else None
            ),
            (
                Path(self.view.image_path).parent
                if getattr(self.view, "image_path", None)
                else None
            ),
            getattr(self.view, "last_open_dir", None),
        )
        for candidate in candidates:
            if candidate and Path(candidate).is_dir():
                return str(Path(candidate).absolute())
        return ""

    def set_directory(self, root: Path | str | None):
        """Set the target annotation directory when idle."""
        if self.is_running or not root:
            return
        self.directory_input.setText(str(Path(root).absolute()))

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        dir_label = QtWidgets.QLabel(self._text("Annotation directory"), self)
        dir_row = QtWidgets.QHBoxLayout()
        self.directory_input = QtWidgets.QLineEdit(self)
        self.directory_input.setPlaceholderText(
            self._text("Annotation directory")
        )
        self.directory_input.textChanged.connect(self._refresh_controls)
        self.browse_button = QtWidgets.QPushButton(self._text("Browse…"), self)
        self.browse_button.setAutoDefault(False)
        self.browse_button.clicked.connect(self._choose_directory)
        dir_row.addWidget(self.directory_input, 1)
        dir_row.addWidget(self.browse_button)
        layout.addWidget(dir_label)
        layout.addLayout(dir_row)

        params_group = QtWidgets.QGroupBox(
            self._text("Unique ID Parameters"), self
        )
        params_layout = QtWidgets.QVBoxLayout(params_group)
        params_layout.setSpacing(8)

        field_row = QtWidgets.QHBoxLayout()
        field_label = QtWidgets.QLabel(
            self._text("ID field name"), params_group
        )
        self.id_field_input = QtWidgets.QLineEdit(SHAPE_ID_FIELD, params_group)
        self.id_field_input.textChanged.connect(self._refresh_controls)
        self.reset_field_button = QtWidgets.QPushButton(
            self._text("Default"), params_group
        )
        self.reset_field_button.setAutoDefault(False)
        self.reset_field_button.clicked.connect(
            lambda: self.id_field_input.setText(SHAPE_ID_FIELD)
        )
        field_row.addWidget(field_label)
        field_row.addWidget(self.id_field_input, 1)
        field_row.addWidget(self.reset_field_button)
        params_layout.addLayout(field_row)

        self.recursive_checkbox = QtWidgets.QCheckBox(
            self._text("Include subdirectories"), params_group
        )
        self.recursive_checkbox.setChecked(True)
        self.repair_invalid_checkbox = QtWidgets.QCheckBox(
            self._text("Repair empty or invalid IDs"), params_group
        )
        self.repair_invalid_checkbox.setChecked(True)
        self.repair_duplicates_checkbox = QtWidgets.QCheckBox(
            self._text("Repair duplicate IDs within each file"), params_group
        )
        self.repair_duplicates_checkbox.setChecked(True)
        hint_label = QtWidgets.QLabel(
            self._text(
                "Existing valid unique IDs are skipped; "
                "unchanged files are not rewritten."
            ),
            params_group,
        )
        hint_label.setWordWrap(True)

        params_layout.addWidget(self.recursive_checkbox)
        params_layout.addWidget(self.repair_invalid_checkbox)
        params_layout.addWidget(self.repair_duplicates_checkbox)
        params_layout.addWidget(hint_label)
        layout.addWidget(params_group)

        self.progress = QtWidgets.QProgressBar(self)
        self.progress.hide()
        self.status_label = QtWidgets.QLabel(
            self._text("Choose an annotation directory to process."), self
        )
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.progress)
        layout.addWidget(self.status_label)

        self.summary_output = QtWidgets.QPlainTextEdit(self)
        self.summary_output.setReadOnly(True)
        self.summary_output.setMaximumHeight(130)
        self.summary_output.hide()
        layout.addWidget(self.summary_output)

        actions = QtWidgets.QHBoxLayout()
        actions.addStretch()
        self.run_button = QtWidgets.QPushButton(
            self._text("Assign Unique IDs"), self
        )
        self.run_button.setAutoDefault(False)
        self.run_button.clicked.connect(self.start_run)
        self.stop_button = QtWidgets.QPushButton(self._text("Stop"), self)
        self.stop_button.setAutoDefault(False)
        self.stop_button.clicked.connect(self.stop_run)
        self.close_button = QtWidgets.QPushButton(self._text("Close"), self)
        self.close_button.setAutoDefault(False)
        self.close_button.clicked.connect(self.close)
        actions.addWidget(self.run_button)
        actions.addWidget(self.stop_button)
        actions.addWidget(self.close_button)
        layout.addLayout(actions)

    def _choose_directory(self):
        chosen = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            self._text("Choose annotation directory"),
            self.directory_input.text().strip() or "",
        )
        if chosen:
            self.set_directory(chosen)

    def current_options(self) -> ShapeIdentityBatchOptions:
        """Return the active independent parameter configuration."""
        return ShapeIdentityBatchOptions(
            id_field=self.id_field_input.text().strip(),
            repair_invalid=self.repair_invalid_checkbox.isChecked(),
            repair_duplicates=self.repair_duplicates_checkbox.isChecked(),
            recursive=self.recursive_checkbox.isChecked(),
        )

    def _refresh_controls(self):
        running = self.is_running
        has_dir = bool(self.directory_input.text().strip())
        has_field = bool(self.id_field_input.text().strip())
        self.directory_input.setEnabled(not running)
        self.browse_button.setEnabled(not running)
        self.id_field_input.setEnabled(not running)
        self.reset_field_button.setEnabled(not running)
        self.recursive_checkbox.setEnabled(not running)
        self.repair_invalid_checkbox.setEnabled(not running)
        self.repair_duplicates_checkbox.setEnabled(not running)
        self.run_button.setEnabled(not running and has_dir and has_field)
        self.stop_button.setEnabled(running and not self._stopping)

    def _prepare_open_file(self, root: Path, recursive: bool) -> bool:
        view = self.view
        if view is None or not view.filename:
            return True
        label_path = Path(view.get_label_file())
        if (
            not _is_under_root(label_path, root, recursive=recursive)
            or not label_path.is_file()
        ):
            return True
        if not view.may_continue():
            return False
        # The normal Discard path leaves the draft alive until the next load.
        return not view.dirty or view.load_file(
            view.filename, annotation_path=label_path
        )

    def start_run(self):
        """Validate parameters and run batch ID assignment in a worker."""
        if self.is_running:
            return
        raw_dir = self.directory_input.text().strip()
        root = Path(raw_dir).absolute() if raw_dir else None
        if root is None:
            self.status_label.setText(
                self._text("Choose an annotation directory to process.")
            )
            return
        options = self.current_options()
        try:
            validate_id_field(options.id_field)
        except ValueError as exc:
            self.status_label.setText(self._text(str(exc)))
            return
        inspector = getattr(self.view, "inspector_window", None)
        if inspector is not None and inspector.is_scanning:
            self.status_label.setText(
                self._text("Stop the Inspector scan before assigning IDs.")
            )
            return
        if not self._prepare_open_file(root, options.recursive):
            return

        self.last_report = None
        self.summary_output.clear()
        self.summary_output.hide()
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status_label.setText(self._text("Processing…"))

        self._worker = ShapeIdentityWorker(root, options, parent=self)
        self._worker.progress.connect(self._on_progress)
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()
        self._refresh_controls()

    def stop_run(self):
        """Request cooperative stop of the running worker."""
        if self._worker is not None and not self._stopping:
            self._stopping = True
            self._worker.stop()
            self.status_label.setText(self._text("Stopping…"))
            self.stop_button.setEnabled(False)

    def _on_progress(self, progress):
        self.progress.setRange(0, max(1, progress.files_total))
        self.progress.setValue(progress.files_completed)
        if self._stopping:
            return
        self.status_label.setText(
            f"{self._text('Processing…')} "
            f"{progress.files_completed}/{progress.files_total} "
            f"· {self._text('updated')} {progress.files_updated} "
            f"· {self._text('IDs assigned')} {progress.ids_assigned}"
        )

    def _sync_open_view(self, report: ShapeIdentityBatchReport) -> bool:
        view = self.view
        if view is None or not view.filename or view.dirty:
            return True
        current_label = view.get_label_file()
        current_key = _path_key(current_label)
        if any(
            os.path.normcase(item.path) == current_key
            for item in report.updated_changes
        ):
            return view.load_file(view.filename, annotation_path=current_label)
        return True

    def _on_completed(self, report: ShapeIdentityBatchReport):
        self.last_report = report
        if report.cancelled:
            state = self._text("Stopped")
        elif report.errors:
            state = self._text("Completed with errors")
        else:
            state = self._text("Complete")
        summary = (
            f"{state} · "
            f"{self._text('Scanned')} {report.files_scanned}/{report.files_total} · "
            f"{self._text('Updated')} {report.files_updated} · "
            f"{self._text('Unchanged')} {report.files_unchanged} · "
            f"{self._text('IDs assigned')} {report.ids_assigned} · "
            f"{self._text('Skipped/Errors')} {report.files_skipped}"
        )
        if not self._sync_open_view(report):
            summary += (
                f" · {self._text('Could not reload the current annotation.')}"
            )
        self.status_label.setText(summary)
        if report.errors:
            lines = [f"{self._text('Errors')}:"]
            lines.extend(
                f"- {rel}: {message}" for rel, message in report.errors[:50]
            )
            if len(report.errors) > 50:
                lines.append(
                    self._text("{count} more errors").format(
                        count=len(report.errors) - 50
                    )
                )
            self.summary_output.setPlainText("\n".join(lines))
            self.summary_output.show()
        self.batch_completed.emit(report)

    def _on_failed(self, reason: str):
        self.status_label.setText(f"{self._text('Failed')} · {reason}")

    def _on_finished(self):
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        self._stopping = False
        self.progress.hide()
        self._refresh_controls()
        if self._close_when_finished:
            self._close_when_finished = False
            self.close()

    def reject(self):
        """Handle Escape without destroying an active worker."""
        if self.is_running:
            self._close_when_finished = True
            self.stop_run()
            return
        super().reject()

    def closeEvent(self, event):
        """Stop active worker cleanly before closing the dialog."""
        if self.is_running:
            self.reject()
            event.ignore()
            return
        super().closeEvent(event)
