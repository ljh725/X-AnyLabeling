"""Tests for rectangle center icons, settings and the per-image legend."""

from dataclasses import replace

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from anylabeling import user_config
from anylabeling.config import get_config
from anylabeling.services.auto_labeling.types import AutoLabelingMode
from anylabeling.views.labeling.label_widget import LabelingWidget
from anylabeling.views.labeling.rectangle_center_display import (
    PREFERENCE,
    RectangleCenterConfigError,
    RectangleCenterDefinition,
    RectangleCenterPreferences,
    read_rectangle_center_preferences,
)
from anylabeling.views.labeling.shape import Shape
from anylabeling.views.labeling.widgets.canvas import Canvas
from anylabeling.views.labeling.widgets.rectangle_center_display_dialog import (
    RectangleCenterDisplayDialog,
    RectangleCenterLegend,
)
from anylabeling.views.labeling.widgets.rectangle_center_markers import (
    default_symbol_for_label,
    rectangle_center,
)


def make_rectangle(x, y, w, h, label="car", color="#ff5500"):
    shape = Shape(label=label, shape_type="rectangle")
    shape.line_color = QtGui.QColor(color)
    shape.points = [
        QtCore.QPointF(x, y),
        QtCore.QPointF(x + w, y),
        QtCore.QPointF(x + w, y + h),
        QtCore.QPointF(x, y + h),
    ]
    shape.close()
    return shape


@pytest.fixture
def canvas(qt_application):
    widget = Canvas(parent=None)
    pixmap = QtGui.QPixmap(200, 200)
    pixmap.fill(QtGui.QColor("black"))
    widget.load_pixmap(pixmap)
    widget.resize(200, 200)
    yield widget


def test_preferences_validation_and_roundtrip():
    default = read_rectangle_center_preferences(None)
    assert not default.enabled
    assert not default.legend
    assert default.show_outline_on_hover_or_select
    assert read_rectangle_center_preferences(default.to_config()) == default
    old_config = {"enabled": True, "symbol_size": 17}
    assert read_rectangle_center_preferences(old_config) == replace(
        default, enabled=True, symbol_size=17
    )
    old_color = {"label": "car", "symbol": "diamond", "color": "#80ff5500"}
    migrated = read_rectangle_center_preferences({"definitions": [old_color]})
    assert migrated.definitions[0].color == "#ff550080"
    assert read_rectangle_center_preferences(migrated.to_config()) == migrated
    with pytest.raises(RectangleCenterConfigError, match="invalid"):
        read_rectangle_center_preferences({"legend": "false"})

    custom = RectangleCenterPreferences(
        enabled=True,
        symbol_size=14,
        show_outline_on_hover_or_select=True,
        legend=True,
        definitions=(
            RectangleCenterDefinition("car", "diamond", "#00ff88"),
            RectangleCenterDefinition("person", "square"),
        ),
    )
    assert read_rectangle_center_preferences(custom.to_config()) == custom
    assert set(custom.by_label()) == {"car", "person"}

    with pytest.raises(RectangleCenterConfigError, match="duplicate_label"):
        read_rectangle_center_preferences(
            {
                "definitions": [
                    {"label": "car", "symbol": "diamond"},
                    {"label": "car", "symbol": "circle"},
                ]
            }
        )

    with pytest.raises(RectangleCenterConfigError, match="color"):
        read_rectangle_center_preferences(
            {"definitions": [{"label": "car", "symbol": "diamond", "color": "red"}]}
        )


def test_center_calculation_and_category_style(canvas):
    rect = make_rectangle(20, 40, 60, 80, label="car", color="#22aa44")
    center = rectangle_center(rect)
    assert center == QtCore.QPointF(50, 80)

    prefs = RectangleCenterPreferences(
        enabled=True,
        symbol_size=13,
        definitions=(
            RectangleCenterDefinition("car", "triangle_up"),
            RectangleCenterDefinition("truck", "hexagon", "#ff00aa"),
        ),
    )
    canvas.set_rectangle_center_preferences(prefs)
    markers = canvas.rectangle_center_markers

    symbol, size, color = markers.style(rect)
    assert symbol == "triangle_up"
    assert size == 13
    assert color == QtGui.QColor("#22aa44")

    truck = make_rectangle(10, 10, 40, 40, label="truck", color="#112233")
    _, _, truck_color = markers.style(truck)
    assert truck_color == QtGui.QColor("#ff00aa")

    bus = make_rectangle(10, 10, 40, 40, label="bus", color="#334455")
    bus_symbol, _, bus_color = markers.style(bus)
    assert bus_symbol == default_symbol_for_label("bus")
    assert bus_color == QtGui.QColor("#334455")


def test_canvas_hides_box_shows_center_and_reveals_outline(canvas):
    rect = make_rectangle(20, 20, 100, 100, label="car", color="#00ff00")
    canvas.load_shapes([rect])

    outside_pos = (
        canvas._image_to_widget_transform().map(QtCore.QPointF(5, 5)).toPoint()
    )
    edge_pos = (
        canvas._image_to_widget_transform().map(QtCore.QPointF(20, 70)).toPoint()
    )
    center_pos = (
        canvas._image_to_widget_transform().map(QtCore.QPointF(70, 70)).toPoint()
    )

    # Disabled: box outline is painted at edge_pos.
    canvas.set_rectangle_center_preferences(
        RectangleCenterPreferences(enabled=False, symbol_size=12)
    )
    legacy_image = canvas.grab().toImage()
    bg_color = legacy_image.pixelColor(outside_pos)
    assert legacy_image.pixelColor(edge_pos) != bg_color

    # Enabled (unselected, unhovered): edge_pos matches background,
    # while center_pos renders the center icon.
    canvas.set_rectangle_center_preferences(
        RectangleCenterPreferences(enabled=True, symbol_size=12)
    )
    hidden_image = canvas.grab().toImage()
    assert hidden_image.pixelColor(edge_pos) == bg_color
    assert hidden_image.pixelColor(center_pos) != bg_color

    # Selected: outline is revealed while center icon stays rendered.
    rect.selected = True
    selected_image = canvas.grab().toImage()
    assert selected_image.pixelColor(edge_pos) != bg_color
    assert selected_image.pixelColor(center_pos) != bg_color


def test_canvas_hit_candidates_for_center_icon(canvas):
    outer = make_rectangle(10, 10, 140, 140, label="outer")
    inner = make_rectangle(50, 50, 60, 60, label="inner")
    canvas.load_shapes([outer, inner])
    canvas.set_rectangle_center_preferences(
        RectangleCenterPreferences(enabled=True, symbol_size=12)
    )

    # Outer edge is hidden, so clicking on outer's corner/interior away from
    # center icon does not hit outer.
    assert canvas._shape_hit_candidates(QtCore.QPointF(15, 15)) == []
    # Both share the exact center (80, 80); top-most (inner) wins first.
    hits = canvas._shape_hit_candidates(QtCore.QPointF(80, 80))
    assert hits == [inner, outer]


@pytest.fixture
def labeling_view(qt_application, tmp_path, monkeypatch):
    from anylabeling.resources import resources  # noqa: F401
    from anylabeling.services.auto_labeling import model_manager

    config_path = tmp_path / "config.yaml"
    config_path.write_text("{}", encoding="utf-8")
    config = get_config(str(config_path))
    monkeypatch.setattr(model_manager, "get_config", lambda: config)

    window = QtWidgets.QMainWindow()
    wrapper = QtWidgets.QWidget()
    wrapper.parent = window
    view = LabelingWidget(parent=wrapper, config=config)
    window.setCentralWidget(view)
    try:
        yield view, config_path
    finally:
        view.close()
        window.close()
        user_config.end_session()


def test_window_menu_toggle_and_persistence(labeling_view):
    view, config_path = labeling_view
    markers = view.canvas.rectangle_center_markers
    assert not markers.preferences.enabled
    assert not view._rectangle_center_enable_action.isChecked()
    assert not view._rectangle_center_legend_action.isChecked()

    view._rectangle_center_legend_action.trigger()
    assert markers.preferences.legend
    assert view._rectangle_center_legend_action.isChecked()
    assert not markers.preferences.enabled

    view._rectangle_center_enable_action.trigger()
    assert markers.preferences.enabled
    assert view._rectangle_center_enable_action.isChecked()

    user_config.end_session()
    persisted = read_rectangle_center_preferences(
        get_config(str(config_path))[PREFERENCE]
    )
    assert persisted.enabled
    assert persisted.legend


def test_legend_entries_match_first_rectangle_style(canvas):
    markers = canvas.rectangle_center_markers
    markers.configure(RectangleCenterPreferences(definitions=(
        RectangleCenterDefinition("person", "diamond", "#ff550080"),
    )))
    car = make_rectangle(5, 5, 15, 15, color="#114488")
    other_car = make_rectangle(20, 20, 15, 15, color="#334455")
    person = make_rectangle(35, 35, 15, 15, label="person")
    rotation = make_rectangle(45, 45, 15, 15, label="rotation")
    rotation.shape_type = "rotation"
    temporary = make_rectangle(60, 60, 15, 15, label=AutoLabelingMode.OBJECT)
    assert markers.legend_entries([car, rotation, temporary, other_car, person]) == (
        ("car", default_symbol_for_label("car"), QtGui.QColor("#114488")),
        ("person", "diamond", QtGui.QColor(255, 85, 0, 128)),
    )


def test_legend_scrolls_horizontally(qt_application):
    legend = RectangleCenterLegend()
    legend.resize(180, 60)
    legend.set_entries(
        tuple(
            (f"category {index}", "diamond", QtGui.QColor("#ff5500"))
            for index in range(16)
        ),
        40,
    )
    legend.show()
    try:
        qt_application.processEvents()
        assert legend.count() == 16
        assert legend.iconSize() == QtCore.QSize(44, 44)
        assert legend.horizontalScrollBar().maximum() > 0
        assert legend.verticalScrollBar().maximum() == 0
        assert not legend.item(0).icon().isNull()
        legend.set_entries((), 40)
        assert legend.isHidden()
    finally:
        legend.close()


def test_window_legend_follows_image_edits_and_visibility(labeling_view, tmp_path):
    view, config_path = labeling_view
    legend = view.rectangle_center_legend

    def labels():
        return [legend.item(i).text() for i in range(legend.count())]

    image = QtGui.QImage(150, 150, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("white"))
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"
    assert image.save(str(first_path))
    assert image.save(str(second_path))
    assert view.load_file(str(first_path))

    view._rectangle_center_legend_action.trigger()
    assert legend.isHidden()
    cars = [make_rectangle(x, 5, 15, 15) for x in (5, 25, 45)]
    people = [make_rectangle(x, 25, 15, 15, label="person") for x in (5, 25)]
    view.load_shapes(cars + people)
    assert labels() == ["car", "person"]
    assert not legend.isHidden()

    view.set_label_visibility("car", False)
    assert labels() == ["person"]
    view.set_label_visibility("car", True)
    assert labels() == ["car", "person"]
    assert view._apply_field_patch(
        [people[0]], {"label": "cyclist"}, {"label"}
    )
    assert labels() == ["car", "cyclist", "person"]
    view.canvas.select_shapes([people[1]])
    view.delete_selected_shape()
    assert labels() == ["car", "cyclist"]

    model = view.label_list.model()
    model.insertRow(0, model.takeRow(3))
    view.label_order_changed()
    assert labels() == ["cyclist", "car"]

    assert view.save_labels(str(first_path.with_suffix(".json")))
    view.set_clean()
    assert view.load_file(str(second_path))
    assert not labels()
    assert legend.isHidden()
    assert view._rectangle_center_legend_action.isChecked()
    assert view.load_file(str(first_path))
    assert labels() == ["cyclist", "car"]

    view._rectangle_center_legend_action.trigger()
    assert not labels()
    assert legend.isHidden()
    user_config.end_session()
    assert not get_config(str(config_path))[PREFERENCE]["legend"]


def test_display_manager_saves_and_keeps_draft_on_failure(
    labeling_view, tmp_path, monkeypatch
):
    view, config_path = labeling_view
    markers = view.canvas.rectangle_center_markers
    legend = view.rectangle_center_legend
    view.canvas.load_pixmap(QtGui.QPixmap(150, 150))
    car = make_rectangle(5, 5, 15, 15)
    person = make_rectangle(25, 5, 15, 15, label="person")
    view.load_shapes([car, person])
    view._rectangle_center_enable_action.trigger()
    view._rectangle_center_legend_action.trigger()
    original = markers.preferences
    original_icon = legend.item(0).icon().cacheKey()
    original_annotations = [shape.to_dict() for shape in view.canvas.shapes]
    original_config = config_path.read_bytes()

    dialogs = []
    monkeypatch.setattr(
        RectangleCenterDisplayDialog, "exec", lambda dialog: dialogs.append(dialog)
    )
    manager = next(
        action
        for action in view.menus.view.actions()
        if action.text() == "Rectangle Center Display Manager"
    )
    manager.trigger()
    dialog = dialogs.pop()
    dialog.show()
    dialog._symbol_size.setValue(26)
    dialog._show_outline.setChecked(False)
    for name in ("car", "person", "temporary"):
        dialog._add_definition()
        label, _, _ = dialog._row_editors(dialog._table.currentRow())
        label.setText(name)
    dialog._remove_definition()
    assert dialog._table.rowCount() == 2
    _, car_symbol, car_color = dialog._row_editors(0)
    car_symbol.setCurrentIndex(car_symbol.findData("diamond"))
    symbol_index = car_symbol.currentIndex()
    initial_preview = car_symbol.itemIcon(symbol_index).cacheKey()
    assert car_color.isClearButtonEnabled()
    car_color.setText("#112233")
    assert car_symbol.itemIcon(symbol_index).cacheKey() != initial_preview
    car_color.clear()

    _, _, person_color = dialog._row_editors(1)
    monkeypatch.setattr(
        QtWidgets.QColorDialog,
        "getColor",
        lambda *_: QtGui.QColor("#ff5500"),
    )
    person_color.parentWidget().findChild(QtWidgets.QPushButton).click()
    assert person_color.text() == "#ff5500"
    buttons = dialog.findChild(QtWidgets.QDialogButtonBox)
    save = buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save)

    errors = []
    monkeypatch.setattr(view, "error_message", lambda *message: errors.append(message))

    def fail_write(_):
        raise user_config.ConfigWriteError("test write failure")

    with monkeypatch.context() as patch:
        patch.setattr(user_config, "save_patch", fail_write)
        save.click()
        assert errors
        assert not dialog.isHidden()
        assert markers.preferences == original
        assert legend.item(0).icon().cacheKey() == original_icon
        assert config_path.read_bytes() == original_config
        assert dialog._symbol_size.value() == 26
        assert person_color.text() == "#ff5500"
        view._rectangle_center_legend_action.trigger()
        assert view._rectangle_center_legend_action.isChecked()

    save.click()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    assert not markers.preferences.show_outline_on_hover_or_select
    assert markers.style(car) == ("diamond", 26, car.line_color)
    assert markers.style(person)[2] == QtGui.QColor("#ff5500")
    assert legend.iconSize() == QtCore.QSize(30, 30)
    assert legend.item(0).icon().cacheKey() != original_icon
    assert [shape.to_dict() for shape in view.canvas.shapes] == original_annotations
    user_config.end_session()
    assert read_rectangle_center_preferences(
        get_config(str(config_path))[PREFERENCE]
    ) == markers.preferences


@pytest.mark.parametrize(
    ("label", "color", "message"),
    [
        (" ", "", "Enter a label"),
        (" car ", "", "already used"),
        ("person", "red", "#RRGGBB"),
    ],
)
def test_display_manager_rejects_invalid_presets(
    qt_application, monkeypatch, label, color, message
):
    warnings = []
    commits = []
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "warning", lambda *args: warnings.append(args[-1])
    )
    dialog = RectangleCenterDisplayDialog(
        RectangleCenterPreferences(definitions=(
            RectangleCenterDefinition("car", "diamond"),
        )),
        commits.append,
        lambda _: QtGui.QColor("gray"),
    )
    dialog._add_definition()
    label_input, _, color_input = dialog._row_editors(1)
    label_input.setText(label)
    color_input.setText(color)
    dialog.show()
    try:
        dialog._save()
        assert not commits
        assert not dialog.isHidden()
        assert message in warnings[-1]
        assert label_input.text() == label
        assert color_input.text() == color
    finally:
        dialog.close()


def test_rectangle_center_chinese_translations(qt_application):
    from anylabeling.resources import resources  # noqa: F401

    translator = QtCore.QTranslator()
    assert translator.load(":/languages/translations/zh_CN.qm")
    assert translator.translate(
        "LabelingWidget", "Rectangle Center Display Manager"
    ) == "矩形中心显示管理器"
    assert translator.translate(
        "RectangleCenterDisplayDialog", "Use label color"
    ) == "跟随类别颜色"
    assert translator.translate(
        "RectangleCenterLegend", "Rectangle Center Legend"
    ) == "矩形中心图例"
