"""Pure rules combining label, group and statistics filters with visibility.

Native 4.2.1 applies either the label filter or the group filter, whichever
wins in ``_refresh_shape_filters``. These helpers combine both criteria,
support inverting the combined result, and keep a shape the user hid by hand
hidden no matter what the filter says.
"""

from dataclasses import dataclass

from .image_shape_stats import group_key, label_key

NO_GROUP_FILTER = "-1"
FILTER_MODE_DIM = "dim"
FILTER_MODE_HIDE = "hide"
VISIBILITY_VISIBLE = "visible"
VISIBILITY_DIMMED = "dimmed"
VISIBILITY_HIDDEN = "hidden"


@dataclass(frozen=True)
class StatsFilterCriteria:
    """Criteria selected from a single-image statistics item."""

    label: str | None = None
    is_unlabeled: bool = False
    shape_type: str | None = None
    group_id: str | int | None = None
    ungrouped: bool = False


def has_active_stats_filter(criteria):
    """Return whether a statistics item supplies any filter condition."""
    return criteria is not None and criteria != StatsFilterCriteria()


def matches_stats_filter(shape, criteria):
    """Return whether the shape satisfies a statistics item's conditions."""
    if criteria is None:
        return True
    label = label_key(getattr(shape, "label", None))
    group_id = group_key(getattr(shape, "group_id", None))
    return (
        (criteria.label is None or label == criteria.label)
        and (not criteria.is_unlabeled or label is None)
        and (
            criteria.shape_type is None
            or getattr(shape, "shape_type", None) == criteria.shape_type
        )
        and (criteria.group_id is None or group_id == str(criteria.group_id))
        and (not criteria.ungrouped or group_id is None)
    )


def has_active_filter(label="", gid=NO_GROUP_FILTER):
    """Return whether a label or group filter is currently set."""
    return bool(label) or str(gid) not in ("", NO_GROUP_FILTER)


def matches_filter(shape, label="", gid=NO_GROUP_FILTER):
    """Return whether one shape satisfies every active filter criterion."""
    if label and getattr(shape, "label", "") != label:
        return False
    if str(gid) not in ("", NO_GROUP_FILTER):
        group_id = getattr(shape, "group_id", None)
        if group_id is None or str(group_id) != str(gid):
            return False
    return True


def desired_visibility(
    shape,
    label="",
    gid=NO_GROUP_FILTER,
    label_visible=True,
    invert=False,
    manually_hidden=False,
):
    """Resolve the visible state for one shape.

    Manual hides win over every filter; per-label visibility wins over the
    filter result; the invert flag only applies while a filter is active.
    """
    return (
        resolve_shape_display(
            shape,
            labels=(label,) if label else (),
            gid=gid,
            label_visible=label_visible,
            invert=invert,
            manually_hidden=manually_hidden,
            filter_mode=FILTER_MODE_HIDE,
        )
        == VISIBILITY_VISIBLE
    )


def resolve_shape_display(
    shape,
    labels=(),
    gid=NO_GROUP_FILTER,
    label_visible=True,
    invert=False,
    manually_hidden=False,
    filter_mode=FILTER_MODE_DIM,
    temp_exempt=False,
    stats_filter=None,
) -> str:
    """Resolve a shape's display state from visibility and filter settings."""
    if manually_hidden or not label_visible:
        return VISIBILITY_HIDDEN
    if temp_exempt:
        return VISIBILITY_VISIBLE
    bar_matches = True
    if has_active_filter(labels, gid):
        matched = (
            not labels or getattr(shape, "label", "") in labels
        ) and matches_filter(shape, gid=gid)
        bar_matches = matched != bool(invert)
    if bar_matches and matches_stats_filter(shape, stats_filter):
        return VISIBILITY_VISIBLE
    if filter_mode == FILTER_MODE_DIM:
        return VISIBILITY_DIMMED
    return VISIBILITY_HIDDEN
