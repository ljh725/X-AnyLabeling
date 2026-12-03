"""Exercise image and selection summaries with Qt-free shape records."""

from types import SimpleNamespace

from anylabeling.views.labeling.image_shape_stats import (
    summarize_image_shapes,
    summarize_selected_shapes,
)


def shape(label, shape_type="rectangle", group_id=None):
    return SimpleNamespace(label=label, shape_type=shape_type, group_id=group_id)


def test_empty_image():
    stats = summarize_image_shapes([])

    assert stats.total_count == stats.visible_count == 0
    assert not stats.filter_active
    assert stats.category_rows == stats.shape_types == stats.shape_type_totals == ()
    assert stats.valid_group_count == stats.ungrouped_count == 0
    assert stats.group_rows == ()


def test_dynamic_matrix_and_sparse_groups():
    stats = summarize_image_shapes(
        [
            shape("car", group_id=500),
            shape("car", "ellipse", 1),
            shape("alpha", group_id="1"),
            shape("Alpha", "point", "z"),
            shape("Beta", "rectangle", "Ab"),
            shape(None, "point", "  "),
            shape("  ", "ellipse"),
            shape("(Unlabeled)", "point", ""),
        ],
        visible_count=3,
        filter_active=True,
    )

    assert (stats.total_count, stats.visible_count, stats.filter_active) == (8, 3, True)
    assert stats.shape_types == ("point", "rectangle", "ellipse")
    assert stats.shape_type_totals == (3, 3, 2)
    assert [
        (row.display_label, row.raw_label_key, row.total, row.per_shape_type_counts)
        for row in stats.category_rows
    ] == [
        ("(Unlabeled)", None, 2, (1, 0, 1)),
        ("car", "car", 2, (0, 1, 1)),
        ("(Unlabeled)", "(Unlabeled)", 1, (1, 0, 0)),
        ("Alpha", "Alpha", 1, (1, 0, 0)),
        ("alpha", "alpha", 1, (0, 1, 0)),
        ("Beta", "Beta", 1, (0, 1, 0)),
    ]
    assert stats.valid_group_count == 4
    assert stats.group_rows == (("1", 2), ("500", 1), ("Ab", 1), ("z", 1))
    assert stats.ungrouped_count == 3


def test_selected_counts_are_complete_and_sorted_by_quantity():
    shapes = [shape(f"Class {i}") for i in range(8)] + [shape("class 0")]
    shapes += [shape("Class 7")] * 3 + [shape("Class 6")] * 2
    shapes += [shape(""), shape(None), shape("(Unlabeled)")]

    assert summarize_selected_shapes([]) == ()
    assert summarize_selected_shapes(shapes) == (
        ("Class 7", 4), ("Class 6", 3), ("(Unlabeled)", 2),
        ("(Unlabeled)", 1), ("Class 0", 1), ("class 0", 1),
        *((f"Class {i}", 1) for i in range(1, 6)),
    )
