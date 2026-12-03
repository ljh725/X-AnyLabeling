"""Table data and in-memory filtering for the three overview tabs."""

from dataclasses import dataclass
from functools import lru_cache
from operator import attrgetter

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import Qt

NUMERIC_SORT_ROLE = Qt.ItemDataRole.UserRole + 1
IMAGE_COLUMNS = (
    "No.",
    "Filename",
    "Objects",
    "Categories",
    "Shape Types",
    "Groups",
    "Difficult",
)
OBJECT_COLUMNS = (
    "Filename",
    "Label",
    "Type",
    "Linking",
    "Group ID",
    "Difficult",
    "Description",
    "Flags",
    "Points",
)
_OBJECT_FIELDS = (
    "display_filename",
    "label",
    "shape_type",
    "kie_linking_str",
    "group_id",
    "difficult",
    "description",
    "flags_str",
    "points_str",
)
_DIFFICULT_BRUSH = QtGui.QBrush(QtGui.QColor(255, 153, 0, 128))


def _image_values(image):
    return (
        image.index_1based,
        image.display_filename,
        image.total_shapes,
        len(image.unique_labels),
        len(image.unique_shape_types),
        len(image.valid_group_ids),
        image.difficult_count,
    )


def image_csv_row(image, labels, shape_types):
    """Return one image row including counts for the requested dynamic columns."""
    return (
        *_image_values(image),
        *(image.label_counts.get(label, 0) for label in labels),
        *(image.shape_type_counts.get(kind, 0) for kind in shape_types),
    )


def object_csv_row(shape):
    """Return the existing object export columns in their original order."""
    row = tuple(getattr(shape, field) for field in _OBJECT_FIELDS)
    return (*row[:4], row[4] or "", *row[5:])


def _sort_value(value):
    return value.casefold() if isinstance(value, str) else value


class _RecordsTableModel(QtCore.QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = ()
        self.headers = ()

    def replace(self, rows, headers=None):
        """Publish an ordered tuple of rows and, optionally, its columns."""
        self.beginResetModel()
        self._rows = rows
        if headers is not None:
            self.headers = headers
        self.endResetModel()

    def rowCount(self, parent=QtCore.QModelIndex()):
        """Return the number of flat rows."""
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QtCore.QModelIndex()):
        """Return the number of available columns."""
        return 0 if parent.isValid() else len(self.headers)

    def headerData(
        self, section, orientation, role=Qt.ItemDataRole.DisplayRole
    ):
        """Return the translated column header."""
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
        ):
            return self.headers[section]
        return None

    def record_at(self, row):
        """Return the source record represented by a model row."""
        return self._rows[row]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        """Expose native numbers and case-folded strings for sorting."""
        if not index.isValid():
            return None
        row = self.record_at(index.row())
        if role in (Qt.ItemDataRole.DisplayRole, NUMERIC_SORT_ROLE):
            value = self.value(row, index.column())
            return _sort_value(value) if role == NUMERIC_SORT_ROLE else value
        return None


class ImageStatsTableModel(_RecordsTableModel):
    """One row per image with distinct dynamic category and shape columns."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.set_columns((), ())

    def set_columns(self, labels, kinds):
        """Describe the columns to publish with the next row projection."""
        self._fields = (
            *(("label_counts", label) for label in labels),
            *(("shape_type_counts", kind) for kind in kinds),
        )
        self._column_names = (
            self.tr("No."),
            self.tr("Filename"),
            self.tr("Objects"),
            self.tr("Categories"),
            self.tr("Shape Types"),
            self.tr("Groups"),
            self.tr("Difficult"),
            *(self.tr("Label: %s") % label for label in labels),
            *(self.tr("Type: %s") % kind for kind in kinds),
        )
        if not self.headers:
            self.headers = self._column_names

    def replace(self, rows, headers=None):
        """Publish the image projection with the configured dynamic columns."""
        super().replace(rows, self._column_names)

    def value(self, image, column):
        """Return an image field or a dynamic count."""
        if column < len(IMAGE_COLUMNS):
            return _image_values(image)[column]
        field, name = self._fields[column - len(IMAGE_COLUMNS)]
        return getattr(image, field).get(name, 0)


class LabelStatsTableModel(_RecordsTableModel):
    """Category-by-shape counts followed by a separate totals row."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.shape_types = ()
        self.headers = (self.tr("Label"), self.tr("Total"))

    def set_slice(self, data):
        """Build the category matrix for an image range."""
        self.shape_types = data.shape_types
        rows = (*data.label_rows, (None, data.shape_totals))
        self.replace(
            rows, (self.tr("Label"), *self.shape_types, self.tr("Total"))
        )

    def value(self, row, column):
        """Return the label, an intersection count, or the total count."""
        label, counts = row
        if column == 0:
            return self.tr("Total") if label is None else label
        if column == len(self.headers) - 1:
            return sum(counts)
        return counts[column - 1]


class ShapeDetailsTableModel(_RecordsTableModel):
    """Object-level annotations and difficult-object row highlighting."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.headers = (
            self.tr("Filename"),
            self.tr("Label"),
            self.tr("Type"),
            self.tr("Linking"),
            self.tr("Group ID"),
            self.tr("Difficult"),
            self.tr("Description"),
            self.tr("Flags"),
            self.tr("Points"),
        )

    def value(self, shape, column):
        """Return the requested object field."""
        value = getattr(shape, _OBJECT_FIELDS[column])
        return "" if value is None else value

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        """Display difficult flags and highlight the corresponding rows."""
        if not index.isValid():
            return None
        row = self.record_at(index.row())
        if role == Qt.ItemDataRole.BackgroundRole and row.difficult:
            return _DIFFICULT_BRUSH
        if role == Qt.ItemDataRole.DisplayRole and index.column() == 5:
            return str(row.difficult)
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(self.value(row, index.column()))
        return super().data(index, role)


@dataclass(frozen=True, slots=True)
class CollectionFilter:
    """Match selected values or find values outside an allowlist."""

    values: frozenset[str] = frozenset()
    outside: bool = False

    def matches_set(self, values):
        """Match a collection on an image."""
        if self.outside:
            return not values.issubset(self.values)
        return not self.values or not values.isdisjoint(self.values)

    def matches_value(self, value):
        """Match a scalar on an object."""
        if self.outside:
            return value not in self.values
        return not self.values or value in self.values


@dataclass(frozen=True, slots=True)
class ImageFilters:
    """Combined criteria for the images tab."""

    text: str = ""
    minimum: int = 0
    maximum: int | None = None
    empty_only: bool = False
    categories_over: int | None = None
    labels: CollectionFilter = CollectionFilter()
    kinds: CollectionFilter = CollectionFilter()


@dataclass(frozen=True, slots=True)
class ObjectFilters:
    """Combined criteria for the object details tab."""

    text: str = ""
    labels: CollectionFilter = CollectionFilter()
    kinds: CollectionFilter = CollectionFilter()
    group_id: str | None = None
    difficult: bool | None = None


class _ProjectionProxy(QtCore.QSortFilterProxyModel):
    """Apply filters and key-based sorting before exposing a Qt row mapping.

    Sorting with a Python key calls it once per row. Comparing model indexes
    in Qt would cross back into Python twice per comparison for large tables.
    """

    def __init__(self, model, parent):
        super().__init__(parent)
        self._records = ()
        self._column = -1
        self._descending = False
        self.setSortRole(NUMERIC_SORT_ROLE)
        self.setDynamicSortFilter(False)
        self.setSourceModel(model)

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        """Project records in the requested column order."""
        self._column = column
        self._descending = order == Qt.SortOrder.DescendingOrder
        self._project()

    def set_filters(self, criteria):
        """Recompute the projection when its criteria change."""
        if self._criteria != criteria:
            self._criteria = criteria
            self._project()

    def _project(self):
        source = self.sourceModel()
        rows = self._filtered_records()
        column = self._column
        if 0 <= column < self._column_count():
            rows = sorted(
                rows, key=self._sort_key(column), reverse=self._descending
            )
        source.replace(rows)

    def _column_count(self):
        return self.sourceModel().columnCount()

    def _sort_key(self, column):
        value = self.sourceModel().value
        return lambda row: _sort_value(value(row, column))

    def record_at(self, proxy_index):
        """Resolve the exact backing record of a proxy row."""
        return self.sourceModel().record_at(
            self.mapToSource(proxy_index).row()
        )


class ImageStatsProxyModel(_ProjectionProxy):
    """Sort and filter images by counts and category/shape sets."""

    def __init__(self, model, parent=None):
        self._criteria = ImageFilters()
        super().__init__(model, parent)

    def set_slice(self, data):
        """Replace the image range and its dynamic columns."""
        self._records = data.images
        self.sourceModel().set_columns(data.labels, data.observed_shape_types)
        self._project()

    def _column_count(self):
        return len(self.sourceModel()._column_names)

    def _filtered_records(self):
        rules = self._criteria
        if rules == ImageFilters():
            return self._records
        text = rules.text.casefold()
        return tuple(
            record
            for record in self._records
            if text in record.display_filename.casefold()
            and record.total_shapes >= rules.minimum
            and (rules.maximum is None or record.total_shapes <= rules.maximum)
            and (not rules.empty_only or record.total_shapes == 0)
            and (
                rules.categories_over is None
                or len(record.unique_labels) > rules.categories_over
            )
            and rules.labels.matches_set(record.unique_labels)
            and rules.kinds.matches_set(record.unique_shape_types)
        )


class LabelStatsProxyModel(QtCore.QSortFilterProxyModel):
    """Keep the totals row anchored below category rows in either order."""

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setSortRole(NUMERIC_SORT_ROLE)
        self.setSourceModel(model)

    def lessThan(self, left, right):
        """Compare category rows while pinning the totals row."""
        model = self.sourceModel()
        left_total = model.record_at(left.row())[0] is None
        right_total = model.record_at(right.row())[0] is None
        if left_total != right_total:
            return (
                right_total
                if self.sortOrder() == Qt.SortOrder.AscendingOrder
                else left_total
            )
        return super().lessThan(left, right)


@lru_cache(maxsize=4096)
def _group_order(group_id):
    if group_id is None:
        return (0, 0, "")
    try:
        return (1, int(group_id), group_id)
    except ValueError:
        return (2, 0, group_id.casefold())


class ShapeDetailsProxyModel(_ProjectionProxy):
    """Project objects using keyword, label, shape, group and difficulty."""

    def __init__(self, model, parent=None):
        self._criteria = ObjectFilters()
        super().__init__(model, parent)

    def set_slice(self, data):
        """Replace the source object range."""
        self._records = data.objects
        self._project()

    def _sort_key(self, column):
        if column == 4:
            return lambda shape: _group_order(shape.group_id)
        key = attrgetter(_OBJECT_FIELDS[column])
        if column == 5:
            return key
        return lambda shape: key(shape).casefold()

    def _filtered_records(self):
        rules = self._criteria
        if rules == ObjectFilters():
            return self._records
        text = rules.text.casefold()
        return tuple(
            shape
            for shape in self._records
            if rules.labels.matches_value(shape.label)
            and rules.kinds.matches_value(shape.shape_type)
            and (
                rules.group_id is None
                or rules.group_id == (shape.group_id or "")
            )
            and (rules.difficult is None or rules.difficult == shape.difficult)
            and (
                not text
                or text in shape.display_filename.casefold()
                or text in shape.description.casefold()
            )
        )
