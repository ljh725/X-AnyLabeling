"""Inspector checks for labels, shape bindings and attributes."""

from .rules import CheckOutcome, is_empty_value, shape_issue


def label_allowlist(annotation, params):
    """Report labels absent from the configured allowlist."""
    allowed = set(params["allowlist"])
    issues = []
    for index, shape in annotation.objects():
        label = shape.get("label")
        if label is None or (isinstance(label, str) and not label.strip()):
            if not params["allow_empty_label"]:
                issues.append(shape_issue("类别为空", index, shape))
        elif not isinstance(label, str) or label not in allowed:
            issues.append(
                shape_issue(f"类别 {label!r} 不在允许名单中", index, shape)
            )
    return CheckOutcome(tuple(issues))


def shape_type_binding(annotation, params):
    """Compare the shape type of each configured label with its binding."""
    bindings = params["bindings"]
    issues = []
    checked = False
    for index, shape in annotation.objects():
        label = shape.get("label")
        if not isinstance(label, str) or label not in bindings:
            continue
        checked = True
        expected = bindings[label]
        kind = shape.get("shape_type")
        if kind != expected:
            reason = f"类别 {label} 应使用 {expected}，实际形状为 {kind or '未填写'}"
            issues.append(shape_issue(reason, index, shape))
    return CheckOutcome(
        tuple(issues),
        None if checked else "图中没有类别与形状绑定所覆盖的对象",
    )


def _shape_fields(shape, field):
    values = shape.get(field)
    return values if isinstance(values, dict) else {}


def _active_attribute(value):
    return value is not False and not is_empty_value(value)


def attribute_consistency(annotation, params):
    """Find disallowed point attributes and misplaced orphan-head flags."""
    issues = []
    orphan_flag = params["orphan_flag"]
    head_labels = params["head_labels"]
    for index, shape in annotation.objects():
        attributes = _shape_fields(shape, "attributes")
        flags = _shape_fields(shape, "flags")
        reasons = []
        if shape.get("shape_type") == "point":
            active = [
                name
                for name in params["keypoint_attributes"]
                if _active_attribute(shape.get(name))
                or _active_attribute(attributes.get(name))
                or flags.get(name) is True
            ]
            if active:
                reasons.append(f"关键点带有 {', '.join(active)} 属性")
        if shape.get("label") not in head_labels and (
            flags.get(orphan_flag) is True or shape.get(orphan_flag) is True
        ):
            reasons.append(f"{orphan_flag} 标志只允许用于配置的头框类别")
        if reasons:
            issues.append(shape_issue("，".join(reasons), index, shape))
    return CheckOutcome(tuple(issues))
