"""Format the category counts of the current shape selection."""

from collections import Counter

MAX_SUMMARY_CATEGORIES = 6


def format_selection_category_stats(
    shapes,
    *,
    unlabeled="(Unlabeled)",
    summary_template="Selected {total}: {details}",
    tooltip_header_template="Selected {total} · Categories: {categories}",
    overflow_template="… ({categories} classes total)",
) -> tuple[str, str]:
    """Return a short status summary and a complete multiline tooltip."""
    counts = Counter(
        shape.label if shape.label and shape.label.strip() else unlabeled
        for shape in shapes
    )
    if not counts:
        return "", ""

    ordered_counts = sorted(
        counts.items(), key=lambda item: (item[0].casefold(), item[0])
    )
    rows = [f"{label}: {count}" for label, count in ordered_counts]
    total = sum(counts.values())
    categories = len(rows)
    details = ", ".join(rows[:MAX_SUMMARY_CATEGORIES])
    if categories > MAX_SUMMARY_CATEGORIES:
        details += " " + overflow_template.format(categories=categories)

    summary = summary_template.format(total=total, details=details)
    header = tooltip_header_template.format(total=total, categories=categories)
    return summary, "\n".join([header, *rows])
