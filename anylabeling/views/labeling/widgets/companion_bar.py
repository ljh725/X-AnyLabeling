"""Host the original sidebar panels in a separate labeling window."""

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..shape_filter import StatsFilterCriteria

_SETTINGS = "info_filter_hub"
_PANEL_COLUMNS = {
    1: (
        (
            "thumbnail",
            "attributes",
            "description",
            "flags",
            "labels",
            "objects",
            "files",
        ),
    ),
    2: (
        ("thumbnail", "attributes", "flags", "description", "labels"),
        ("objects", "files"),
    ),
    3: (
        ("thumbnail", "attributes", "flags"),
        ("description", "labels"),
        ("objects", "files"),
    ),
}
_TEXT_EDITORS = (
    QtWidgets.QLineEdit,
    QtWidgets.QTextEdit,
    QtWidgets.QPlainTextEdit,
    QtWidgets.QAbstractSpinBox,
)
_NAVIGATION_KEYS = {
    Qt.Key.Key_Up,
    Qt.Key.Key_Down,
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_Home,
    Qt.Key.Key_End,
    Qt.Key.Key_PageUp,
    Qt.Key.Key_PageDown,
    Qt.Key.Key_Return,
    Qt.Key.Key_Enter,
    Qt.Key.Key_Space,
}
_CANVAS_KEYS = {
    Qt.Key.Key_Escape,
    Qt.Key.Key_Backspace,
    Qt.Key.Key_Return,
    Qt.Key.Key_Space,
    Qt.Key.Key_Shift,
    Qt.Key.Key_Alt,
    Qt.Key.Key_Up,
    Qt.Key.Key_Down,
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_Z,
    Qt.Key.Key_X,
    Qt.Key.Key_C,
    Qt.Key.Key_V,
    Qt.Key.Key_Y,
}
_MODIFIER_KEYS = {
    Qt.Key.Key_Shift,
    Qt.Key.Key_Control,
    Qt.Key.Key_Alt,
    Qt.Key.Key_Meta,
}


def _usable_geometry(frame, screens):
    # Keep enough of the title bar on screen to let the user move the window.
    title = QtCore.QRect(frame.x(), frame.y(), frame.width(), 32)
    for screen in screens:
        overlap = frame.intersected(screen)
        if (
            overlap.width() >= min(120, frame.width())
            and overlap.height() >= min(80, frame.height())
            and title.intersected(screen).height() >= 16
        ):
            return True
    return False


def _center_on_screen(size, available):
    # Leave room for the platform's window frame and title bar.
    inset = available.adjusted(16, 36, -16, -16)
    if inset.isValid():
        available = inset
    target = QtCore.QRect(QtCore.QPoint(), size.boundedTo(available.size()))
    target.moveCenter(available.center())
    return target


def _move_panel(panel, layout):
    hidden = panel.isHidden()
    layout.addWidget(panel)
    panel.setVisible(not hidden)


class FilterBar(QtWidgets.QWidget):
    """Expose the labeling view's filter state in a single compact row."""

    def __init__(self, view, parent):
        super().__init__(parent)
        self._view = view
        self._mode_titles = {}
        compact = (
            QtWidgets.QSizePolicy.Policy.Maximum,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        adjust_policy = (
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )

        self.label = QtWidgets.QToolButton()
        self.label.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.label.setMenu(view.create_label_filter_menu(self.label))
        self.label.setSizePolicy(*compact)
        self.label.setAccessibleName(self.tr("Label"))

        self.group_id = QtWidgets.QComboBox()
        self.group_id.setAccessibleName(self.tr("Group ID"))
        self.group_id.setSizePolicy(*compact)
        self.group_id.setMinimumContentsLength(6)
        self.group_id.setSizeAdjustPolicy(adjust_policy)

        self.mode = QtWidgets.QComboBox()
        self.mode.setAccessibleName(view.tr("Filter Display"))
        self.mode.setSizePolicy(*compact)
        self.mode.setMinimumContentsLength(8)
        self.mode.setSizeAdjustPolicy(adjust_policy)
        short_modes = {
            "dim": self.tr("Display: Dim"),
            "hide": self.tr("Display: Hide"),
        }
        for mode, title in view.shape_filter_modes():
            self._mode_titles[mode] = title
            self.mode.addItem(short_modes.get(mode, title), mode)
            self.mode.setItemData(
                self.mode.count() - 1, title, Qt.ItemDataRole.ToolTipRole
            )

        self.invert = QtWidgets.QCheckBox(self.tr("Invert"))
        self.invert.setToolTip(self.tr("Invert Filter Result"))
        self.clear = QtWidgets.QPushButton(self.tr("Clear"))
        self.clear.setToolTip(self.tr("Clear Filters"))

        self.columns = QtWidgets.QComboBox()
        self.columns.setAccessibleName(self.tr("Number of columns"))
        self.columns.setSizePolicy(*compact)
        self.columns.setMinimumContentsLength(5)
        self.columns.setSizeAdjustPolicy(adjust_policy)
        for count in _PANEL_COLUMNS:
            self.columns.addItem(
                (
                    self.tr("1 column")
                    if count == 1
                    else self.tr("%n columns", None, count)
                ),
                count,
            )

        self.overview = QtWidgets.QPushButton(self.tr("Dataset Overview"))
        self.overview.setIcon(view.actions.overview.icon())
        self.overview.setToolTip(view.actions.overview.toolTip())
        self.overview.clicked.connect(view.actions.overview.trigger)
        view.actions.overview.changed.connect(self._sync_overview)
        self._sync_overview()

        self.filter_status = QtWidgets.QLabel()
        self.filter_status.setTextFormat(Qt.TextFormat.PlainText)
        self.filter_status.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Maximum,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        for control in (
            self.label,
            self.group_id,
            self.mode,
            self.invert,
            self.clear,
        ):
            layout.addWidget(control)
        layout.addStretch(1)
        layout.addWidget(self.columns)
        layout.addWidget(self.overview)

        self.group_id.activated.connect(
            lambda index: view.set_gid_filter_value(
                self.group_id.itemData(index)
            )
        )
        self.mode.activated.connect(
            lambda index: view.set_shape_filter_mode(self.mode.itemData(index))
        )
        self.invert.toggled.connect(view.set_invert_shape_filter)
        self.clear.clicked.connect(view.clear_shape_filters)
        self.sync()

    def minimumSizeHint(self):
        """Allow compact windows to shrink below the wide-bar width."""
        hint = super().minimumSizeHint()
        return QtCore.QSize(0, hint.height())

    def _sync_overview(self):
        self.overview.setEnabled(self._view.actions.overview.isEnabled())

    def sync(self):
        """Mirror the source options and selections without driving filters."""
        view = self._view
        view._populate_label_filter_menu(self.label.menu())
        label_count = len(view._active_label_filters)
        self.label.setText(
            self.tr("Label (%n)", None, label_count)
            if label_count
            else self.tr("Label")
        )
        self.label.setToolTip(
            self.tr("%n selected", None, label_count)
            if label_count
            else self.tr("All")
        )
        combo = self.group_id
        source = view.gid_filter_combobox.gid_box
        values = [source.itemText(i) for i in range(source.count())] or ["-1"]
        with QtCore.QSignalBlocker(combo):
            if values != [combo.itemData(i) for i in range(combo.count())]:
                combo.clear()
                group_prefix = self.tr("Group ID")
                for value in values:
                    caption = (
                        group_prefix
                        if value == "-1"
                        else f"{group_prefix} #{value}"
                    )
                    combo.addItem(caption, value)
            combo.setCurrentIndex(combo.findData(source.currentText() or "-1"))
        with QtCore.QSignalBlocker(self.mode):
            self.mode.setCurrentIndex(
                self.mode.findData(view._shape_filter_mode)
            )
        self.mode.setToolTip(
            self._mode_titles.get(view._shape_filter_mode, "")
        )
        status = view.shape_filter_status.text()
        self.filter_status.setText(status)
        self.filter_status.setToolTip(status)
        self.filter_status.setVisible(bool(status))
        active = view._has_active_shape_filter()
        with QtCore.QSignalBlocker(self.invert):
            self.invert.setChecked(view._invert_shape_filter)
        self.invert.setEnabled(active)
        self.clear.setEnabled(active or view.has_active_stats_filter())


class ImageStatsTableModel(QtCore.QAbstractTableModel):
    """Show the category and shape matrix with filterable cells."""

    def __init__(self, parent):
        super().__init__(parent)
        self.shape_types = ()
        self.category_rows = ()
        self.shape_type_totals = ()
        self.active_filter = None

    def set_stats(self, stats):
        """Replace the matrix when its counts or columns change."""
        if (
            self.shape_types == stats.shape_types
            and self.category_rows == stats.category_rows
            and self.shape_type_totals == stats.shape_type_totals
        ):
            return
        self.beginResetModel()
        self.shape_types = stats.shape_types
        self.category_rows = stats.category_rows
        self.shape_type_totals = stats.shape_type_totals
        self.endResetModel()

    def set_active_filter(self, criteria):
        """Repaint the matrix highlight when the active condition changes."""
        if self.active_filter != criteria:
            self.active_filter = criteria
            if self.rowCount():
                self.dataChanged.emit(
                    self.index(0, 0),
                    self.index(self.rowCount() - 1, self.columnCount() - 1),
                    [
                        Qt.ItemDataRole.BackgroundRole,
                        Qt.ItemDataRole.ForegroundRole,
                    ],
                )

    def rowCount(self, parent=QtCore.QModelIndex()):
        """Include a total row when the image contains objects."""
        return (
            0
            if parent.isValid() or not self.category_rows
            else len(self.category_rows) + 1
        )

    def columnCount(self, parent=QtCore.QModelIndex()):
        """Include category and total columns before the dynamic columns."""
        return 0 if parent.isValid() else 2 + len(self.shape_types)

    def headerData(
        self, section, orientation, role=Qt.ItemDataRole.DisplayRole
    ):
        """Label the fixed columns and each shape type present in the image."""
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
        ):
            return (self.tr("Category"), self.tr("Total"), *self.shape_types)[
                section
            ]
        return None

    def criterion(self, row, column):
        """Return the filter represented by a category, shape or matrix cell."""
        shape_type = self.shape_types[column - 2] if column >= 2 else None
        if row == len(self.category_rows):
            return (
                StatsFilterCriteria(shape_type=shape_type)
                if shape_type
                else None
            )
        label = self.category_rows[row].raw_label_key
        return StatsFilterCriteria(
            label=label, is_unlabeled=label is None, shape_type=shape_type
        )

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        """Provide counts and the palette colors of the active filter."""
        if not index.isValid():
            return None
        row, column = index.row(), index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if row == len(self.category_rows):
                return (
                    self.tr("Image shape totals"),
                    sum(self.shape_type_totals),
                    *self.shape_type_totals,
                )[column]
            category = self.category_rows[row]
            return (
                category.display_label,
                category.total,
                *category.per_shape_type_counts,
            )[column]
        if (
            self.active_filter is not None
            and role
            in (Qt.ItemDataRole.BackgroundRole, Qt.ItemDataRole.ForegroundRole)
            and self.active_filter == self.criterion(row, column)
        ):
            palette = self.parent().palette()
            return (
                palette.highlight()
                if role == Qt.ItemDataRole.BackgroundRole
                else palette.highlightedText()
            )
        return None


class ImageStatsPanel(QtWidgets.QGroupBox):
    """Display the image matrix and a scrollable list of populated groups."""

    filter_clicked = QtCore.pyqtSignal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self.setTitle(self.tr("Image Statistics"))
        self.empty = QtWidgets.QLabel(self.tr("No objects in current image"))
        self.empty.setWordWrap(True)
        self.table = QtWidgets.QTableView()
        self.model = ImageStatsTableModel(self.table)
        self.table.setModel(self.model)
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.NoSelection
        )
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Interactive
        )
        header.setDefaultSectionSize(88)
        header.resizeSection(0, 126)
        self.table.clicked.connect(self._click_cell)
        header.sectionClicked.connect(self._click_header)
        self.group_caption = QtWidgets.QLabel(self.tr("Group ID"))
        self.group_list = QtWidgets.QListWidget()
        self.group_list.setFixedHeight(96)
        self.group_list.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.NoSelection
        )
        self.group_list.itemClicked.connect(
            lambda item: self.filter_clicked.emit(
                item.data(Qt.ItemDataRole.UserRole)
            )
        )
        self._group_counts = None
        self._group_items = {}
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.empty)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.group_caption)
        layout.addWidget(self.group_list)
        self._set_empty(True)

    def _click_cell(self, index):
        criteria = self.model.criterion(index.row(), index.column())
        if criteria is not None:
            self.filter_clicked.emit(criteria)

    def _click_header(self, column):
        if column >= 2:
            self.filter_clicked.emit(
                StatsFilterCriteria(
                    shape_type=self.model.shape_types[column - 2]
                )
            )

    def _set_empty(self, empty):
        self.empty.setVisible(empty)
        self.table.setVisible(not empty)
        self.group_caption.setVisible(not empty)
        self.group_list.setVisible(not empty)

    def set_stats(self, stats):
        """Update populated group rows and the category matrix."""
        self._set_empty(not stats.total_count)
        self.model.set_stats(stats)
        counts = (stats.group_rows, stats.ungrouped_count)
        if counts == self._group_counts:
            return
        self._group_counts = counts
        self.group_list.clear()
        self._group_items.clear()
        for group_id, count in stats.group_rows:
            self._add_group(
                f"#{group_id}: {count}", StatsFilterCriteria(group_id=group_id)
            )
        if stats.ungrouped_count:
            self._add_group(
                f"{self.tr('Ungrouped')}: {stats.ungrouped_count}",
                StatsFilterCriteria(ungrouped=True),
            )
        self.set_active_filter(self.model.active_filter)

    def _add_group(self, text, criteria):
        item = QtWidgets.QListWidgetItem(text, self.group_list)
        item.setData(Qt.ItemDataRole.UserRole, criteria)
        self._group_items[criteria] = item

    def set_active_filter(self, criteria):
        """Show the active matrix cell or group row independently of focus."""
        previous = self._group_items.get(self.model.active_filter)
        if previous is not None:
            previous.setBackground(QtGui.QBrush())
            previous.setForeground(QtGui.QBrush())
        self.model.set_active_filter(criteria)
        current = self._group_items.get(criteria)
        if current is not None:
            palette = self.group_list.palette()
            current.setBackground(palette.highlight())
            current.setForeground(palette.highlightedText())


class CompanionBarWindow(QtWidgets.QWidget):
    """Arrange and persist the detached sidebar while its main window is open."""

    return_requested = QtCore.pyqtSignal()
    stats_filter_clicked = QtCore.pyqtSignal(object)
    _recheck_screen = QtCore.pyqtSignal(bool)

    def __init__(self, view):
        main = view.window()
        super().__init__(main, Qt.WindowType.Window)
        self._layout_mode = None
        self._switching_layout_mode = False
        self.setWindowTitle(self.tr("Info & Filter Hub"))
        self.resize(1150, 720)
        self._view = view
        self._settings = view.settings
        self._column_count = 0
        self._forwarded_keys = set()
        self._shortcut_prefix = []
        self._shortcut_timer = QtCore.QTimer(self, singleShot=True)
        self._shortcut_timer.setInterval(1000)
        self._shortcut_timer.timeout.connect(self._shortcut_prefix.clear)
        self._visibility_timer = QtCore.QTimer(self, singleShot=True)
        self._visibility_timer.timeout.connect(self._update_column_visibility)
        self._cached_outer_splitter_state = self._settings.value(
            f"{_SETTINGS}/outer_splitter"
        )
        self._active_tab = self._settings.value(
            f"{_SETTINGS}/active_tab", 0, type=int
        )
        if self._active_tab not in (0, 1):
            self._active_tab = 0

        self.filter_bar = FilterBar(view, self)
        self.summary_bar = QtWidgets.QFrame(self)
        self.summary_bar.setObjectName("hubSummaryBar")
        self.summary_bar.setStyleSheet(
            "#hubSummaryBar {"
            " background-color: rgba(128, 128, 128, 26);"
            " border: 1px solid rgba(128, 128, 128, 45);"
            " border-radius: 4px;"
            "}"
        )
        self.summary = QtWidgets.QLabel()
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )
        summary_layout = QtWidgets.QHBoxLayout(self.summary_bar)
        summary_layout.setContentsMargins(8, 4, 8, 4)
        summary_layout.setSpacing(8)
        summary_layout.addWidget(self.summary, 1)
        summary_layout.addWidget(self.filter_bar.filter_status)
        self._image_stats = None
        self._selected_count = 0
        self.splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.columns = []
        for _ in _PANEL_COLUMNS:
            column = QtWidgets.QSplitter(Qt.Orientation.Vertical)
            column.setChildrenCollapsible(False)
            self.splitter.addWidget(column)
            self.columns.append(column)
        self.ops_container = QtWidgets.QWidget()
        ops_layout = QtWidgets.QVBoxLayout(self.ops_container)
        ops_layout.setContentsMargins(0, 0, 0, 0)
        ops_layout.addWidget(self.splitter)
        self.stats_container = QtWidgets.QSplitter(Qt.Orientation.Vertical)
        self.stats_container.setChildrenCollapsible(False)
        self.image_stats_panel = ImageStatsPanel(self.stats_container)
        self.image_stats_panel.filter_clicked.connect(
            self.stats_filter_clicked
        )
        selection_panel = QtWidgets.QGroupBox(self.tr("Selection Statistics"))
        self.selection_heading = QtWidgets.QLabel(
            self.tr("No objects selected")
        )
        self.selection_rows = QtWidgets.QListWidget()
        self.selection_rows.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.NoSelection
        )
        selection_layout = QtWidgets.QVBoxLayout(selection_panel)
        selection_layout.addWidget(self.selection_heading)
        selection_layout.addWidget(self.selection_rows, 1)
        self.stats_container.addWidget(self.image_stats_panel)
        self.stats_container.addWidget(selection_panel)
        self.stats_container.setSizes([480, 180])

        self.outer_splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.outer_splitter.setChildrenCollapsible(False)
        self.mode_tabs = QtWidgets.QTabWidget()
        self.mode_tabs.currentChanged.connect(self._remember_active_tab)
        self._content = QtWidgets.QStackedWidget()
        self._content.addWidget(self.outer_splitter)
        self._content.addWidget(self.mode_tabs)
        self.status_bar = QtWidgets.QStatusBar()
        self.status_bar.showMessage(main.statusBar().currentMessage())
        main.statusBar().messageChanged.connect(self.status_bar.showMessage)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(6)
        layout.addWidget(self.filter_bar)
        layout.addWidget(self.summary_bar)
        layout.addWidget(self._content, 1)
        layout.addWidget(self.status_bar)

        self._panels = self._take_sidebar_panels()
        count = self._settings.value(f"{_SETTINGS}/column_count", 2, type=int)
        self.set_column_count(count if count in _PANEL_COLUMNS else 2)
        self.filter_bar.columns.activated.connect(
            lambda index: self.set_column_count(
                self.filter_bar.columns.itemData(index)
            )
        )
        geometry = self._settings.value(f"{_SETTINGS}/geometry")
        restored = isinstance(
            geometry, QtCore.QByteArray
        ) and self.restoreGeometry(geometry)
        app = QtWidgets.QApplication.instance()
        saved_screen = self._settings.value(
            f"{_SETTINGS}/screen", "", type=str
        )
        if not restored and main.screen() is not None:
            self.setGeometry(
                _center_on_screen(
                    self.size(), main.screen().availableGeometry()
                )
            )
        else:
            self._ensure_on_screen(
                force=bool(saved_screen)
                and all(
                    screen.name() != saved_screen for screen in app.screens()
                )
            )
        self._switch_layout_mode("wide" if self.width() >= 1000 else "compact")
        self._recheck_screen.connect(
            self._ensure_on_screen, Qt.ConnectionType.QueuedConnection
        )
        app.screenRemoved.connect(self._screen_removed)
        app.installEventFilter(self)

    def set_image_stats(self, stats):
        """Update the current-image panel and the persistent summary."""
        self._image_stats = stats
        self.image_stats_panel.set_stats(stats)
        self._update_summary()

    def set_selection_stats(self, rows):
        """Display the complete current selection and update its summary count."""
        self._selected_count = sum(count for _, count in rows)
        self.selection_heading.setText(
            self.tr("Selected {count}").format(count=self._selected_count)
            if rows
            else self.tr("No objects selected")
        )
        self.selection_rows.clear()
        self.selection_rows.addItems(
            [f"{label}: {count}" for label, count in rows]
        )
        self._update_summary()

    def _update_summary(self):
        stats = self._image_stats
        if stats is None:
            return
        objects = (
            f"{stats.visible_count}/{stats.total_count}"
            if stats.filter_active
            else stats.total_count
        )
        self.summary.setText(
            self.tr(
                "Objects {objects} · {categories} classes · {groups} groups · Selected {selected}"
            ).format(
                objects=objects,
                categories=len(stats.category_rows),
                groups=stats.valid_group_count,
                selected=self._selected_count,
            )
        )
        self.summary.setToolTip(self.summary.text())

    def _remember_active_tab(self, index):
        if not self._switching_layout_mode and index >= 0:
            self._active_tab = index

    def _cache_outer_splitter(self):
        sizes = self.outer_splitter.sizes()
        if len(sizes) == 2 and all(size > 0 for size in sizes):
            self._cached_outer_splitter_state = self.outer_splitter.saveState()

    def _switch_layout_mode(self, mode):
        previous = self._layout_mode
        if previous == "wide":
            self._cache_outer_splitter()
        if previous is not None and self.ops_container.isVisible():
            self._save_splitters()
        self._visibility_timer.stop()
        focus = QtWidgets.QApplication.focusWidget()
        self._switching_layout_mode = True
        try:
            self._layout_mode = mode
            if mode == "wide":
                while self.mode_tabs.count():
                    self.mode_tabs.removeTab(0)
                self.outer_splitter.addWidget(self.ops_container)
                self.outer_splitter.addWidget(self.stats_container)
                self.ops_container.show()
                self.stats_container.show()
                self._content.setCurrentWidget(self.outer_splitter)
                state = self._cached_outer_splitter_state
                if not isinstance(
                    state, QtCore.QByteArray
                ) or not self.outer_splitter.restoreState(state):
                    self.outer_splitter.setSizes([690, 460])
            else:
                self.mode_tabs.addTab(
                    self.ops_container, self.tr("Operations")
                )
                self.mode_tabs.addTab(
                    self.stats_container, self.tr("Statistics")
                )
                self.mode_tabs.setCurrentIndex(self._active_tab)
                self._content.setCurrentWidget(self.mode_tabs)
            self._update_column_visibility()
        finally:
            self._switching_layout_mode = False
        if focus is not None and focus.window() is self and focus.isVisible():
            focus.setFocus()

    def resizeEvent(self, event):
        """Switch layout only when the width crosses a hysteresis threshold."""
        super().resizeEvent(event)
        if self._switching_layout_mode:
            return
        width = event.size().width()
        if self._layout_mode == "wide" and width <= 980:
            self._switch_layout_mode("compact")
        elif self._layout_mode == "compact" and width >= 1020:
            self._switch_layout_mode("wide")

    def _take_sidebar_panels(self):
        view = self._view
        attributes = QtWidgets.QWidget(self)
        attributes_layout = QtWidgets.QVBoxLayout(attributes)
        attributes_layout.setContentsMargins(0, 0, 0, 0)
        attributes_layout.setSpacing(view.right_sidebar_layout.spacing())
        _move_panel(view.shape_attributes, attributes_layout)
        attributes_layout.setAlignment(
            view.shape_attributes, Qt.AlignmentFlag.AlignCenter
        )
        _move_panel(view.scroll_area, attributes_layout)

        files = QtWidgets.QWidget(self)
        files_layout = QtWidgets.QVBoxLayout(files)
        files_layout.setContentsMargins(0, 0, 0, 0)
        files_layout.setSpacing(view.right_sidebar_layout.spacing())
        view.right_sidebar_layout.removeItem(view.file_search_row)
        files_layout.addLayout(view.file_search_row)
        _move_panel(view.files_panel, files_layout)
        return {
            "thumbnail": view.thumbnail_container,
            "attributes": attributes,
            "description": view.desc_panel,
            "flags": view.flag_dock,
            "labels": view.labels_panel,
            "objects": view.objects_panel,
            "files": files,
        }

    def return_panels(self):
        """Restore the original layout order, spacing and explicit visibility."""
        app = QtWidgets.QApplication.instance()
        app.removeEventFilter(self)
        app.screenRemoved.disconnect(self._screen_removed)
        self._visibility_timer.stop()
        self._view.window().statusBar().messageChanged.disconnect(
            self.status_bar.showMessage
        )
        self._view.actions.overview.changed.disconnect(
            self.filter_bar._sync_overview
        )
        self._release_canvas_keys()
        view = self._view
        layout = view.right_sidebar_layout
        for panel in (
            view.thumbnail_container,
            view.shape_attributes,
            view.scroll_area,
            view.desc_panel,
            view.flag_dock,
            view.labels_panel,
            view.objects_panel,
        ):
            _move_panel(panel, layout)
        layout.setAlignment(
            view.shape_attributes, Qt.AlignmentFlag.AlignCenter
        )
        self._panels["files"].layout().removeItem(view.file_search_row)
        layout.addLayout(view.file_search_row)
        _move_panel(view.files_panel, layout)
        self.hide()
        self.deleteLater()

    def set_column_count(self, count):
        """Rearrange visible and hidden panels using the selected column mode."""
        if count == self._column_count:
            return
        if self._column_count:
            self._save_splitters()
        self._column_count = count
        self.filter_bar.columns.setCurrentIndex(
            self.filter_bar.columns.findData(count)
        )
        # Move all panels out first so intra-column moves cannot affect order.
        hidden = {
            name: panel.isHidden() for name, panel in self._panels.items()
        }
        for panel in self._panels.values():
            panel.setParent(self)
        for column, names in zip(self.columns, _PANEL_COLUMNS[count]):
            for name in names:
                panel = self._panels[name]
                column.addWidget(panel)
                panel.setVisible(not hidden[name])
        self._update_column_visibility()
        for key, splitter in self._splitters():
            state = self._settings.value(key)
            if not isinstance(
                state, QtCore.QByteArray
            ) or not splitter.restoreState(state):
                splitter.setSizes([1000] * splitter.count())

    def _update_column_visibility(self):
        self._panels["attributes"].setVisible(
            not self._view.scroll_area.isHidden()
        )
        newly_visible = []
        for index, column in enumerate(self.columns):
            was_hidden = column.isHidden()
            visible = any(
                not column.widget(i).isHidden() for i in range(column.count())
            )
            column.setVisible(visible)
            if was_hidden and visible:
                newly_visible.append(index)
        if not newly_visible:
            return
        sizes = self.splitter.sizes()
        if any(
            index < len(sizes) and sizes[index] == 0 for index in newly_visible
        ):
            visible_indices = [
                i for i, col in enumerate(self.columns) if not col.isHidden()
            ]
            total = sum(sizes) or max(self.splitter.width(), 600)
            share = max(120, total // max(len(visible_indices), 1))
            self.splitter.setSizes(
                [
                    share if i in visible_indices else 0
                    for i in range(len(self.columns))
                ]
            )

    def _splitters(self):
        key = f"{_SETTINGS}/splitter_state/{self._column_count}"
        yield f"{key}/horizontal", self.splitter
        for index, column in enumerate(self.columns[: self._column_count]):
            yield f"{key}/vertical_{index}", column

    def _save_splitters(self):
        for key, splitter in self._splitters():
            if any(splitter.sizes()):
                self._settings.setValue(key, splitter.saveState())

    def save_layout(self):
        """Persist geometry and the current mode before returning the panels."""
        self._settings.setValue(f"{_SETTINGS}/geometry", self.saveGeometry())
        screen = self.screen()
        if screen is not None:
            self._settings.setValue(f"{_SETTINGS}/screen", screen.name())
        self._settings.setValue(
            f"{_SETTINGS}/column_count", self._column_count
        )
        self._save_splitters()
        if self._layout_mode == "wide":
            self._cache_outer_splitter()
        if isinstance(self._cached_outer_splitter_state, QtCore.QByteArray):
            self._settings.setValue(
                f"{_SETTINGS}/outer_splitter",
                self._cached_outer_splitter_state,
            )
        self._settings.setValue(f"{_SETTINGS}/active_tab", self._active_tab)

    def _ensure_on_screen(self, force=False):
        screens = QtGui.QGuiApplication.screens()
        if not force and _usable_geometry(
            self.frameGeometry(),
            [screen.availableGeometry() for screen in screens],
        ):
            return
        primary = QtGui.QGuiApplication.primaryScreen()
        if primary is not None:
            if self.isMaximized() or self.isFullScreen():
                self.setWindowState(Qt.WindowState.WindowNoState)
            self.setGeometry(
                _center_on_screen(self.size(), primary.availableGeometry())
            )

    def _screen_removed(self, screen):
        if self.isVisible():
            self._recheck_screen.emit(self.screen() == screen)

    def closeEvent(self, event):
        """Hand the panels back when the user closes this window."""
        self.return_requested.emit()
        super().closeEvent(event)

    def eventFilter(self, watched, event):
        """Track hidden panels and route labeling shortcuts from this window."""
        event_type = event.type()
        if (
            not self._switching_layout_mode
            and event_type
            in (
                QtCore.QEvent.Type.ShowToParent,
                QtCore.QEvent.Type.HideToParent,
            )
            and (
                watched in self._panels.values()
                or watched is self._view.scroll_area
            )
        ):
            self._visibility_timer.start()
        if (
            watched is self
            and event_type == QtCore.QEvent.Type.WindowDeactivate
        ):
            self._shortcut_prefix.clear()
            self._release_canvas_keys()
        if event_type in (
            QtCore.QEvent.Type.KeyPress,
            QtCore.QEvent.Type.KeyRelease,
        ):
            return self._route_key(watched, event)
        return False

    def _route_key(self, watched, event):
        if (
            not isinstance(watched, QtWidgets.QWidget)
            or watched.window() is not self
        ):
            return False
        app = QtWidgets.QApplication
        if app.activePopupWidget() or app.activeModalWidget():
            return False
        key = event.key()
        if event.type() == QtCore.QEvent.Type.KeyRelease:
            if key in self._forwarded_keys:
                if not event.isAutoRepeat():
                    self._forwarded_keys.discard(key)
                self._send_canvas_key(event)
                return True
            return False
        focus = app.focusWidget() or watched
        if self._keep_local_key(focus, key):
            self._shortcut_prefix.clear()
            return False
        if self._view.canvas.handle_overlap_key(event):
            return True
        if key not in _MODIFIER_KEYS and self._trigger_shortcut(event):
            return True
        if key in _CANVAS_KEYS:
            self._forwarded_keys.add(key)
            self._send_canvas_key(event)
            return True
        return False

    def _keep_local_key(self, widget, key):
        while widget is not None and widget is not self:
            if isinstance(widget, _TEXT_EDITORS):
                return True
            if isinstance(widget, QtWidgets.QComboBox) and widget.isEditable():
                return True
            if key in _NAVIGATION_KEYS and isinstance(
                widget, (QtWidgets.QAbstractItemView, QtWidgets.QComboBox)
            ):
                return True
            if key == Qt.Key.Key_Space and isinstance(
                widget, QtWidgets.QAbstractButton
            ):
                return True
            widget = widget.parentWidget()
        return False

    def _trigger_shortcut(self, event):
        self._shortcut_prefix.append(event.keyCombination())
        sequence = QtGui.QKeySequence(*self._shortcut_prefix)
        exact = []
        partial = False
        main = self._view.window()
        for action in main.findChildren(QtGui.QAction):
            if not (
                action.isEnabled()
                and action.isVisible()
                and action.shortcuts()
            ):
                continue
            matches = [
                sequence.matches(shortcut) for shortcut in action.shortcuts()
            ]
            if any(matches) and self._in_main_shortcut_context(action, main):
                if QtGui.QKeySequence.SequenceMatch.ExactMatch in matches:
                    exact.append(action)
                elif QtGui.QKeySequence.SequenceMatch.PartialMatch in matches:
                    partial = True
        if exact:
            self._shortcut_prefix.clear()
            if len(exact) == 1:
                if exact[0].autoRepeat() or not event.isAutoRepeat():
                    exact[0].trigger()
                return True
            return False
        if partial:
            self._shortcut_timer.start()
            return True
        self._shortcut_prefix.clear()
        return False

    def _in_main_shortcut_context(self, action, main):
        context = action.shortcutContext()
        canvas = self._view.canvas
        for widget in action.associatedObjects():
            while isinstance(widget, QtWidgets.QMenu):
                widget = widget.parentWidget()
            if (
                not isinstance(widget, QtWidgets.QWidget)
                or widget.window() is not main
            ):
                continue
            if context == Qt.ShortcutContext.WindowShortcut:
                return True
            if (
                context == Qt.ShortcutContext.WidgetShortcut
                and widget is canvas
            ):
                return True
            if context == Qt.ShortcutContext.WidgetWithChildrenShortcut and (
                widget is canvas or widget.isAncestorOf(canvas)
            ):
                return True
        return False

    def _send_canvas_key(self, event):
        copy = QtGui.QKeyEvent(
            event.type(),
            event.key(),
            event.modifiers(),
            event.text(),
            event.isAutoRepeat(),
            event.count(),
        )
        copy.setAccepted(False)
        QtWidgets.QApplication.sendEvent(self._view.canvas, copy)
        if (
            not copy.isAccepted()
            and event.type() == QtCore.QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Escape
        ):
            QtWidgets.QApplication.sendEvent(self._view, copy)

    def _release_canvas_keys(self):
        for key in self._forwarded_keys:
            self._send_canvas_key(
                QtGui.QKeyEvent(
                    QtCore.QEvent.Type.KeyRelease,
                    key,
                    Qt.KeyboardModifier.NoModifier,
                )
            )
        self._forwarded_keys.clear()
