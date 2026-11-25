"""Inspector checks that relate shapes within a single annotation."""

from collections import defaultdict

from .rules import (
    CheckOutcome,
    Issue,
    ShapeReference,
    is_xy_pair,
    rectangle_bounds,
    shape_issue,
)


def is_valid_group_id(value, *, allow_zero=True):
    """Accept non-negative integers, with an optional restriction on zero."""
    return type(value) is int and value >= (0 if allow_zero else 1)


def group_id_valid(annotation, params):
    """Check the type and range of each assigned group ID."""
    allow_zero = params["allow_zero"]
    expected = "非负整数" if allow_zero else "正整数"
    issues = []
    for index, shape in annotation.objects():
        group_id = shape.get("group_id")
        if group_id is not None and not is_valid_group_id(
            group_id, allow_zero=allow_zero
        ):
            reason = f"分组号应为{expected}，实际为 {group_id!r}"
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(tuple(issues))


def group_id_required(annotation, params):
    """Require a valid group ID on shapes of the configured labels."""
    labels = params["labels"]
    issues = []
    checked = False
    for index, shape in annotation.objects():
        label = shape.get("label")
        if label not in labels:
            continue
        checked = True
        group_id = shape.get("group_id")
        if not is_valid_group_id(group_id):
            reason = (
                f"类别 {label} 未填写分组号"
                if group_id is None
                else f"类别 {label} 的分组号 {group_id!r} 不合法"
            )
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(
        tuple(issues), None if checked else "图中没有配置为必须分组的类别"
    )


def groups(annotation):
    """Collect shapes by valid integer group ID in this annotation."""
    groups = defaultdict(list)
    for index, shape in annotation.objects():
        group_id = shape.get("group_id")
        if is_valid_group_id(group_id):
            groups[group_id].append((index, shape))
    return groups


def members_by_label(members):
    """Index shape records by their exact annotation labels."""
    by_label = defaultdict(list)
    for index, shape in members:
        label = shape.get("label")
        if isinstance(label, str):
            by_label[label].append((index, shape))
    return by_label


def group_issue(reason, group_id, members, *, severity=None, branches=()):
    """Attach the related shapes and any configured evidence to an issue."""
    return Issue(
        reason,
        group_id=group_id,
        related_shapes=tuple(
            ShapeReference.from_shape(index, shape, group_id)
            for index, shape in members
        ),
        severity=severity,
        branches=branches,
    )


def group_member_unique(annotation, params):
    """Report configured labels repeated within any valid group."""
    labels = tuple(dict.fromkeys(params["unique_labels"]))
    checked = False
    issues = []
    for group_id, members in groups(annotation).items():
        by_label = members_by_label(members)
        for label in labels:
            matching = by_label.get(label, ())
            if matching:
                checked = True
            if len(matching) > 1:
                reason = f"分组 {group_id} 的 {label} 出现 {len(matching)} 次，应至多出现一次"
                issues.append(group_issue(reason, group_id, matching))
    return CheckOutcome(
        tuple(issues),
        None if checked else "合法分组中没有配置为组内唯一的类别",
    )


def group_completeness(annotation, params):
    """Find missing or duplicated required labels in each valid group."""
    labels = tuple(dict.fromkeys(params["required_members"]))
    issues = []
    for group_id, members in groups(annotation).items():
        by_label = members_by_label(members)
        for label in labels:
            matching = by_label.get(label, ())
            if not matching:
                reason = f"分组 {group_id} 缺少成员 {label}"
                issues.append(group_issue(reason, group_id, members))
            elif params["exactly_once"] and len(matching) > 1:
                reason = f"分组 {group_id} 的成员 {label} 出现 {len(matching)} 次，应恰好出现一次"
                issues.append(group_issue(reason, group_id, matching))
    return CheckOutcome(tuple(issues))


def _owner_rectangles(owners):
    for index, shape, group_id in owners:
        if shape.get("shape_type") != "rectangle":
            continue
        bounds = rectangle_bounds(shape)
        if bounds is None:
            continue
        left, top, right, bottom = bounds
        if left < right and top < bottom:
            yield ShapeReference.from_shape(index, shape, group_id), bounds


def _containing_owners(shape, rectangles):
    points = shape.get("points")
    if (
        not isinstance(points, list)
        or len(points) != 1
        or not is_xy_pair(points[0])
    ):
        return ()
    x, y = points[0]
    return tuple(
        owner
        for owner, (left, top, right, bottom) in rectangles
        if left <= x <= right and top <= y <= bottom
    )


def _owners(objects, labels):
    return [
        (index, shape, group_id)
        for index, shape in objects
        if shape.get("shape_type") != "point"
        and shape.get("label") in labels
        and is_valid_group_id(group_id := shape.get("group_id"))
    ]


def _is_keypoint(shape, labels):
    return shape.get("shape_type") == "point" and (
        not labels or shape.get("label") in labels
    )


def orphan_recheck_indices(before, after, changed, params):
    """Find keypoints affected by edited owners or edited points."""
    labels = params["keypoint_labels"]
    positions = {
        index
        for records in (before, after)
        for index in changed
        if _is_keypoint(records.get(index, {}), labels)
    }
    owners = [
        owner
        for records in (before, after)
        for owner in _owners(
            ((index, records[index]) for index in changed if index in records),
            params["owner_labels"],
        )
    ]
    if not owners:
        return positions
    groups = {group_id for _, _, group_id in owners}
    rectangles = (
        tuple(_owner_rectangles(owners)) if params["suggest_owner"] else ()
    )
    for index, point in after.items():
        if _is_keypoint(point, labels):
            group_id = point.get("group_id")
            if (
                is_valid_group_id(group_id) and group_id in groups
            ) or _containing_owners(point, rectangles):
                positions.add(index)
    return positions


def group_orphan(annotation, params, *, involving=None):
    """Find points without a local owner and suggest containing rectangles."""
    owners = _owners(annotation.objects(), params["owner_labels"])
    owner_groups = {group_id for _, _, group_id in owners}
    rectangles = (
        tuple(_owner_rectangles(owners)) if params["suggest_owner"] else ()
    )
    labels = params["keypoint_labels"]
    issues = []
    checked = False
    checked_points = (
        annotation if involving is None else annotation.with_objects(involving)
    )
    for index, shape in checked_points.objects():
        if not _is_keypoint(shape, labels):
            continue
        checked = True
        group_id = shape.get("group_id")
        if group_id is None:
            reason = "关键点未填写分组号"
        elif not is_valid_group_id(group_id):
            reason = f"关键点的分组号 {group_id!r} 不合法"
        elif group_id not in owner_groups:
            reason = f"分组 {group_id} 在当前图中没有匹配的宿主"
        else:
            continue
        suggestions = _containing_owners(shape, rectangles)
        if suggestions:
            candidates = "、".join(
                f"{owner.label}（组 {owner.group_id}，对象 {owner.shape_index + 1}）"
                for owner in suggestions
            )
            reason = f"{reason}。建议核对 {candidates}"
        issues.append(
            shape_issue(
                reason,
                index,
                shape,
                group_id=group_id if is_valid_group_id(group_id) else None,
                suggested_owners=suggestions,
            )
        )
    if checked:
        return CheckOutcome(tuple(issues))
    return CheckOutcome(
        inapplicable_reason=f"图中没有指定类别的关键点：{'、'.join(labels)}"
    )
