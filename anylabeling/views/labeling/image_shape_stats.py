"""Summarize current-image and selected shapes without Qt dependencies."""

from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class CategoryRow:
    """Counts for one category, with None reserved for missing labels."""

    display_label: str
    raw_label_key: str | None
    total: int
    per_shape_type_counts: tuple[int, ...]


@dataclass(frozen=True)
class ImageShapeStats:
    """Snapshot of image counts with rows aligned to the shape type columns."""

    total_count: int
    visible_count: int
    filter_active: bool
    shape_types: tuple[str, ...]
    category_rows: tuple[CategoryRow, ...]
    shape_type_totals: tuple[int, ...]
    valid_group_count: int
    group_rows: tuple[tuple[str, int], ...]
    ungrouped_count: int


def label_key(label):
    """Keep literal labels distinct from missing or whitespace-only labels."""
    return label if label and label.strip() else None


def group_key(group_id):
    """Use the filter's string representation for nonempty group IDs."""
    if group_id is None:
        return None
    value = str(group_id)
    return value if value.strip() else None


def _group_order(group_id):
    try:
        return (0, int(group_id), group_id)
    except ValueError:
        return (1, group_id.casefold(), group_id)


def _label_order(label, unlabeled):
    display = unlabeled if label is None else label
    return (display.casefold(), display, label is not None)


def summarize_image_shapes(
    shapes, *, visible_count=None, filter_active=False, unlabeled="(Unlabeled)"
) -> ImageShapeStats:
    """Count current-image shapes, categories, and groups in display order."""
    by_category = defaultdict(Counter)
    by_type = Counter()
    by_group = Counter()
    for shape in shapes:
        by_category[label_key(shape.label)][shape.shape_type] += 1
        by_type[shape.shape_type] += 1
        by_group[group_key(shape.group_id)] += 1

    shape_types = tuple(
        sorted(
            by_type, key=lambda kind: (-by_type[kind], kind.casefold(), kind)
        )
    )
    categories = []
    for label, counts in by_category.items():
        categories.append(
            CategoryRow(
                unlabeled if label is None else label,
                label,
                sum(counts.values()),
                tuple(counts[kind] for kind in shape_types),
            )
        )
    categories.sort(
        key=lambda row: (
            -row.total,
            *_label_order(row.raw_label_key, unlabeled),
        )
    )
    ungrouped_count = by_group.pop(None, 0)
    total = sum(by_type.values())
    return ImageShapeStats(
        total_count=total,
        visible_count=total if visible_count is None else visible_count,
        filter_active=filter_active,
        shape_types=shape_types,
        category_rows=tuple(categories),
        shape_type_totals=tuple(by_type[kind] for kind in shape_types),
        valid_group_count=len(by_group),
        group_rows=tuple(
            (group_id, by_group[group_id])
            for group_id in sorted(by_group, key=_group_order)
        ),
        ungrouped_count=ungrouped_count,
    )


def summarize_selected_shapes(shapes, *, unlabeled="(Unlabeled)"):
    """Return all selected category counts in descending count order."""
    counts = Counter(label_key(shape.label) for shape in shapes)
    ordered_labels = sorted(
        counts,
        key=lambda label: (-counts[label], *_label_order(label, unlabeled)),
    )
    return tuple(
        (unlabeled if label is None else label, counts[label])
        for label in ordered_labels
    )
