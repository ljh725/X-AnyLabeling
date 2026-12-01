"""Expose Inspector dataset scans to Qt through a background thread."""

from sqlite3 import Error as DatabaseError
from threading import Event
from time import monotonic

from PyQt6.QtCore import QThread, pyqtSignal

from .batch_store import BatchRecord


class ScanWorker(QThread):
    """Run one scan and relay results, progress or failure to the caller."""

    progress = pyqtSignal(object)
    file_completed = pyqtSignal(object)
    completed = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(
        self,
        session,
        engine,
        *,
        stage="pre",
        limit=None,
        sample=None,
        batch_store=None,
        parent=None,
    ):
        super().__init__(parent)
        self._session = session
        self._engine = engine
        self._stage = stage
        self._limit = limit
        self._sample = sample
        self._batch_store = batch_store
        self._stop = Event()
        self.batch_record = None
        self.history_records = None
        self.archive_error = None

    def stop(self):
        """Request a stop without blocking the Qt event loop."""
        self._stop.set()

    def run(self):
        """Scan the dataset and always emit the last committed progress."""
        latest_progress = None
        emitted_progress = None
        last_emitted = 0.0
        emitted_rule = False

        def report(progress):
            nonlocal latest_progress, emitted_progress, last_emitted, emitted_rule
            latest_progress = progress
            now = monotonic()
            first_rule = not emitted_rule and progress.rule_id is not None
            if first_rule or now - last_emitted >= 0.05:
                self.progress.emit(progress)
                emitted_progress = progress
                last_emitted = now
                emitted_rule |= progress.rule_id is not None

        try:
            batch = self._session.scan(
                self._engine,
                stage=self._stage,
                on_progress=report,
                on_file=self.file_completed.emit,
                cancelled=self._stop.is_set,
                limit=self._limit,
                sample=self._sample,
            )
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        if latest_progress is not emitted_progress:
            self.progress.emit(latest_progress)
        if self._batch_store is not None:
            self.batch_record = BatchRecord.from_scan(
                batch, self._engine.rules
            )
            try:
                self.history_records = self._batch_store.save(
                    batch, self.batch_record
                )
            except (OSError, ValueError, DatabaseError) as exc:
                self.archive_error = str(exc)
        self.completed.emit(batch)
