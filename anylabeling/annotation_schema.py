"""Shared fields in the serialized annotation format."""

SHAPE_ID_FIELD = "xanylabeling_shape_id"
SHAPE_FIELDS = (
    SHAPE_ID_FIELD,
    "label",
    "score",
    "points",
    "group_id",
    "difficult",
    "shape_type",
    "flags",
    "description",
    "attributes",
    "kie_linking",
    "locked",
)
