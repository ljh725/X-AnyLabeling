"""Host the original sidebar panels in a separate labeling window."""

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

_SETTINGS = "companion_bar"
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
    """Expose the labeling view's filter state and companion layout selector."""

    def __init__(self, view, parent):
        super().__init__(parent)
        self._view = view
        self.label = QtWidgets.QToolButton()
        self.label.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.label.setMenu(view.create_label_filter_menu(self.label))
        self.label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        self.group_id = QtWidgets.QComboBox()
        self.mode = QtWidgets.QComboBox()
        self.mode.setAccessibleName(view.tr("Filter Display"))
        for mode, title in view.shape_filter_modes():
            self.mode.addItem(title, mode)
        self.invert = QtWidgets.QCheckBox(self.tr("Invert Filter Result"))
        self.clear = QtWidgets.QPushButton(self.tr("Clear Filters"))
        self.filter_status = QtWidgets.QLabel()
        self.columns = QtWidgets.QComboBox()
        self.columns.setAccessibleName(self.tr("Number of columns"))

        layout = QtWidgets.QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        adjust_policy = QtWidgets.QComboBox.SizeAdjustPolicy
        for column, (title, control) in enumerate(
            (
                (self.tr("Label"), self.label),
                (self.tr("Group ID"), self.group_id),
            )
        ):
            caption = QtWidgets.QLabel(title)
            caption.setBuddy(control)
            control.setAccessibleName(title)
            layout.addWidget(caption, 0, column * 2)
            layout.addWidget(control, 0, column * 2 + 1)
            layout.setColumnStretch(column * 2 + 1, 1)
        self.group_id.setMinimumContentsLength(6)
        self.group_id.setSizeAdjustPolicy(
            adjust_policy.AdjustToMinimumContentsLengthWithIcon
        )
        buttons = QtWidgets.QHBoxLayout()
        buttons.addWidget(self.invert)
        buttons.addWidget(self.clear)
        buttons.addStretch(1)
        buttons.addWidget(self.columns)
        layout.addLayout(buttons, 1, 0, 1, 4)
        layout.addWidget(self.mode, 2, 0, 1, 2)
        layout.addWidget(self.filter_status, 2, 2, 1, 2)
        inspection_controls = QtWidgets.QHBoxLayout()
        for action in (
            view.corner_brackets_action,
            view.hover_spotlight_action,
        ):
            button = QtWidgets.QToolButton(self)
            button.setDefaultAction(action)
            inspection_controls.addWidget(button)
        inspection_controls.addStretch(1)
        layout.addLayout(inspection_controls, 3, 0, 1, 4)

        for count in _PANEL_COLUMNS:
            self.columns.addItem(
                (
                    self.tr("1 column")
                    if count == 1
                    else self.tr("%n columns", None, count)
                ),
                count,
            )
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

    def sync(self):
        """Mirror the source options and selections without driving filters."""
        view = self._view
        view._populate_label_filter_menu(self.label.menu())
        label_count = len(view._active_label_filters)
        self.label.setText(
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
                for value in values:
                    combo.addItem(
                        self.tr("All") if value == "-1" else value, value
                    )
            combo.setCurrentIndex(combo.findData(source.currentText() or "-1"))
        with QtCore.QSignalBlocker(self.mode):
            self.mode.setCurrentIndex(
                self.mode.findData(view._shape_filter_mode)
            )
        status = view.shape_filter_status.text()
        self.filter_status.setText(status)
        self.filter_status.setVisible(bool(status))
        active = view._has_active_shape_filter()
        with QtCore.QSignalBlocker(self.invert):
            self.invert.setChecked(view._invert_shape_filter)
        self.invert.setEnabled(active)
        self.clear.setEnabled(active)


class CompanionBarWindow(QtWidgets.QWidget):
    """Arrange and persist the detached sidebar while its main window is open."""

    return_requested = QtCore.pyqtSignal()
    _recheck_screen = QtCore.pyqtSignal(bool)

    def __init__(self, view):
        main = view.window()
        super().__init__(main, Qt.WindowType.Window)
        self.setWindowTitle(self.tr("Companion Bar"))
        self.resize(820, 720)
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

        self.filter_bar = FilterBar(view, self)
        self.splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.columns = []
        for _ in _PANEL_COLUMNS:
            column = QtWidgets.QSplitter(Qt.Orientation.Vertical)
            column.setChildrenCollapsible(False)
            self.splitter.addWidget(column)
            self.columns.append(column)
        self.status_bar = QtWidgets.QStatusBar()
        self.selection_stats_status = QtWidgets.QLabel()
        self.selection_stats_status.setTextFormat(Qt.TextFormat.PlainText)
        self.selection_stats_status.setMinimumWidth(1)
        self.status_bar.addPermanentWidget(self.selection_stats_status)
        self.selection_stats_status.hide()
        self.status_bar.showMessage(main.statusBar().currentMessage())
        main.statusBar().messageChanged.connect(self.status_bar.showMessage)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.filter_bar)
        layout.addWidget(self.splitter, 1)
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
        if isinstance(geometry, QtCore.QByteArray):
            self.restoreGeometry(geometry)
        app = QtWidgets.QApplication.instance()
        saved_screen = self._settings.value(
            f"{_SETTINGS}/screen", "", type=str
        )
        self._ensure_on_screen(
            force=bool(saved_screen)
            and all(screen.name() != saved_screen for screen in app.screens())
        )
        self._recheck_screen.connect(
            self._ensure_on_screen, Qt.ConnectionType.QueuedConnection
        )
        app.screenRemoved.connect(self._screen_removed)
        app.installEventFilter(self)

    def set_selection_stats(self, text: str, tooltip: str) -> None:
        """Mirror the current canvas selection in the permanent status area."""
        self.selection_stats_status.setText(text)
        self.selection_stats_status.setToolTip(tooltip)
        self.selection_stats_status.setVisible(bool(text))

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
        if event_type in (
            QtCore.QEvent.Type.ShowToParent,
            QtCore.QEvent.Type.HideToParent,
        ) and (
            watched in self._panels.values()
            or watched is self._view.scroll_area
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
