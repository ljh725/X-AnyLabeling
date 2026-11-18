"""Edit the user's keypoint display definitions and show a per-image legend."""

from dataclasses import replace

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..keypoint_display import (
    MAX_SIZE,
    MIN_SIZE,
    SYMBOLS,
    KeypointConfigError,
    KeypointPreferences,
    read_keypoint_preferences,
)
from .keypoint_markers import draw_marker, marker_color, translate

SYMBOL_NAMES = (
    "Diamond",
    "Circle",
    "Semicircle",
    "Square",
    "Up triangle",
    "Down triangle",
    "Hexagon",
    "Pentagon",
    "Rounded bar",
)


def _symbol_icon(symbol, size, side=""):
    extent = max(16, size + 4)
    pixmap = QtGui.QPixmap(extent, extent)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    draw_marker(
        painter,
        QtCore.QPointF(extent / 2, extent / 2),
        symbol,
        size,
        marker_color(side),
        QtGui.QColor("#30343a"),
    )
    painter.end()
    return QtGui.QIcon(pixmap)


class KeypointDisplayDialog(QtWidgets.QDialog):
    """Preview and save keypoint definitions through the settings transaction."""

    NAME, PART, SIDE, SYMBOL, ALIASES = range(5)

    def __init__(self, preferences, commit, parent=None):
        super().__init__(parent)
        self._preferences = preferences
        self._commit = commit
        self.setWindowTitle(translate("Keypoint Display Manager"))
        self.resize(790, 520)

        self._table = QtWidgets.QTableWidget(0, 5, self)
        self._table.setHorizontalHeaderLabels(
            [
                translate("Display name"),
                translate("Body part"),
                translate("Side"),
                translate("Symbol"),
                translate("Label aliases"),
            ]
        )
        self._table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setColumnWidth(self.SIDE, 110)
        self._table.setColumnWidth(self.SYMBOL, 154)
        self._table.verticalHeader().setDefaultSectionSize(48)

        self._symbol_size = self._size_input(preferences.symbol_size)
        self._dim_size = self._size_input(preferences.dim_size)
        self._dim_preview = QtWidgets.QLabel(self)
        self._dim_preview.setFixedSize(44, 44)
        self._dim_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sizes = QtWidgets.QFormLayout()
        sizes.addRow(translate("Symbol size"), self._symbol_size)
        small_dot = QtWidgets.QHBoxLayout()
        small_dot.addWidget(self._dim_size)
        small_dot.addWidget(self._dim_preview)
        small_dot.addStretch()
        sizes.addRow(translate("Small dot size"), small_dot)

        edit = QtWidgets.QPushButton(translate("Edit aliases"), self)
        edit.clicked.connect(self._edit_aliases)
        add = QtWidgets.QPushButton(translate("Add definition"), self)
        add.clicked.connect(self._add_definition)
        remove = QtWidgets.QPushButton(translate("Remove definition"), self)
        remove.clicked.connect(self._remove_definition)
        actions = QtWidgets.QHBoxLayout()
        for button in (add, edit, remove):
            actions.addWidget(button)
        actions.addStretch()
        self._table.cellDoubleClicked.connect(self._activate_cell)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(sizes)
        layout.addWidget(self._table)
        layout.addLayout(actions)
        layout.addWidget(buttons)
        for row in preferences.definitions:
            self._insert_row(
                row.name, row.part, row.side, row.symbol, row.aliases
            )
        self._symbol_size.valueChanged.connect(self._refresh_previews)
        self._dim_size.valueChanged.connect(self._refresh_previews)
        self._refresh_previews()

    def _size_input(self, value):
        size = QtWidgets.QSpinBox(self)
        size.setRange(MIN_SIZE, MAX_SIZE)
        size.setSuffix(" px")
        size.setValue(value)
        return size

    def _insert_row(self, name, part, side, symbol, aliases):
        row = self._table.rowCount()
        self._table.insertRow(row)
        self._table.setItem(row, self.NAME, QtWidgets.QTableWidgetItem(name))
        self._table.setItem(row, self.PART, QtWidgets.QTableWidgetItem(part))
        side_picker = QtWidgets.QComboBox(self._table)
        for text, value in (
            ("None", ""),
            ("Left", "left"),
            ("Right", "right"),
        ):
            side_picker.addItem(translate(text), value)
        side_picker.setCurrentIndex(side_picker.findData(side))
        side_picker.setAccessibleName(translate("Side"))
        self._table.setCellWidget(row, self.SIDE, side_picker)

        picker = QtWidgets.QComboBox(self._table)
        for text, value in zip(SYMBOL_NAMES, SYMBOLS):
            picker.addItem(translate(text), value)
        picker.setIconSize(QtCore.QSize(44, 44))
        picker.setCurrentIndex(picker.findData(symbol))
        picker.setAccessibleName(translate("Symbol"))
        self._table.setCellWidget(row, self.SYMBOL, picker)
        side_picker.currentIndexChanged.connect(self._refresh_previews)

        item = QtWidgets.QTableWidgetItem()
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self._set_aliases(item, aliases)
        self._table.setItem(row, self.ALIASES, item)
        return row

    @staticmethod
    def _set_aliases(item, aliases):
        item.setData(Qt.ItemDataRole.UserRole, list(aliases))
        item.setText(", ".join(aliases))

    def _refresh_previews(self):
        size = self._symbol_size.value()
        for row in range(self._table.rowCount()):
            side = self._table.cellWidget(row, self.SIDE).currentData()
            picker = self._table.cellWidget(row, self.SYMBOL)
            for index, symbol in enumerate(SYMBOLS):
                picker.setItemIcon(index, _symbol_icon(symbol, size, side))
        self._dim_preview.setPixmap(
            _symbol_icon("circle", self._dim_size.value()).pixmap(44, 44)
        )

    def _add_definition(self):
        row = self._insert_row("", "", "", "circle", ())
        self._refresh_previews()
        self._table.setCurrentCell(row, self.NAME)
        self._table.editItem(self._table.item(row, self.NAME))

    def _remove_definition(self):
        row = self._table.currentRow()
        if row >= 0:
            self._table.removeRow(row)

    def _activate_cell(self, row, column):
        if column == self.ALIASES:
            self._edit_aliases()

    def _edit_aliases(self):
        row = self._table.currentRow()
        if row < 0:
            return
        item = self._table.item(row, self.ALIASES)
        aliases, accepted = QtWidgets.QInputDialog.getMultiLineText(
            self,
            translate("Edit aliases"),
            translate("One exact label per line"),
            "\n".join(item.data(Qt.ItemDataRole.UserRole)),
        )
        if accepted:
            self._set_aliases(
                item, [label for label in aliases.split("\n") if label.strip()]
            )

    def _save(self):
        data = replace(
            self._preferences,
            symbol_size=self._symbol_size.value(),
            dim_size=self._dim_size.value(),
            definitions=(),
        ).to_config()
        for row in range(self._table.rowCount()):
            data["definitions"].append(
                {
                    "name": self._table.item(row, self.NAME).text(),
                    "part": self._table.item(row, self.PART).text(),
                    "side": self._table.cellWidget(
                        row, self.SIDE
                    ).currentData(),
                    "symbol": self._table.cellWidget(
                        row, self.SYMBOL
                    ).currentData(),
                    "aliases": self._table.item(row, self.ALIASES).data(
                        Qt.ItemDataRole.UserRole
                    ),
                }
            )
        try:
            preferences = read_keypoint_preferences(data)
        except KeypointConfigError as error:
            messages = {
                "name": "Enter a display name for every definition.",
                "duplicate_name": "Display name '%s' is already used.",
                "duplicate_alias": "Label '%s' is already bound to '%s'. Remove that binding first.",
                "invalid": "The keypoint display settings are invalid.",
            }
            message = translate(messages[error.reason])
            if error.values:
                message %= error.values
            QtWidgets.QMessageBox.warning(self, self.windowTitle(), message)
            return
        if self._commit(preferences):
            self.accept()


class KeypointLegend(QtWidgets.QListWidget):
    """An independent, horizontally scrollable row of current keypoint parts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName(translate("Keypoint Legend"))
        self.setToolTip(translate("Keypoint Legend"))
        self.setFlow(QtWidgets.QListView.Flow.LeftToRight)
        self.setWrapping(False)
        self.setSpacing(4)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollMode(
            QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.setIconSize(QtCore.QSize(16, 16))
        bar_height = self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(
            max(16, self.fontMetrics().height()) + bar_height + 12
        )
        self._entries = ()
        self.hide()

    def set_entries(self, entries):
        """Refresh the legend only when its visible entries change."""
        if entries != self._entries:
            self._entries = entries
            self.clear()
            for name, symbol in entries:
                self.addItem(
                    QtWidgets.QListWidgetItem(_symbol_icon(symbol, 11), name)
                )
        self.setVisible(bool(entries))
