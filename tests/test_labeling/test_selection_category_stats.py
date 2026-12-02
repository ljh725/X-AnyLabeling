"""Verify the selection summary and the full category breakdown."""

from types import SimpleNamespace

import pytest

from anylabeling.views.labeling.selection_category_stats import (
    format_selection_category_stats,
)


@pytest.mark.parametrize(
    ("labels", "summary", "tooltip"),
    [
        ([], "", ""),
        (["car"], "Selected 1: car: 1", "Selected 1 · Categories: 1\ncar: 1"),
        (
            ["car", "person", "Bike", "car", "person", "car"],
            "Selected 6: Bike: 1, car: 3, person: 2",
            "Selected 6 · Categories: 3\nBike: 1\ncar: 3\nperson: 2",
        ),
        (
            ["a", "B", "A", "A", "b"],
            "Selected 5: A: 2, a: 1, B: 1, b: 1",
            "Selected 5 · Categories: 4\nA: 2\na: 1\nB: 1\nb: 1",
        ),
        (
            [None, "", " \t", "car"],
            "Selected 4: (Unlabeled): 3, car: 1",
            "Selected 4 · Categories: 2\n(Unlabeled): 3\ncar: 1",
        ),
        (
            list("fedcba"),
            "Selected 6: a: 1, b: 1, c: 1, d: 1, e: 1, f: 1",
            "Selected 6 · Categories: 6\na: 1\nb: 1\nc: 1\nd: 1\ne: 1\nf: 1",
        ),
        (
            list("hgfedcba"),
            "Selected 8: a: 1, b: 1, c: 1, d: 1, e: 1, f: 1 … (8 classes total)",
            "Selected 8 · Categories: 8\na: 1\nb: 1\nc: 1\nd: 1\ne: 1\nf: 1\ng: 1\nh: 1",
        ),
    ],
)
def test_format_selection(labels, summary, tooltip):
    shapes = [SimpleNamespace(label=label) for label in labels]
    assert format_selection_category_stats(shapes) == (summary, tooltip)
