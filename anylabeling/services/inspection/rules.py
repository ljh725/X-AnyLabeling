"""Basic Inspector checks on raw annotation JSON."""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from anylabeling.annotation_schema import SHAPE_ID_FIELD


@dataclass(frozen=True)
class Annotation:
    """Distinguish missing sources, malformed JSON and parsed data."""

    document: Any = None
    parse_error: str | None = None
    source_error: str | None = None
    object_indices: tuple[int, ...] | None = None
    saved_source: "Annotation | None" = None

    @staticmethod
    def from_json(text: str | bytes | None) -> "Annotation":
        """Decode the annotation without normalizing values for the canvas."""
        if text is None:
            return Annotation(source_error="缺少标注 JSON")
        try:
            return Annotation(json.loads(text))
        except (ValueError, RecursionError) as exc:
            return Annotation(parse_error=str(exc))

    @property
    def shapes(self) -> list | None:
        """Return the input shape list when its container is valid."""
        if isinstance(self.document, dict):
            shapes = self.document.get("shapes")
            if isinstance(shapes, list):
                return shapes
        return None

    def objects(self):
        """Yield shape records with their original file positions."""
        shapes = self.shapes or ()
        indices = self.object_indices
        records = (
            enumerate(shapes)
            if indices is None
            else ((index, shapes[index]) for index in indices)
        )
        for index, shape in records:
            if isinstance(shape, dict):
                yield index, shape

    def with_objects(self, indices):
        """Restrict object iteration while preserving positions and image data."""
        return replace(self, object_indices=tuple(sorted(indices)))


def read_annotation(path):
    """Read source JSON and distinguish I/O failures from malformed content."""
    try:
        return Annotation.from_json(path.read_bytes())
    except OSError as exc:
        return Annotation(source_error=f"无法读取标注 JSON：{exc.strerror}")


@dataclass(frozen=True)
class ShapeReference:
    """Refer to a raw shape and its identity when present in the file."""

    shape_index: int
    shape_id: str | None
    label: str | None
    group_id: int | None = None

    @classmethod
    def from_shape(cls, index, shape, group_id=None):
        """Keep the original position and any stored stable identifier."""
        shape_id = shape.get(SHAPE_ID_FIELD)
        label = shape.get("label")
        return cls(
            index,
            shape_id if isinstance(shape_id, str) else None,
            label if isinstance(label, str) else None,
            group_id,
        )


@dataclass(frozen=True)
class BranchEvidence:
    """Store a matched condition together with its values and cut points."""

    name: str
    severity: str
    metrics: tuple[tuple[str, float], ...]
    thresholds: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class Issue:
    """Describe an issue and any related shapes or suggested owners."""

    reason: str
    shape_index: int | None = None
    shape_id: str | None = None
    group_id: int | None = None
    related_shapes: tuple[ShapeReference, ...] = ()
    suggested_owners: tuple[ShapeReference, ...] = ()
    severity: str | None = None
    branches: tuple[BranchEvidence, ...] = ()
    shape_label: str | None = None


@dataclass(frozen=True)
class CheckOutcome:
    """Describe issues or explain why no object could be checked."""

    issues: tuple[Issue, ...] = ()
    inapplicable_reason: str | None = None
    not_executed_reason: str | None = None
    note: str | None = None


def shape_issue(reason, index, shape, *, group_id=None, suggested_owners=()):
    """Attach single-shape evidence without manufacturing an identity."""
    shape_id = shape.get(SHAPE_ID_FIELD)
    label = shape.get("label")
    return Issue(
        reason,
        index,
        shape_id if isinstance(shape_id, str) else None,
        group_id=group_id,
        suggested_owners=suggested_owners,
        shape_label=label if isinstance(label, str) else None,
    )


def json_structure(annotation, params):
    """Check the JSON root, shape container and individual shape records."""
    if annotation.parse_error:
        return CheckOutcome(
            (Issue(f"无法解析 JSON：{annotation.parse_error}"),)
        )
    if not isinstance(annotation.document, dict):
        return CheckOutcome((Issue("JSON 顶层必须为对象"),))
    if annotation.shapes is None:
        return CheckOutcome((Issue("shapes 缺失或不是列表"),))
    indexes = [
        str(index + 1)
        for index, shape in enumerate(annotation.shapes)
        if not isinstance(shape, dict)
    ]
    if indexes:
        return CheckOutcome(
            (Issue(f"shapes 中以下条目不是对象：{', '.join(indexes)}"),)
        )
    return CheckOutcome()


def is_empty_value(value):
    """Treat missing or blank values as empty while preserving zero and false."""
    if isinstance(value, str):
        return not value.strip()
    return value is None or (
        isinstance(value, (list, tuple, Mapping)) and not value
    )


def required_fields(annotation, params):
    """Check configured shape fields and the policy for empty images."""
    if not annotation.shapes and not params["allow_empty_image"]:
        return CheckOutcome((Issue("图片没有标注对象"),))
    issues = []
    checked = False
    for index, shape in annotation.objects():
        checked = True
        empty = [
            field
            for field in params["fields"]
            if is_empty_value(shape.get(field))
        ]
        if empty:
            issues.append(
                shape_issue(
                    f"字段缺失或为空：{', '.join(empty)}", index, shape
                )
            )
    return CheckOutcome(tuple(issues), None if checked else "没有标注对象")


def points_count(annotation, params):
    """Check the point counts declared for each supported shape type."""
    exact = params["exact_counts"]
    minimum = params["min_counts"]
    issues = []
    checked = False
    for index, shape in annotation.objects():
        kind, points = shape.get("shape_type"), shape.get("points")
        if not isinstance(kind, str) or not isinstance(points, list):
            continue
        if kind in exact:
            matches = len(points) in exact[kind]
            expected = f"允许点数为 {', '.join(map(str, exact[kind]))}"
        elif kind in minimum:
            matches = len(points) >= minimum[kind]
            expected = f"至少 {minimum[kind]} 个点"
        else:
            continue
        checked = True
        if not matches:
            issues.append(
                shape_issue(
                    f"{kind} 有 {len(points)} 个点，{expected}", index, shape
                )
            )
    return CheckOutcome(
        tuple(issues), None if checked else "没有可检查点数的对象"
    )


def _finite_number(value):
    return type(value) is int or (
        type(value) is float and math.isfinite(value)
    )


def _coordinate_error(points, numeric_types, require_pairs, reject_non_finite):
    if not isinstance(points, list):
        return "points 必须为列表"
    min_values = 2 if require_pairs else 1
    for number, point in enumerate(points, start=1):
        if (
            not isinstance(point, list)
            or len(point) < min_values
            or (require_pairs and len(point) != 2)
        ):
            return f"第 {number} 个点的坐标列表长度不符合要求"
        for value in point:
            if type(value).__name__ not in numeric_types:
                return f"第 {number} 个点含不允许的坐标类型"
            if reject_non_finite and not _finite_number(value):
                return f"第 {number} 个点含非有限数值"
    return None


def coordinate_format(annotation, params):
    """Check coordinate containers, scalar types and finite values."""
    issues = []
    checked = False
    numeric_types = {"int", "float"} & set(params["numeric_types"])
    for index, shape in annotation.objects():
        if "points" not in shape:
            continue
        checked = True
        reason = _coordinate_error(
            shape["points"],
            numeric_types,
            params["require_pairs"],
            params["reject_non_finite"],
        )
        if reason:
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(tuple(issues), None if checked else "没有 points 字段")


def is_xy_pair(point):
    """Recognize a two-coordinate JSON point with finite numeric values."""
    return (
        isinstance(point, list)
        and len(point) == 2
        and all(_finite_number(value) for value in point)
    )


def rectangle_bounds(shape):
    """Return the axis-aligned bounds of valid rectangle coordinates."""
    points = shape.get("points")
    kind = shape.get("shape_type")
    if kind not in ("rectangle", "rotation") or not isinstance(points, list):
        return None
    valid_count = len(points) == 4 or (
        kind == "rectangle" and len(points) == 2
    )
    if not valid_count or not all(is_xy_pair(point) for point in points):
        return None
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def bbox_geometry_valid(annotation, params):
    """Check positive width, height and configured dimensions of rectangles."""
    issues = []
    checked = False
    for index, shape in annotation.objects():
        bounds = rectangle_bounds(shape)
        if bounds is None:
            continue
        checked = True
        left, top, right, bottom = bounds
        width, height = right - left, bottom - top
        if (
            min(width, height) <= 0
            or min(width, height) < params["min_side"]
            or width * height < params["min_area"]
        ):
            reason = (
                f"边界框宽高为 {width} × {height}，"
                f"最小面积 {params['min_area']}，最小边长 {params['min_side']}"
            )
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(
        tuple(issues), None if checked else "没有坐标有效的矩形"
    )


def image_bounds(annotation, params):
    """Check all usable point pairs against the declared image size."""
    width = annotation.document["imageWidth"]
    height = annotation.document["imageHeight"]
    tolerance = params["tolerance_px"]
    right, bottom = width + tolerance, height + tolerance
    issues = []
    checked = False
    for index, shape in annotation.objects():
        points = shape.get("points")
        if not isinstance(points, list):
            continue
        outside = []
        for number, point in enumerate(points, start=1):
            if not is_xy_pair(point):
                continue
            checked = True
            x, y = point
            if not (-tolerance <= x <= right and -tolerance <= y <= bottom):
                outside.append(f"{number}: ({x}, {y})")
        if outside:
            reason = (
                f"坐标超出 {width} × {height} 图片范围（容差 {tolerance}）："
                f"{', '.join(outside)}"
            )
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(tuple(issues), None if checked else "没有有效坐标对")
