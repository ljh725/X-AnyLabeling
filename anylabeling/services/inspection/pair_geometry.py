"""Normalized rectangle pairs and beta.4-compatible overlap metrics."""

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass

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
