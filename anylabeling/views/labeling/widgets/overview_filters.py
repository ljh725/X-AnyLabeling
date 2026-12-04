"""Reusable filter controls for the dataset overview tables."""

from PyQt6 import QtCore, QtGui, QtWidgets

from ..utils.qt import StayOpenMenuFilter
from .overview_models import CollectionFilter, ImageFilters, ObjectFilters


class MultiSelectFilterControl(QtWidgets.QToolButton):
    """Select a set of categories or shapes in inclusion or allowlist mode."""

    changed = QtCore.pyqtSignal()

    def __init__(self, caption, parent=None):
        super().__init__(parent)
        self._caption = caption
        self._options = ()
        self._selection = CollectionFilter()
        self.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        menu = QtWidgets.QMenu(self)
        self._modes = QtGui.QActionGroup(menu)
        menu.installEventFilter(StayOpenMenuFilter(menu))
        menu.aboutToShow.connect(self._populate_menu)
        self.setMenu(menu)
        self._update_caption()

    def selection(self):
        """Return the current immutable conditions."""
        return self._selection

    def set_selection(self, values=(), *, outside=False):
        """Select values and switch mode as a single change."""
        selection = CollectionFilter(frozenset(values), outside)
        if selection != self._selection:
            self._selection = selection
            self._update_caption()
            self.changed.emit()

    def set_options(self, values):
        """Update the values available when the user opens the menu."""
        self._options = tuple(
            sorted(set(values), key=lambda value: (value.casefold(), value))
        )

    def _mode_text(self, outside):
        return (
            self.tr("Outside Whitelist")
            if outside
            else self.tr("Include Selected")
        )

    def _update_caption(self):
        selection = self._selection
        self.setText(
            self.tr("%s: %s (%d)")
            % (
                self._caption,
                self._mode_text(selection.outside),
                len(selection.values),
            )
        )

    def _populate_menu(self):
        menu = self.menu()
        menu.clear()
        for outside in (False, True):
            action = menu.addAction(self._mode_text(outside))
            self._modes.addAction(action)
            action.setCheckable(True)
            action.setChecked(self._selection.outside == outside)
            action.triggered.connect(
                lambda _checked, mode=outside: self.set_selection(
                    self._selection.values, outside=mode
                )
            )
        menu.addSeparator()
        values = sorted(
            self._selection.values.union(self._options),
            key=lambda value: (value.casefold(), value),
        )
        for value in values:
            caption = (
                value.replace("&", "&&") if value else self.tr("(Unlabeled)")
            )
            action = menu.addAction(caption)
            action.setCheckable(True)
            action.setChecked(value in self._selection.values)
            action.toggled.connect(
                lambda checked, entry=value: self._toggle_value(entry, checked)
            )

    def _toggle_value(self, value, checked):
        new_values = set(self._selection.values)
        if checked:
            new_values.add(value)
        else:
            new_values.discard(value)
        self.set_selection(new_values, outside=self._selection.outside)


def _optional_count(parent, any_text):
    control = QtWidgets.QSpinBox(parent)
    control.setRange(-1, 2_147_483_647)
    control.setSpecialValueText(any_text)
    control.setValue(-1)
    return control


def _number(control):
    return control.value() if control.value() >= 0 else None


class ImageFilterBar(QtWidgets.QWidget):
    """Provide the image counts, keyword, and allowlist filters."""

    changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = QtWidgets.QLineEdit()
        self.text.setPlaceholderText(self.tr("Search filename"))
        self.minimum = _optional_count(self, self.tr("Any"))
        self.maximum = _optional_count(self, self.tr("Any"))
        self.categories_over = _optional_count(self, self.tr("Any"))
        self.empty_only = QtWidgets.QCheckBox(self.tr("Empty Images Only"))
        self.labels = MultiSelectFilterControl(self.tr("Label"))
        self.kinds = MultiSelectFilterControl(self.tr("Type"))
        self.reset_button = QtWidgets.QPushButton(self.tr("Reset Filters"))
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        counts = QtWidgets.QHBoxLayout()
        counts.addWidget(self.text, 1)
        for caption, control in (
            (self.tr("Min Objects"), self.minimum),
            (self.tr("Max Objects"), self.maximum),
            (self.tr("Categories >"), self.categories_over),
        ):
            label = QtWidgets.QLabel(caption)
            label.setBuddy(control)
            counts.addWidget(label)
            counts.addWidget(control)
        counts.addWidget(self.empty_only)
        layout.addLayout(counts)
        tags = QtWidgets.QHBoxLayout()
        tags.addWidget(self.labels)
        tags.addWidget(self.kinds)
        tags.addStretch()
        tags.addWidget(self.reset_button)
        layout.addLayout(tags)
        for signal in (
            self.text.textChanged,
            self.minimum.valueChanged,
            self.maximum.valueChanged,
            self.categories_over.valueChanged,
            self.empty_only.toggled,
            self.labels.changed,
            self.kinds.changed,
        ):
            signal.connect(lambda *_: self.changed.emit())
        self.reset_button.clicked.connect(self.reset)

    def criteria(self):
        """Collect the current combined image filter."""
        return ImageFilters(
            self.text.text().strip(),
            _number(self.minimum) or 0,
            _number(self.maximum),
            self.empty_only.isChecked(),
            _number(self.categories_over),
            self.labels.selection(),
            self.kinds.selection(),
        )

    def reset(self):
        """Clear all image filters in one update."""
        with QtCore.QSignalBlocker(self):
            self.text.clear()
            self.minimum.setValue(-1)
            self.maximum.setValue(-1)
            self.categories_over.setValue(-1)
            self.empty_only.setChecked(False)
            self.labels.set_selection()
            self.kinds.set_selection()
        self.changed.emit()


class ObjectFilterBar(QtWidgets.QWidget):
    """Provide object keyword, allowlist, group and difficulty filters."""

    changed = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = QtWidgets.QLineEdit()
        self.text.setPlaceholderText(self.tr("Search filename or description"))
        self.labels = MultiSelectFilterControl(self.tr("Label"))
        self.kinds = MultiSelectFilterControl(self.tr("Type"))
        self.group = QtWidgets.QComboBox()
        self.difficult = QtWidgets.QComboBox()
        self.difficult.addItem(self.tr("All"), None)
        self.difficult.addItem(self.tr("Difficult Only"), True)
        self.difficult.addItem(self.tr("Not Difficult"), False)
        self.reset_button = QtWidgets.QPushButton(self.tr("Reset Filters"))
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        fields = QtWidgets.QHBoxLayout()
        fields.addWidget(self.text, 1)
        for caption, control in (
            (self.tr("Group ID"), self.group),
            (self.tr("Difficult"), self.difficult),
        ):
            label = QtWidgets.QLabel(caption)
            label.setBuddy(control)
            fields.addWidget(label)
            fields.addWidget(control)
        layout.addLayout(fields)
        tags = QtWidgets.QHBoxLayout()
        tags.addWidget(self.labels)
        tags.addWidget(self.kinds)
        tags.addStretch()
        tags.addWidget(self.reset_button)
        layout.addLayout(tags)
        self.set_groups(())
        for signal in (
            self.text.textChanged,
            self.labels.changed,
            self.kinds.changed,
            self.group.currentIndexChanged,
            self.difficult.currentIndexChanged,
        ):
            signal.connect(lambda *_: self.changed.emit())
        self.reset_button.clicked.connect(lambda: self.reset())

    def set_groups(self, groups):
        """Replace the available groups while retaining the current condition."""
        current = self.group.currentData()
        with QtCore.QSignalBlocker(self.group):
            self.group.clear()
            self.group.addItem(self.tr("All"), None)
            self.group.addItem(self.tr("Ungrouped"), "")
            options = set(groups)
            if current:
                options.add(current)
            for group in sorted(
                options, key=lambda value: (value.casefold(), value)
            ):
                self.group.addItem(group, group)
            self.group.setCurrentIndex(max(0, self.group.findData(current)))

    def criteria(self):
        """Collect the current combined object filter."""
        return ObjectFilters(
            self.text.text().strip(),
            self.labels.selection(),
            self.kinds.selection(),
            self.group.currentData(),
            self.difficult.currentData(),
        )

    def reset(self, *, label=None, kind=None):
        """Clear all criteria or populate a positive category drill-down."""
        with QtCore.QSignalBlocker(self):
            self.text.clear()
            self.labels.set_selection(() if label is None else (label,))
            self.kinds.set_selection(() if kind is None else (kind,))
            self.group.setCurrentIndex(0)
            self.difficult.setCurrentIndex(0)
        self.changed.emit()
