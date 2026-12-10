import re
from dataclasses import dataclass
from datetime import date

from .models import DatasetGrant, FilterSpec, Kind, QuerySpec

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
    if spec.operator != "eq" and kind in {"text", "boolean"}:
        raise InvalidQuery("Range filters require a numeric or date column")
    return value


def build_plan(query: QuerySpec, grant: DatasetGrant, *, quote=identifier) -> QueryPlan:
    columns = {column.id: column.kind for column in grant.summary.columns}

    def column(name: str) -> str:
        if name not in columns:
            raise InvalidQuery("Unknown column")
        return quote(name)

    table = ".".join(quote(part) for part in grant.table)
    predicates = []
    parameters = []
    if grant.required_filter and not any(
        f.column == grant.required_filter and f.operator != "is_null" for f in query.filters
    ):
        raise InvalidQuery("A filter on the registered partition column is required")
    for spec in query.filters:
        field = column(spec.column)
        if spec.operator == "is_null":
            predicates.append(f"{field} IS NULL")
            continue
        kind = columns[spec.column]
        parameters.append(filter_value(kind, spec))
        placeholder = "CAST(? AS DATE)" if kind == "date" else "?"
        predicates.append(f"{field} {_OPERATOR[spec.operator]} {placeholder}")

    if query.aggregation == "count_rows":
        measure = "COUNT(*)"
    else:
        field = column(query.measure)
        if query.aggregation in {"sum", "avg"} and columns[query.measure] not in {"number", "integer"}:
            raise InvalidQuery("This aggregation requires a numeric measure")
        distinct = "DISTINCT " if query.aggregation == "distinct_count" else ""
        measure = f"{_AGGREGATE[query.aggregation]}({distinct}{field})"

    group = column(query.group_by) if query.group_by else "NULL"
    sql = f"SELECT {group} AS group_key, {measure} AS measure_value, COUNT(*) AS row_count FROM {table}"
    if predicates:
        sql += " WHERE " + " AND ".join(predicates)
    if query.group_by:
        sql += f" GROUP BY {group} ORDER BY {group} NULLS LAST"
    sql += f" LIMIT {query.limit + 1}"
    return QueryPlan(sql, tuple(parameters), query.limit)


def duckdb_identifier(name: str) -> str:
    return '"' + identifier(name)[1:-1] + '"'
