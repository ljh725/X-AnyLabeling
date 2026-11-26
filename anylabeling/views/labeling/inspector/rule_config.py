"""Inspector rule configuration panel and isolated trial results."""

from collections import Counter
from pathlib import Path

from PyQt6 import QtCore, QtWidgets

from anylabeling.services.inspection.configuration import RuleConfiguration
from anylabeling.services.inspection.engine import RuleStatus

from .results import rows_for_file
from .rule_controls import ParameterForm

_SCOPES = {
    "file": "Annotation file",
    "shape": "Shape",
    "group": "Group",
    "pair": "Shape pair",
    "image": "Image",
}
_STATUS = {
    RuleStatus.PASS: "Passed",
    RuleStatus.HIT: "Hit",
    RuleStatus.NOT_EXECUTED: "Not executed",
    RuleStatus.NOT_APPLICABLE: "Not applicable",
    RuleStatus.ERROR: "Error",
}
_ROLE = QtCore.Qt.ItemDataRole.UserRole


def rule_coverage(batch):
    """Summarize observed rule statuses and skip reasons without retaining files."""
    summaries = {rule_id: (Counter(), Counter()) for rule_id in batch.rule_ids}
    skipped = {
        RuleStatus.NOT_EXECUTED,
        RuleStatus.NOT_APPLICABLE,
        RuleStatus.ERROR,
    }
    for file in batch.files:
        for result in file.results:
            counts, reasons = summaries[result.rule_id]
            counts[result.status] += 1
            if result.status in skipped and result.reason:
                reasons[result.status, result.reason] += 1
    return summaries


class RuleConfigurationDialog(QtWidgets.QDialog):
    """Edit a project draft, preview it on samples and commit on Save."""

    def __init__(self, inspector):
        super().__init__(inspector)
        self.inspector = inspector
        self.catalog = inspector.catalog
        self._rules = {rule.id: rule for rule in self.catalog.rules}
        self._draft = inspector.configuration
        self._coverage = inspector.coverage
        self._forms = {}
        self._items = {}
        self._worker = None
        self._trial_label = ""
        self._deferred_close = None
        self.last_trial = None
        self.form = None
        self.shared_form = None
        self.setWindowTitle(self._text("Rule configuration"))
        self.resize(960, 680)
        self._build()
        self._set_draft(self._draft)
        self._refresh_controls()

    @property
    def is_running(self):
        """Return whether a trial still owns a worker."""
        return self._worker is not None

    def _text(self, source):
        return self.inspector._text(source)

    def _button(self, label, slot):
        button = QtWidgets.QPushButton(self._text(label), self)
        button.clicked.connect(slot)
        button.setAutoDefault(False)
        return button

    def _build(self):
        layout = QtWidgets.QVBoxLayout(self)
        controls = QtWidgets.QHBoxLayout()
        self.presets = QtWidgets.QComboBox(self)
        self.presets.addItem(self._text("Choose a preset"), None)
        for preset in self.catalog.presets:
            self.presets.addItem(preset.name, preset.id)
        self.preset_button = self._button("Apply preset", self._apply_preset)
        self.presets.currentIndexChanged.connect(self._refresh_controls)
        self.import_button = self._button("Import YAML…", self._choose_import)
        self.export_button = self._button("Export YAML…", self._choose_export)
        controls.addWidget(self.presets)
        controls.addWidget(self.preset_button)
        controls.addStretch()
        controls.addWidget(self.import_button)
        controls.addWidget(self.export_button)
        layout.addLayout(controls)

        layout.addWidget(self._build_editors(), 1)
        trial = QtWidgets.QHBoxLayout()
        self.trial_current_button = self._button(
            "Try current image", self._trial_current
        )
        self.trial_first_button = self._button(
            "Try first N annotations", self._trial_first
        )
        self.sample_count = QtWidgets.QSpinBox(self)
        self.sample_count.setRange(1, 2147483647)
        self.sample_count.setValue(10)
        self.sample_count.setAccessibleName(self._text("Sample count"))
        self.stop_button = self._button("Stop", self.stop_trial)
        for widget in (
            self.trial_current_button,
            self.trial_first_button,
            self.sample_count,
            self.stop_button,
        ):
            trial.addWidget(widget)
        trial.addStretch()
        layout.addLayout(trial)

        self.trial_output = QtWidgets.QPlainTextEdit(self)
        self.trial_output.setReadOnly(True)
        self.trial_output.setAccessibleName(self._text("Trial results"))
        self.trial_output.setMaximumHeight(132)
        self.trial_output.hide()
        layout.addWidget(self.trial_output)
        self.message = QtWidgets.QLabel(self)
        self.message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)

        actions = QtWidgets.QHBoxLayout()
        actions.addStretch()
        self.save_button = self._button("Save", self._save)
        self.cancel_button = self._button("Cancel", self.reject)
        actions.addWidget(self.save_button)
        actions.addWidget(self.cancel_button)
        layout.addLayout(actions)

    def _build_editors(self):
        split = QtWidgets.QSplitter(self)
        self.rule_list = QtWidgets.QListWidget(split)
        self.rule_list.setAccessibleName(self._text("Rules"))
        self.rule_list.setMinimumWidth(220)
        self.rule_list.currentItemChanged.connect(self._select)
        right = QtWidgets.QWidget(split)
        content = QtWidgets.QVBoxLayout(right)
        content.setContentsMargins(0, 0, 0, 0)
        self.rule_info = QtWidgets.QPlainTextEdit(right)
        self.rule_info.setReadOnly(True)
        self.rule_info.setAccessibleName(self._text("Rule information"))
        self.rule_info.setMaximumHeight(150)
        content.addWidget(self.rule_info)
        self.shared_toggle = QtWidgets.QToolButton(right)
        self.shared_toggle.setText(self._text("Shared parameters"))
        self.shared_toggle.setCheckable(True)
        self.shared_toggle.toggled.connect(self._show_shared)
        content.addWidget(
            self.shared_toggle, 0, QtCore.Qt.AlignmentFlag.AlignLeft
        )
        scroll = QtWidgets.QScrollArea(right)
        scroll.setWidgetResizable(True)
        self.form_box = QtWidgets.QVBoxLayout()
        self.form_box.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
        self.form_host = QtWidgets.QWidget(scroll)
        self.form_host.setLayout(self.form_box)
        scroll.setWidget(self.form_host)
        content.addWidget(scroll)
        split.setStretchFactor(1, 1)
        split.setSizes([255, 670])
        return split

    def _set_draft(self, draft):
        previous = self.rule_list.currentItem()
        selected = (
            previous.data(_ROLE) if previous else next(iter(self._rules))
        )
        for form in [*self._forms.values(), self.shared_form]:
            if form is not None:
                form.hide()
                self.form_box.removeWidget(form)
                form.deleteLater()
        self._draft = draft
        self._forms.clear()
        self._items.clear()
        self.form = None
        shared = self.catalog.shared_parameters
        self.shared_form = ParameterForm(
            shared, draft.shared_settings, self._text, self
        )
        self.form_box.addWidget(self.shared_form)
        self._show_shared(self.shared_toggle.isChecked())
        with QtCore.QSignalBlocker(self.rule_list):
            self.rule_list.clear()
            for rule in self.catalog.rules:
                item = QtWidgets.QListWidgetItem(rule.title, self.rule_list)
                item.setData(_ROLE, rule.id)
                item.setFlags(
                    item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable
                )
                state = (
                    QtCore.Qt.CheckState.Checked
                    if draft.rules[rule.id]["enabled"]
                    else QtCore.Qt.CheckState.Unchecked
                )
                item.setCheckState(state)
                self._items[rule.id] = item
            self._update_rule_labels()
        self.select_rule(selected)

    def _show_shared(self, visible):
        if self.shared_form is not None:
            self.shared_form.setVisible(visible)

    def select_rule(self, rule_id):
        """Select a declaration and give its editors the available space."""
        self.rule_list.setCurrentItem(self._items[rule_id])

    def _select(self, item, _previous=None):
        if self.form is not None:
            self.form.hide()
        if item is None:
            return
        name = item.data(_ROLE)
        rule = self._rules[name]
        if name not in self._forms:
            specs = {
                key: spec
                for key, spec in rule.params.items()
                if not spec.get("shared")
            }
            self._forms[name] = ParameterForm(
                specs, self._draft.rules[name], self._text, self
            )
            self.form_box.addWidget(self._forms[name])
        self.form = self._forms[name]
        self.form.show()
        self._show_rule_info(rule)

    def _update_rule_labels(self):
        for name, item in self._items.items():
            counts, _ = self._coverage.get(name, ({}, {}))
            recent = " / ".join(
                f"{self._text(_STATUS[status])} {count}"
                for status, count in counts.items()
            )
            title = f"{self._rules[name].title} ({name})"
            item.setText(f"{title}\n{recent}" if recent else title)

    def _show_rule_info(self, rule):
        counts, reasons = self._coverage.get(rule.id, ({}, {}))
        scope = self._text(_SCOPES.get(rule.scope, rule.scope))
        lines = [f"{self._text('Checks')} · {scope}", *rule.checks]
        for label, required in (
            ("Required settings", rule.requires_config),
            ("Required sources", rule.requires_source),
            ("Required data", rule.requires_data),
        ):
            if required:
                lines.append(f"{self._text(label)} · {', '.join(required)}")
        if rule.notes:
            lines.append(rule.notes)
        lines.append("")
        if counts:
            lines.append(self._text("Latest run"))
            lines.extend(
                f"{self._text(_STATUS[status])} {count}"
                for status, count in counts.items()
            )
            lines.extend(
                f"{self._text(_STATUS[status])} · {reason} ({count})"
                for (status, reason), count in reasons.items()
            )
        else:
            lines.append(self._text("No results for this rule yet."))
        self.rule_info.setPlainText("\n".join(lines))

    def _configuration(self):
        rules = {}
        for name, values in self._draft.rules.items():
            enabled = (
                self._items[name].checkState() == QtCore.Qt.CheckState.Checked
            )
            edits = self._forms[name].values() if name in self._forms else {}
            rules[name] = values | edits | {"enabled": enabled}
        return RuleConfiguration.compile(
            self.catalog, rules, self.shared_form.values()
        )

    def _apply_preset(self):
        preset = self.presets.currentData()
        if preset is None:
            return
        try:
            configuration, _ = self._configuration()
            draft = configuration.apply_preset(self.catalog, preset)
        except ValueError as exc:
            self._show_message(str(exc))
            return
        self._set_draft(draft)
        self._show_message("")

    def _show_message(self, message):
        self.message.setText(message)
        self.message.setVisible(bool(message))

    def _choose_import(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, self._text("Import YAML…"), "", "YAML (*.yaml *.yml)"
        )
        if path:
            self.import_configuration(path)

    def import_configuration(self, path):
        """Validate a YAML file before replacing the unsaved draft."""
        try:
            data = Path(path).read_text(encoding="utf-8-sig")
            config = RuleConfiguration.from_yaml(self.catalog, data)
        except (OSError, ValueError) as exc:
            self._show_message(str(exc))
            return False
        self._set_draft(config)
        self._show_message("")
        return True

    def _choose_export(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            self._text("Export YAML…"),
            "inspector-rules.yaml",
            "YAML (*.yaml *.yml)",
        )
        if path:
            self.export_configuration(path)

    def export_configuration(self, path):
        """Write a valid UTF-8 draft YAML atomically."""
        try:
            configuration, _ = self._configuration()
            data = configuration.to_yaml().encode("utf-8")
            target = QtCore.QSaveFile(str(path))
            if not target.open(QtCore.QIODevice.OpenModeFlag.WriteOnly):
                raise OSError(target.errorString())
            if target.write(data) != len(data):
                target.cancelWriting()
                raise OSError(target.errorString())
            if not target.commit():
                raise OSError(target.errorString())
        except (ValueError, OSError) as exc:
            self._show_message(str(exc))
            return False
        self._show_message("")
        return True

    def _save(self):
        try:
            configuration, engine = self._configuration()
            self.inspector.save_rule_configuration(
                configuration, engine=engine
            )
        except (OSError, ValueError) as exc:
            self._show_message(self._text(str(exc)))
            return
        self.accept()

    def _trial_current(self):
        try:
            sample = self.inspector.current_trial_sample()
        except (TypeError, ValueError) as exc:
            self._show_message(str(exc))
            return
        if sample is None:
            self._show_message(
                self._text("Open an image before trying the current image.")
            )
            return
        label = (
            "Current image trial (unsaved changes)"
            if sample.unsaved
            else "Current image trial"
        )
        self._start_trial(label, sample=sample)

    def _trial_first(self):
        self._start_trial("Sample trial", limit=self.sample_count.value())

    def _start_trial(self, label, **scope):
        if self.inspector.is_scanning:
            return
        try:
            _, engine = self._configuration()
        except ValueError as exc:
            self._show_message(str(exc))
            return
        self._show_message("")
        self.last_trial = None
        self._trial_label = label
        self.trial_output.setPlainText(self._text("Running trial…"))
        self.trial_output.show()
        self._worker = self.inspector.create_scan_worker(
            engine, parent=self, **scope
        )
        self._worker.completed.connect(self._trial_completed)
        self._worker.failed.connect(self.trial_output.setPlainText)
        self._worker.finished.connect(self._trial_finished)
        self._refresh_controls()
        self._worker.start()

    def _trial_completed(self, batch):
        self.last_trial = batch
        self._coverage = rule_coverage(batch)
        self._update_rule_labels()
        current = self.rule_list.currentItem()
        if current is not None:
            self._show_rule_info(self._rules[current.data(_ROLE)])
        hits = sum(
            len(result.issues) for f in batch.files for result in f.results
        )
        title = f"{self._text(self._trial_label)} · {len(batch.files)}/{batch.files_total}"
        lines = [title, f"{self._text('hits')} {hits}"]
        if batch.cancelled:
            lines.append(self._text("Trial stopped"))
        titles = {rule.id: rule.title for rule in self.catalog.rules}
        shown = 0
        for file in batch.files:
            for row in rows_for_file(batch.dataset_root, file, titles):
                lines.append(
                    f"{row.image_text} · {row.rule_title} · {row.issue.reason}"
                )
                shown += 1
                if shown == 12:
                    break
            if shown == 12:
                break
        self.trial_output.setPlainText("\n".join(lines))

    def stop_trial(self):
        """Request a stop while keeping the dialog alive for worker shutdown."""
        if self._worker is not None:
            self._worker.stop()
            self.stop_button.setEnabled(False)

    def _trial_finished(self):
        self._worker.deleteLater()
        self._worker = None
        self._refresh_controls()
        if self._deferred_close is not None:
            result, self._deferred_close = self._deferred_close, None
            self.done(result)

    def _refresh_controls(self):
        editing = not self.is_running
        for widget in (
            self.rule_list,
            self.presets,
            self.import_button,
            self.export_button,
            self.form_host,
            self.shared_toggle,
            self.save_button,
            self.sample_count,
            self.trial_first_button,
            self.trial_current_button,
        ):
            widget.setEnabled(editing)
        self.preset_button.setEnabled(
            editing and self.presets.currentData() is not None
        )
        self.stop_button.setEnabled(self.is_running)

    def done(self, result):
        """Defer closing until any active trial has released its thread."""
        if self.is_running:
            self._deferred_close = result
            self.stop_trial()
            return
        super().done(result)
