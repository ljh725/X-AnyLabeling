"""Cover synchronous label manager initialization and scan cancellation."""

import json
from copy import deepcopy
from unittest.mock import Mock, call

import pytest
from PyQt6 import QtCore, QtWidgets

from anylabeling.views.labeling import label_widget
from anylabeling.views.labeling.widgets import label_dialog
from anylabeling.views.labeling.widgets.unique_label_qlist_widget import (
    UniqueLabelQListWidget,
)


@pytest.fixture
def label_parent():
    """Provide a Qt parent with an existing label and its settings."""
    parent = QtWidgets.QWidget()
    parent.file_list_widget = QtWidgets.QListWidget(parent)
    parent.unique_label_list = UniqueLabelQListWidget(parent)
    parent.output_dir = None
    parent._get_rgb_by_label = Mock(return_value=(0, 255, 0))
    existing = parent.unique_label_list.create_item_from_label("existing")
    parent.unique_label_list.addItem(existing)
    parent.label_info = {
        "existing": {
            "color": [30, 40, 50],
            "opacity": 100,
            "visible": False,
            "value": "pending",
            "delete": False,
        }
    }
    yield parent
    parent.close()


@pytest.fixture
def progress_factory(monkeypatch):
    """Record calls to the progress dialog for noninteractive scans."""
    factory = Mock()
    factory.return_value.wasCanceled.return_value = False
    monkeypatch.setattr(label_dialog, "QProgressDialog", factory)
    return factory


def _add_image(parent, directory, name, label=None):
    image = directory / f"{name}.png"
    parent.file_list_widget.addItem(str(image))
    if label is not None:
        image.with_suffix(".json").write_text(
            json.dumps({"shapes": [{"label": label}]}), encoding="utf-8"
        )
    return image


def test_scan_populates_table_and_counts_missing_json(
    label_parent, tmp_path, progress_factory
):
    """Complete all progress steps before publishing the collected labels."""
    _add_image(label_parent, tmp_path, "first", "cat")
    _add_image(label_parent, tmp_path, "unannotated")
    _add_image(label_parent, tmp_path, "last", "dog")

    dialog = label_dialog.LabelModifyDialog(label_parent)

    progress = progress_factory.return_value
    assert progress_factory.call_args.args[2:] == (0, 3, label_parent)
    progress.setWindowModality.assert_called_once_with(
        QtCore.Qt.WindowModality.WindowModal
    )
    assert progress.setValue.call_args_list == [call(i) for i in range(4)]
    progress.close.assert_called_once_with()
    assert not dialog._scan_canceled
    assert dialog.table_widget.rowCount() == 3
    assert [dialog.table_widget.item(i, 0).text() for i in range(3)] == [
        "cat",
        "dog",
        "existing",
    ]
    assert set(label_parent.label_info) == {"cat", "dog", "existing"}
    assert label_parent.label_info["existing"]["color"] == [30, 40, 50]
    assert label_parent.unique_label_list.count() == 3


@pytest.mark.parametrize("cancel_at", [1, 2], ids=["mid_scan", "final_step"])
def test_cancel_scan_preserves_labels(
    label_parent, tmp_path, monkeypatch, cancel_at
):
    """Deliver a real Cancel click through the modal progress event loop."""
    _add_image(label_parent, tmp_path, "first", "cat")
    _add_image(label_parent, tmp_path, "last", "dog")
    existing_info = label_parent.label_info["existing"]
    original_info = deepcopy(existing_info)
    existing_item = label_parent.unique_label_list.item(0)
    read_annotation = Mock(wraps=open)
    monkeypatch.setattr(label_dialog, "open", read_annotation, raising=False)
    close_progress = Mock()

    class ClickCancelProgress(QtWidgets.QProgressDialog):
        def setValue(self, value):
            if value == cancel_at:
                cancel_button = self.findChild(QtWidgets.QPushButton)
                QtCore.QTimer.singleShot(0, cancel_button.click)
            super().setValue(value)
            if value == 0:
                self.forceShow()

        def close(self):
            close_progress()
            return super().close()

    monkeypatch.setattr(label_dialog, "QProgressDialog", ClickCancelProgress)

    dialog = label_dialog.LabelModifyDialog(label_parent)

    assert dialog._scan_canceled
    assert not hasattr(dialog, "table_widget")
    assert read_annotation.call_count == cancel_at
    close_progress.assert_called_once_with()
    assert label_parent.label_info == {"existing": original_info}
    assert label_parent.label_info["existing"] is existing_info
    assert label_parent.unique_label_list.count() == 1
    assert label_parent.unique_label_list.item(0) is existing_item
    label_parent._get_rgb_by_label.assert_not_called()


def test_manager_entry_skips_exec_after_cancel(label_parent, monkeypatch):
    """Keep the manager closed when its constructor reports cancellation."""
    dialog = Mock(_scan_canceled=True)
    monkeypatch.setattr(
        label_widget, "LabelModifyDialog", Mock(return_value=dialog)
    )

    label_widget.LabelingWidget.label_manager(label_parent)

    dialog.exec.assert_not_called()


def test_no_images_initializes_existing_labels(label_parent, progress_factory):
    """Build the table from existing labels without creating progress UI."""
    dialog = label_dialog.LabelModifyDialog(label_parent)

    progress_factory.assert_not_called()
    assert not dialog._scan_canceled
    assert dialog.table_widget.rowCount() == 1
    assert dialog.table_widget.item(0, 0).text() == "existing"
    assert label_parent.label_info["existing"]["value"] is None


def test_scan_exception_closes_progress(
    label_parent, tmp_path, progress_factory
):
    """Close progress and preserve existing labels if JSON decoding fails."""
    image = _add_image(label_parent, tmp_path, "invalid")
    image.with_suffix(".json").write_text("{", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        label_dialog.LabelModifyDialog(label_parent)

    progress_factory.return_value.close.assert_called_once_with()
    assert label_parent.label_info["existing"]["value"] == "pending"
    label_parent._get_rgb_by_label.assert_not_called()
