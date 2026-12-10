import re
from dataclasses import dataclass
from datetime import date

from .models import DatasetGrant, FilterSpec, Kind, QuerySpec, RowQuery

_IDENTIFIER = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{0,63}")
_OPERATOR = {"eq": "=", "gte": ">=", "lte": "<="}
_AGGREGATE = {"sum": "SUM", "avg": "AVG", "min": "MIN", "max": "MAX", "count": "COUNT",
              "distinct_count": "COUNT"}


class InvalidQuery(ValueError):
    pass


@dataclass(frozen=True)
class QueryPlan:
    sql: str
    parameters: tuple[str | int | float | bool, ...]
    limit: int


def identifier(name: str) -> str:
    if not _IDENTIFIER.fullmatch(name):
        raise InvalidQuery("Invalid registered identifier")
    return f"`{name}`"


def filter_value(kind: Kind, spec: FilterSpec):
    value = spec.value
    expected = {
        "text": (str,), "integer": (int,), "number": (int, float),
        "date": (str,), "boolean": (bool,),
    }[kind]
    if type(value) not in expected:
        raise InvalidQuery("Filter value does not match the column type")
    if kind == "date":
        try:
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError
        except ValueError:
            raise InvalidQuery("Date must be YYYY-MM-DD") from None
    if spec.operator in {"gte", "lte"} and kind in {"text", "boolean"}:
        raise InvalidQuery("Range filters require a numeric or date column")
    return value


class QuerySource:
    def __init__(self, query, grant, quote, enforce_required_filter=True):
        self.columns = {column.id: column.kind for column in grant.summary.columns}
        self.quote = quote
        self.table = ".".join(quote(part) for part in grant.table)
        self.predicates = []
        self.parameters = []
        if enforce_required_filter and grant.required_filter and not any(
            f.column == grant.required_filter and f.operator != "is_null" for f in query.filters
        ):
            raise InvalidQuery("A filter on the registered partition column is required")
        for spec in query.filters:
            self.filter(spec)

        if query.selection is not None:
            if not grant.row_id or query.selection.revision != grant.data_revision:
                raise InvalidQuery("Selection belongs to a different data revision")
            ids = sorted(set(query.selection.rows))
            if ids:
                self.predicates.append(f"{quote(grant.row_id)} IN ({', '.join('?' for _ in ids)})")
                self.parameters.extend(ids)
            else:
                self.predicates.append("1 = 0")

    def column(self, name):
        if name not in self.columns:
            raise InvalidQuery("Unknown column")
        return self.quote(name)

    def filter(self, spec):
        field = self.column(spec.column)
        if spec.operator == "is_null":
            self.predicates.append(f"{field} IS NULL")
            return
        kind = self.columns[spec.column]
        placeholder = "CAST(? AS DATE)" if kind == "date" else "?"
        if spec.operator == "in":
            values = [filter_value(kind, spec.model_copy(update={"value": value})) for value in spec.values]
            self.parameters.extend(values)
            self.predicates.append(f"{field} IN ({', '.join(placeholder for _ in values)})")
            return
        if spec.operator == "contains":
            if kind != "text":
                raise InvalidQuery("Search requires a text column")
            self.parameters.append(filter_value(kind, spec))
            self.predicates.append(f"INSTR(LOWER({field}), LOWER(?)) > 0")
            return
        self.parameters.append(filter_value(kind, spec))
        self.predicates.append(f"{field} {_OPERATOR[spec.operator]} {placeholder}")

    def where(self):
        return " WHERE " + " AND ".join(self.predicates) if self.predicates else ""


def build_plan(query: QuerySpec, grant: DatasetGrant, *, quote=identifier,
               enforce_required_filter=True) -> QueryPlan:
    source = QuerySource(query, grant, quote, enforce_required_filter)
    column = source.column

    if query.aggregation == "count_rows":
        measure = "COUNT(*)"
    else:
        field = column(query.measure)
        if query.aggregation in {"sum", "avg"} and source.columns[query.measure] not in {"number", "integer"}:
            raise InvalidQuery("This aggregation requires a numeric measure")
        distinct = "DISTINCT " if query.aggregation == "distinct_count" else ""
        measure = f"{_AGGREGATE[query.aggregation]}({distinct}{field})"

    group = column(query.group_by) if query.group_by else "NULL"
    fields = [f"{group} AS group_key"]
    dimensions = [group]
    for name, alias in ((query.split_by, "split_key"), (query.shape_by, "shape_key")):
        if name:
            dimension = column(name)
            dimensions.append(dimension)
            fields.append(f"{dimension} AS {alias}")
    fields += [f"{measure} AS measure_value", "COUNT(*) AS row_count"]
    if query.size_by:
        size = column(query.size_by)
        if source.columns[query.size_by] not in {"integer", "number"}:
            raise InvalidQuery("Size requires a numeric column")
        fields.append(f"SUM({size}) AS size_value")
    sql = f"SELECT {', '.join(fields)} FROM {source.table}{source.where()}"
    if query.group_by:
        sort_column = "measure_value" if query.sort.startswith("value_") else group
        direction = "DESC" if query.sort.endswith("_desc") else "ASC"
        order = [f"{sort_column} {direction} NULLS LAST"]
        order.extend(f"{dimension} NULLS LAST" for dimension in dimensions if dimension != sort_column)
        sql += f" GROUP BY {', '.join(dimensions)} ORDER BY {', '.join(order)}"
    sql += f" LIMIT {query.limit + 1}"
    return QueryPlan(sql, tuple(source.parameters), query.limit)


def duckdb_identifier(name: str) -> str:
    return '"' + identifier(name)[1:-1] + '"'


def group_value(kind, value):
    if isinstance(value, str) and kind in {"integer", "number"}:
        try:
            return int(value) if kind == "integer" else float(value)
        except ValueError:
            raise InvalidQuery("Invalid group value") from None
    return value


def build_rows(request: RowQuery, grant: DatasetGrant, *, quote=identifier) -> QueryPlan:
    if not grant.row_id or not grant.data_revision:
        raise InvalidQuery("Source rows require a versioned row key")
    if request.expected_revision is not None and request.expected_revision != grant.data_revision:
        raise InvalidQuery("The dataset changed. Refresh before marking.")
    query = request.query
    source = QuerySource(query, grant, quote)
    if request.group_selected:
        for name, value in ((query.group_by, request.group), (query.split_by, request.split),
                            (query.shape_by, request.shape)):
            if name:
                kind = source.columns.get(name)
                value = group_value(kind, value)
                source.filter(FilterSpec(column=name, operator="is_null" if value is None else "eq", value=value))
    fields = [quote(grant.row_id), *(source.column(c.id) for c in grant.summary.columns)]
    row_id = quote(grant.row_id)
    sql = f"SELECT {', '.join(fields)} FROM {source.table}{source.where()} ORDER BY {row_id}"
    sql += f" LIMIT {request.limit + 1}"
    if request.offset:
        sql += f" OFFSET {request.offset}"
    return QueryPlan(sql, tuple(source.parameters), request.limit)
