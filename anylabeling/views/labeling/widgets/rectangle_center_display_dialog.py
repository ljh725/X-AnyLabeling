"""Edit rectangle center preferences and display the current image's legend."""

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..keypoint_display import MAX_SIZE, MIN_SIZE, SYMBOLS
from ..rectangle_center_display import (
    RectangleCenterConfigError,
    RectangleCenterDefinition,
    read_rectangle_center_preferences,
)
from .keypoint_display_dialog import SYMBOL_NAMES
from .keypoint_markers import marker_icon, translate as translate_symbol
from .rectangle_center_markers import rectangle_center_color


class RectangleCenterDisplayDialog(QtWidgets.QDialog):
    """Edit display settings in a draft until the preference commit succeeds."""

    LABEL, SYMBOL, COLOR = range(3)

    def __init__(self, preferences, commit, label_color, parent=None):
        super().__init__(parent)
        self._preferences = preferences
        self._commit = commit
        self._label_color = label_color
        self.setWindowTitle(self.tr("Rectangle Center Display Manager"))
        self.resize(700, 430)

        self._symbol_size = QtWidgets.QSpinBox()
        self._symbol_size.setRange(MIN_SIZE, MAX_SIZE)
        self._symbol_size.setValue(preferences.symbol_size)
        self._show_outline = QtWidgets.QCheckBox(
            self.tr("Show rectangle outline on hover or selection")
        )
        self._show_outline.setChecked(
            preferences.show_outline_on_hover_or_select
        )
        options = QtWidgets.QFormLayout()
        options.addRow(self.tr("Icon size (px)"), self._symbol_size)
        options.addRow(self._show_outline)

        self._table = QtWidgets.QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(
            [self.tr("Label"), self.tr("Symbol"), self.tr("Color")]
        )
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().hide()
        self._table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )

        add_button = QtWidgets.QPushButton(self.tr("Add preset"))
        add_button.clicked.connect(self._add_definition)
        remove_button = QtWidgets.QPushButton(self.tr("Remove preset"))
        remove_button.clicked.connect(self._remove_definition)
        row_buttons = QtWidgets.QHBoxLayout()
        row_buttons.addWidget(add_button)
        row_buttons.addWidget(remove_button)
        row_buttons.addStretch()

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save).setText(
            self.tr("Save")
        )
        buttons.button(
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        ).setText(self.tr("Cancel"))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(options)
        layout.addWidget(self._table)
        layout.addLayout(row_buttons)
        layout.addWidget(buttons)

        for definition in preferences.definitions:
            self._insert_row(definition)
        self._refresh_previews()
        self._symbol_size.valueChanged.connect(self._refresh_previews)

    def _insert_row(self, definition):
        row = self._table.rowCount()
        self._table.insertRow(row)
        label = QtWidgets.QLineEdit(definition.label)
        label.setAccessibleName(self.tr("Label"))
        symbol = QtWidgets.QComboBox()
        symbol.setAccessibleName(self.tr("Symbol"))
        for value, name in zip(SYMBOLS, SYMBOL_NAMES):
            symbol.addItem(translate_symbol(name), value)
        symbol.setCurrentIndex(symbol.findData(definition.symbol))

        color = QtWidgets.QLineEdit(definition.color)
        color.setAccessibleName(self.tr("Color"))
        color.setPlaceholderText(self.tr("Use label color"))
        color.setToolTip(self.tr("Enter #RRGGBB or #RRGGBBAA"))
        color.setClearButtonEnabled(True)
        choose_color = QtWidgets.QPushButton(self.tr("Choose…"))
        choose_color.setAccessibleName(self.tr("Choose color"))
        color_widget = QtWidgets.QWidget()
        color_layout = QtWidgets.QHBoxLayout(color_widget)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.addWidget(color)
        color_layout.addWidget(choose_color)
        color_widget.color_input = color

        self._table.setCellWidget(row, self.LABEL, label)
        self._table.setCellWidget(row, self.SYMBOL, symbol)
        self._table.setCellWidget(row, self.COLOR, color_widget)

        def refresh():
            self._refresh_preview(label, symbol, color)

        for editor in (label, symbol, color, choose_color):
            editor.installEventFilter(self)
        label.textChanged.connect(refresh)
        color.textChanged.connect(refresh)
        choose_color.clicked.connect(lambda: self._choose_color(label, color))
        refresh()
        return row

    def eventFilter(self, watched, event):
        """Keep row actions targeted when an embedded editor gains focus."""
        if event.type() == QtCore.QEvent.Type.FocusIn:
            index = self._table.indexAt(
                watched.mapTo(self._table.viewport(), QtCore.QPoint())
            )
            if index.isValid():
                self._table.setCurrentIndex(index)
        return super().eventFilter(watched, event)

    def _add_definition(self):
        row = self._insert_row(RectangleCenterDefinition("", SYMBOLS[0]))
        self._table.setCurrentCell(row, self.LABEL)
        self._table.cellWidget(row, self.LABEL).setFocus()

    def _remove_definition(self):
        row = self._table.currentRow()
        if row >= 0:
            self._table.removeRow(row)

    def _row_editors(self, row):
        return (
            self._table.cellWidget(row, self.LABEL),
            self._table.cellWidget(row, self.SYMBOL),
            self._table.cellWidget(row, self.COLOR).color_input,
        )

    def _preview_color(self, label, color):
        custom = rectangle_center_color(color.text().strip())
        if custom.isValid():
            return custom
        return self._label_color(label.text().strip())

    def _choose_color(self, label, color):
        picked = QtWidgets.QColorDialog.getColor(
            self._preview_color(label, color),
            self,
            self.tr("Choose color"),
            QtWidgets.QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if picked.isValid():
            value = picked.name()
            if picked.alpha() != 255:
                value += f"{picked.alpha():02x}"
            color.setText(value)

    def _refresh_previews(self):
        for row in range(self._table.rowCount()):
            self._refresh_preview(*self._row_editors(row))
        self._table.verticalHeader().setDefaultSectionSize(
            max(30, self._symbol_size.value() + 12)
        )

    def _refresh_preview(self, label, symbol, color):
        size = self._symbol_size.value()
        extent = max(16, size + 4)
        symbol.setIconSize(QtCore.QSize(extent, extent))
        preview_color = self._preview_color(label, color)
        for index, value in enumerate(SYMBOLS):
            symbol.setItemIcon(index, marker_icon(value, size, preview_color))

    def _save(self):
        data = self._preferences.to_config()
        data["symbol_size"] = self._symbol_size.value()
        data["show_outline_on_hover_or_select"] = (
            self._show_outline.isChecked()
        )
        data["definitions"] = []
        for row in range(self._table.rowCount()):
            label, symbol, color = self._row_editors(row)
            data["definitions"].append(
                {
                    "label": label.text(),
                    "symbol": symbol.currentData(),
                    "color": color.text(),
                }
            )
        try:
            preferences = read_rectangle_center_preferences(data)
        except RectangleCenterConfigError as error:
            messages = {
                "label": self.tr("Enter a label for every preset."),
                "duplicate_label": self.tr("Label '%s' is already used."),
                "color": self.tr("Color '%s' must use #RRGGBB or #RRGGBBAA."),
                "invalid": self.tr(
                    "The rectangle center display settings are invalid."
                ),
            }
            message = messages[error.reason]
            if error.values:
                message %= error.values
            QtWidgets.QMessageBox.warning(self, self.windowTitle(), message)
            return
        if self._commit(preferences):
            self.accept()


class RectangleCenterLegend(QtWidgets.QListWidget):
    """Display one horizontally scrollable row of rectangle categories."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName(self.tr("Rectangle Center Legend"))
        self.setToolTip(self.accessibleName())
        self.setFlow(QtWidgets.QListView.Flow.LeftToRight)
        self.setWrapping(False)
        self.setSpacing(4)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollMode(
            QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self._content = None
        self.hide()

    def set_entries(self, entries, size):
        """Redraw only when the current marker styles or size change."""
        content = (entries, size)
        if content != self._content:
            self._content = content
            self.clear()
            extent = max(16, size + 4)
            self.setIconSize(QtCore.QSize(extent, extent))
            bar_height = self.horizontalScrollBar().sizeHint().height()
            self.setFixedHeight(
                max(extent, self.fontMetrics().height()) + bar_height + 12
            )
            for label, symbol, color in entries:
                self.addItem(
                    QtWidgets.QListWidgetItem(
                        marker_icon(symbol, size, color), label
                    )
                )
        self.setVisible(bool(entries))
