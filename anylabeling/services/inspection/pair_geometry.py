"""Normalized rectangle pairs and beta.4-compatible overlap metrics."""

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from sys import float_info

from .rules import ShapeReference, rectangle_bounds


@dataclass(frozen=True)
class Rectangle:
    """Store a valid axis-aligned annotation box and its original object."""

    ref: ShapeReference
    bounds: tuple[float, float, float, float]

    @property
    def width(self):
        """Return the normalized horizontal extent."""
        return self.bounds[2] - self.bounds[0]

    @property
    def height(self):
        """Return the normalized vertical extent."""
        return self.bounds[3] - self.bounds[1]

    @property
    def area(self):
        """Return the box area in square pixels."""
        return self.width * self.height


def rectangles(annotation, *, labels=None):
    """Extract usable rectangles while preserving their source positions."""
    for index, shape in annotation.objects():
        label = shape.get("label")
        if (
            shape.get("shape_type") != "rectangle"
            or not isinstance(label, str)
            or not label.strip()
            or (labels is not None and label not in labels)
        ):
            continue
        bounds = rectangle_bounds(shape)
        if bounds is None:
            continue
        try:
            box = Rectangle(
                ShapeReference.from_shape(index, shape),
                tuple(float(edge) for edge in bounds),
            )
        except OverflowError:
            continue
        if box.width > 0 and box.height > 0 and 0 < box.area < math.inf:
            yield box


def candidate_pairs(boxes, edge_tolerance=0, *, involving=None):
    """Yield pairs that overlap or are within the exact-edge search gap."""
    ordered = sorted(boxes, key=lambda box: box.bounds[0])
    left_edges = [box.bounds[0] for box in ordered]
    affected = (
        []
        if involving is None
        else [
            index
            for index, box in enumerate(ordered)
            if box.ref.shape_index in involving
        ]
    )
    for index, first in enumerate(ordered):
        limit = bisect_right(left_edges, first.bounds[2] + edge_tolerance)
        neighbors = range(index + 1, limit)
        if involving is not None and first.ref.shape_index not in involving:
            neighbors = affected[
                bisect_right(affected, index) : bisect_left(affected, limit)
            ]
        for other in neighbors:
            second = ordered[other]
            if (
                second.bounds[1] <= first.bounds[3] + edge_tolerance
                and first.bounds[1] <= second.bounds[3] + edge_tolerance
            ):
                yield first, second


def edge_delta(first, second):
    """Return the maximum absolute difference between corresponding edges."""
    return max(abs(a - b) for a, b in zip(first.bounds, second.bounds))


def overlap(first, second):
    """Return the width and height of the intersection of two boxes."""
    a, b = first.bounds, second.bounds
    return (
        max(0.0, min(a[2], b[2]) - max(a[0], b[0])),
        max(0.0, min(a[3], b[3]) - max(a[1], b[1])),
    )


def smaller_coverage(first, second):
    """Return the fraction of the smaller rectangle covered by the pair."""
    width, height = overlap(first, second)
    return width * height / min(first.area, second.area)


def _finite_ratio(value, reference):
    return max(-float_info.max, min(float_info.max, value / reference))


def top_alignment_metrics(first, second):
    """Measure downward extension relative to the box with smaller area."""
    small, large = sorted(
        (first, second), key=lambda box: (box.area, box.bounds)
    )
    small_box, large_box = small.bounds, large.bounds
    overlap_width, _ = overlap(small, large)
    small_center = small_box[0] / 2 + small_box[2] / 2
    large_center = large_box[0] / 2 + large_box[2] / 2
    return {
        "top_delta_ratio": _finite_ratio(
            abs(large_box[1] - small_box[1]), small.height
        ),
        "horizontal_center_offset_ratio": _finite_ratio(
            abs(small_center - large_center), max(small.width, large.width)
        ),
        "smaller_box_width_coverage": overlap_width / small.width,
        "larger_box_width_ratio": _finite_ratio(large.width, small.width),
        "larger_box_height_ratio": _finite_ratio(large.height, small.height),
        "bottom_extension_ratio": _finite_ratio(
            large_box[3] - small_box[3], small.height
        ),
    }


def pair_metrics(first, second):
    """Measure overlap and relative position for rules and calibration."""
    a, b = first.bounds, second.bounds
    a_width, b_width = first.width, second.width
    a_height, b_height = first.height, second.height
    smaller_area, larger_area = sorted((first.area, second.area))
    overlap_width, overlap_height = overlap(first, second)
    intersection = overlap_width * overlap_height
    min_width, min_height = min(a_width, b_width), min(a_height, b_height)
    area_ratio = smaller_area / larger_area
    scaled_intersection = intersection / larger_area
    normalized_delta = edge_delta(first, second)
    # Average each pair of edges without adding two large magnitudes first.
    center_x = (a[0] / 2 + a[2] / 2) - (b[0] / 2 + b[2] / 2)
    center_y = (a[1] / 2 + a[3] / 2) - (b[1] / 2 + b[3] / 2)
    center_scale = max(1.0, math.hypot(min_width, min_height))
    a_log_aspect = math.log(a_width) - math.log(a_height)
    b_log_aspect = math.log(b_width) - math.log(b_height)
    taller, shorter = (
        (first, second) if a_height >= b_height else (second, first)
    )
    return {
        "iou": scaled_intersection / (1 + area_ratio - scaled_intersection),
        "smaller_coverage": intersection / smaller_area,
        "center_distance": math.hypot(
            center_x / center_scale, center_y / center_scale
        ),
        "area_ratio": area_ratio,
        "aspect_ratio": math.exp(-abs(a_log_aspect - b_log_aspect)),
        "edge_delta": normalized_delta
        / max(1.0, a_width, b_width, a_height, b_height),
        "edge_delta_px": normalized_delta,
        "top_delta_px": abs(a[1] - b[1]),
        "horizontal_coverage": overlap_width / min_width,
        "width_ratio": min_width / max(a_width, b_width),
        "downward_extension_ratio": max(
            0.0, taller.bounds[3] - shorter.bounds[3]
        )
        / max(1.0, shorter.height),
    }
