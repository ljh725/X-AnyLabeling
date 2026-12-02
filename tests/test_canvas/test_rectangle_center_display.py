"""Tests for rectangle center icon display and hit testing."""

from dataclasses import replace

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from anylabeling.config import get_config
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
    assert default.show_outline_on_hover_or_select
    assert read_rectangle_center_preferences(default.to_config()) == default

    custom = RectangleCenterPreferences(
        enabled=True,
        symbol_size=14,
        show_outline_on_hover_or_select=True,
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


def test_window_menu_toggle_and_persistence(
    qt_application, tmp_path, monkeypatch
):
    from anylabeling import user_config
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
        assert not view.canvas.rectangle_center_markers.preferences.enabled
        assert not view._rectangle_center_enable_action.isChecked()

        view._rectangle_center_enable_action.trigger()
        assert view.canvas.rectangle_center_markers.preferences.enabled
        assert view._rectangle_center_enable_action.isChecked()

        user_config.end_session()
        persisted = read_rectangle_center_preferences(
            get_config(str(config_path))[PREFERENCE]
        )
        assert persisted.enabled
    finally:
        view.close()
        window.close()
        user_config.end_session()
