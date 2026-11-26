"""Resolve Inspector findings through the native annotation navigation path."""

import os
from pathlib import Path

from anylabeling.annotation_schema import SHAPE_ID_FIELD
from anylabeling.services.inspection.rules import Annotation, json_structure
from anylabeling.views.labeling.utils import get_supported_image_extensions

from .results import path_key

OUTPUT_MISMATCH = (
    "The current labeling output path points to a different annotation."
)


def _same_path(current, target):
    return bool(current) and path_key(current) == path_key(target)


def _resolve_image(root, row):
    label = root / row.annotation
    if row.image:
        target = Path(os.path.abspath(root / row.image))
        if target.is_file():
            return target
        alternate = label.parent / target.name
        return alternate if alternate.is_file() else None
    extensions = get_supported_image_extensions()
    candidates = [
        path
        for path in label.parent.iterdir()
        if path.stem == label.stem
        and path.suffix.lower() in extensions
        and path.is_file()
    ]
    return candidates[0] if len(candidates) == 1 else None


def _open_file(view, path):
    filename = str(path)
    index = view.fn_to_index.get(filename)
    if index is not None and view.file_list_widget.currentRow() != index:
        # The ordinary file-selection signal owns the save prompt and its
        # selection rollback on cancellation.
        view.file_list_widget.setCurrentRow(index)
    else:
        if not view.may_continue():
            return False
        view.load_file(filename)
    return _same_path(view.filename, path)


def _sibling_image(root, row, annotation):
    image = annotation.document.get("imagePath")
    if (
        not isinstance(image, str)
        or not image
        or any(char in image for char in ("/", "\\", ":"))
    ):
        return None
    parts = Path(row.annotation).parts
    if parts[0].casefold() == "labels":
        candidate = root.joinpath("images", *parts[1:-1], image)
    elif root.name.casefold() == "labels":
        candidate = root.parent.joinpath("images", *parts[:-1], image)
    else:
        return None
    return candidate if candidate.is_file() else None


def _load_target(root, row, *, check_structure=False):
    label = root / row.annotation
    try:
        image = _resolve_image(root, row)
        if (
            image is not None
            and row.rule_id != "json_structure"
            and not check_structure
        ):
            return image, image, None
        annotation = Annotation.from_json(label.read_bytes())
    except OSError:
        return None, None, "Could not resolve the image for this annotation."
    if json_structure(annotation, {}).issues:
        return (
            None,
            None,
            "The annotation is malformed and could not be opened.",
        )
    if image is not None:
        return image, image, None
    image = _sibling_image(root, row, annotation)
    if image is not None:
        return image, image, None
    if row.image and annotation.document.get("imageData"):
        # LabelFile can load a document whose image exists only as imageData.
        return Path(os.path.abspath(root / row.image)), label, None
    return None, None, "Could not resolve the image for this annotation."


def navigate(view, root, row, *, use_scanned_annotation=False):
    """Open a finding's image and select only uniquely identified objects."""
    if view.canvas.is_brush_mode:
        return (
            False,
            "Finish the current brush edit before locating a finding.",
        )
    image, target, error = _load_target(
        root, row, check_structure=use_scanned_annotation
    )
    if error:
        return False, error
    label = root / row.annotation
    output = Path(view.output_dir) if view.output_dir else image.parent
    expected = output / image.with_suffix(".json").name
    current_label = view.get_label_file() if view.filename else None
    if not (
        _same_path(view.image_path, image) and _same_path(current_label, label)
    ):
        if not _same_path(expected, label) and not use_scanned_annotation:
            return False, OUTPUT_MISMATCH
        if use_scanned_annotation or str(target) not in view.fn_to_index:
            opened = view.open_image_with_annotation(str(target), str(label))
        else:
            opened = _open_file(view, target)
        if not opened or not _same_path(view.get_label_file(), label):
            return False, "The image was not opened."

    ids = row.stable_ids
    if ids is None:
        view.canvas.select_shapes([])
        return True, "The finding has no unique stable object ID."
    if not ids:
        view.canvas.select_shapes([])
        return True, None
    found = {}
    for shape in view.canvas.shapes:
        identity = getattr(shape, SHAPE_ID_FIELD, None)
        if identity in ids:
            found.setdefault(identity, []).append(shape)
    if any(len(found.get(identity, ())) != 1 for identity in ids):
        view.canvas.select_shapes([])
        return (
            True,
            "The referenced objects changed or are no longer available.",
        )
    view.canvas.select_shapes([found[identity][0] for identity in ids])
    return True, None
