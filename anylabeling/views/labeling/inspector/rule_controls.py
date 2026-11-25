"""Generate Inspector editors using the declared parameter types."""

import json

import yaml
from PyQt6 import QtCore, QtGui, QtWidgets

from anylabeling.services.inspection.configuration import validate_parameter


def _numeric(spec, parent=None):
    editor = QtWidgets.QLineEdit(parent)
    if spec["type"] == "int":
        pattern = QtCore.QRegularExpression(r"-?[0-9]+")
        editor.setValidator(QtGui.QRegularExpressionValidator(pattern, editor))
    else:
        validator = QtGui.QDoubleValidator(editor)
        validator.setLocale(QtCore.QLocale.c())
        validator.setNotation(
            QtGui.QDoubleValidator.Notation.ScientificNotation
        )
        if "min" in spec:
            validator.setBottom(spec["min"])
        if "max" in spec:
            validator.setTop(spec["max"])
        editor.setValidator(validator)
    return editor


def _value_text(value):
    if value is None:
        return ""
    if isinstance(value, (list, bool)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _parse(text, spec, field):
    kind = spec["type"]
    try:
        if kind == "int":
            value = int(text)
        elif kind == "float":
            value = float(text)
        elif kind in ("bool", "int_list"):
            value = yaml.safe_load(text)
        else:
            value = text
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"{field} 的取值无效") from exc
    return validate_parameter(value, spec, field)


class _CollectionEditor(QtWidgets.QWidget):
    def __init__(self, spec, values, text, parent=None):
        super().__init__(parent)
        self._map = spec["type"] in ("label_map", "shape_map")
        self._sequence = spec.get("row_type") == "sequence"
        self._columns = spec.get("columns")
        if self._map:
            self._columns = [
                {"id": "key", "title": text("Name"), "type": "string"},
                {"id": "value", "title": text("Value")}
                | spec.get("value", {"type": "string"}),
            ]
        self.table = QtWidgets.QTableWidget(0, len(self._columns), self)
        self.table.setHorizontalHeaderLabels(
            [col.get("title", col["id"]) for col in self._columns]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setMinimumHeight(112)
        self.table.setMaximumHeight(215)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        actions = QtWidgets.QHBoxLayout()
        add = QtWidgets.QPushButton(text("Add row"), self)
        remove = QtWidgets.QPushButton(text("Remove selected"), self)
        add.clicked.connect(self._add)
        remove.clicked.connect(self._remove)
        for button in (add, remove):
            button.setAutoDefault(False)
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        entries = values.items() if self._map else values
        for row in entries:
            cells = (
                [row.get(spec["id"]) for spec in self._columns]
                if isinstance(row, dict)
                else row
            )
            self._append(cells)

    def _append(self, values):
        row = self.table.rowCount()
        self.table.insertRow(row)
        for index, value in enumerate(values):
            if value is not None:
                self.table.setItem(
                    row, index, QtWidgets.QTableWidgetItem(_value_text(value))
                )
        return row

    def _add(self):
        index = self._append(())
        self.table.setCurrentCell(index, 0)

    def _remove(self):
        rows = {
            index.row() for index in self.table.selectionModel().selectedRows()
        }
        for index in sorted(rows, reverse=True):
            self.table.removeRow(index)

    def _row(self, index, field):
        values = {}
        for column, spec in enumerate(self._columns):
            item = self.table.item(index, column)
            text = item.text() if item else ""
            if not text.strip():
                if spec.get("optional"):
                    continue
                raise ValueError(
                    f"{field} 第 {index + 1} 行须填写 {spec['id']}"
                )
            values[spec["id"]] = _parse(text, spec, f"{field}.{spec['id']}")
        return values

    def value(self, field):
        rows = [
            self._row(index, field) for index in range(self.table.rowCount())
        ]
        if self._map:
            mapping = {row["key"]: row["value"] for row in rows}
            if len(mapping) != len(rows):
                raise ValueError(f"{field} 有重复名称")
            return mapping
        if self._sequence:
            return [list(row.values()) for row in rows]
        return rows


class _ThresholdEditor(QtWidgets.QWidget):
    def __init__(self, spec, value, text, parent=None):
        super().__init__(parent)
        self._presets = spec["presets"]
        self._spec = {"type": "float", "min": 0, "max": 1}
        self.preset = QtWidgets.QComboBox(self)
        self.preset.addItems(list(self._presets))
        selected = (
            value
            if isinstance(value, str)
            else value.get("preset", spec["default"])
        )
        self.preset.setCurrentText(selected)
        layout = QtWidgets.QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addRow(text("Threshold preset"), self.preset)
        layout.addRow(
            QtWidgets.QLabel(
                text("Leave a value blank to use the preset."), self
            )
        )
        self._values = {}
        for name in self._presets[selected]:
            editor = _numeric(self._spec, self)
            if isinstance(value, dict) and name in value:
                editor.setText(_value_text(value[name]))
            self._values[name] = editor
            layout.addRow(name, editor)
        self.preset.currentTextChanged.connect(self._placeholders)
        self._placeholders(selected)

    def _placeholders(self, preset):
        for name, editor in self._values.items():
            editor.setPlaceholderText(str(self._presets[preset][name]))

    def value(self, field):
        selected = self.preset.currentText()
        overrides = {
            name: _parse(editor.text(), self._spec, f"{field}.{name}")
            for name, editor in self._values.items()
            if editor.text().strip()
        }
        return {"preset": selected} | overrides if overrides else selected


class ParameterForm(QtWidgets.QWidget):
    """Bind editable values to declared keys independently of layout order."""

    def __init__(self, specs, values, text=lambda value: value, parent=None):
        super().__init__(parent)
        self._specs = specs
        self.editors = {}
        layout = QtWidgets.QFormLayout(self)
        layout.setRowWrapPolicy(
            QtWidgets.QFormLayout.RowWrapPolicy.WrapLongRows
        )
        for name, spec in specs.items():
            editor = self._editor(spec, values[name], text)
            label = QtWidgets.QLabel(spec.get("title", name), self)
            label.setBuddy(editor)
            tooltip = spec.get("description", "")
            limits = " / ".join(
                f"{key} {spec[key]}" for key in ("min", "max") if key in spec
            )
            editor.setToolTip(" · ".join(filter(None, (tooltip, limits))))
            label.setToolTip(editor.toolTip())
            editor.setAccessibleName(spec.get("title", name))
            self.editors[name] = editor
            layout.addRow(label, editor)

    def _editor(self, spec, value, text):
        kind = spec["type"]
        if kind == "bool":
            editor = QtWidgets.QCheckBox(self)
            editor.setChecked(value)
        elif kind == "enum":
            editor = QtWidgets.QComboBox(self)
            editor.addItems(spec["values"])
            editor.setCurrentText(value)
        elif kind in ("int", "float", "string"):
            editor = (
                QtWidgets.QLineEdit(self)
                if kind == "string"
                else _numeric(spec, self)
            )
            editor.setText(_value_text(value))
        elif kind in ("string_list", "int_list"):
            editor = QtWidgets.QPlainTextEdit(self)
            editor.setPlainText("\n".join(map(str, value)))
            editor.setMaximumHeight(95)
            editor.setPlaceholderText(text("One value per line"))
        elif kind == "threshold_set":
            editor = _ThresholdEditor(spec, value, text, self)
        else:
            editor = _CollectionEditor(spec, value, text, self)
        return editor

    def values(self):
        """Read the form using parameter keys and validate declared limits."""
        return {
            name: self._read(name, editor, self._specs[name])
            for name, editor in self.editors.items()
        }

    @staticmethod
    def _read(name, editor, spec):
        kind = spec["type"]
        if kind == "bool":
            return editor.isChecked()
        if kind == "enum":
            return editor.currentText()
        if kind in ("int", "float", "string"):
            return _parse(editor.text(), spec, name)
        if kind in ("string_list", "int_list"):
            lines = [
                line
                for line in editor.toPlainText().splitlines()
                if line.strip()
            ]
            if kind == "string_list":
                return lines
            return [
                _parse(line, spec | {"type": "int"}, name) for line in lines
            ]
        return editor.value(name)
