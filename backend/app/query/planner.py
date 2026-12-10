import re
from dataclasses import dataclass
from datetime import date

from .distributions import FINITE_DOUBLE, boxplot, histogram, histogram_input
from .expressions import Compiler, ExpressionError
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


def calculated_fields(calculations, columns, quote, row_id=None, dialect="impala"):
    available = dict(columns)
    reserved = {name.casefold() for name in (*columns, row_id or "")}
    compiler = Compiler(available, quote, dialect)
    for item in calculations:
        folded = item.name.casefold()
        if folded in reserved:
            raise ExpressionError("Calculated column name conflicts with a source field")
        output, _ = compiler.compile(item.formula)
        if item.kind is not None and item.kind != output.kind:
            raise ExpressionError("Calculated column type changed")
        reserved.add(folded)
        available[item.name] = output.kind
        yield item, output


class QuerySource:
    def __init__(self, query, grant, quote, enforce_required_filter=True):
        self.columns = {column.id: column.kind for column in grant.summary.columns}
        self.quote = quote
        self.table = ".".join(quote(part) for part in grant.table)
        self.predicates = []
        self.parameters = []
        self.source_parameters = []
        self.cte = ""
        if query.calculations:
            names = list(self.columns)
            if grant.row_id and grant.row_id not in self.columns:
                names.append(grant.row_id)
            previous = self.table
            stages = []
            try:
                calculated = list(calculated_fields(query.calculations, self.columns, quote, grant.row_id, grant.engine))
            except ExpressionError as error:
                raise InvalidQuery(str(error)) from None
            for index, (item, output) in enumerate(calculated):
                current = quote(f"__was_calculation_{index}")
                fields = [*(quote(name) for name in names), f"{output.sql} AS {quote(item.name)}"]
                stages.append(f"{current} AS (SELECT {', '.join(fields)} FROM {previous})")
                previous = current
                names.append(item.name)
                self.columns[item.name] = output.kind
                self.source_parameters.extend(output.parameters)
            self.cte = ", ".join(stages)
            self.table = previous
        if enforce_required_filter and grant.required_filter and not any(
            f.column == grant.required_filter and f.operator != "is_null" for f in query.filters
        ):
            raise InvalidQuery("A filter on the registered partition column is required")
        for spec in query.filters:
            self.filter(spec)
        if query.empty_scope:
            self.predicates.append("1 = 0")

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

    def with_clause(self):
        return f"WITH {self.cte}, " if self.cte else "WITH "

    def prefix(self):
        return f"WITH {self.cte} " if self.cte else ""

    def where(self):
        return " WHERE " + " AND ".join(self.predicates) if self.predicates else ""


def build_plan(query: QuerySpec, grant: DatasetGrant, *, quote=identifier,
               enforce_required_filter=True) -> QueryPlan:
    source = QuerySource(query, grant, quote, enforce_required_filter)
    column = source.column

    if query.pivot_totals and (not (query.group_by and query.split_by) or query.distribution or query.shape_by or
                               query.size_by or query.comparison_measure):
        raise InvalidQuery("Pivot totals require exactly two group columns")
    if query.distribution:
        if query.expression or query.comparison_measure or query.split_by or query.shape_by or query.size_by:
            raise InvalidQuery("Distribution charts require one source measure")
        if not query.measure or query.measure not in source.columns or source.columns[query.measure] not in {"integer", "number"}:
            raise InvalidQuery("Distribution charts require a numeric measure")
        body = histogram(source, query) if query.distribution == "histogram" else boxplot(source, query)
        return QueryPlan(body, tuple(source.source_parameters + source.parameters), query.limit)

    measure_parameters = ()
    window = None
    if query.expression:
        try:
            compiled, window = Compiler(source.columns, quote, grant.engine).compile(query.expression, grouped=True)
        except ExpressionError as error:
            raise InvalidQuery(str(error)) from None
        measure, measure_parameters = compiled.sql, compiled.parameters
        if window and (not query.group_by or query.split_by or query.shape_by or query.size_by or query.comparison_measure):
            raise InvalidQuery("Window functions require a single group axis")
    elif query.aggregation == "count_rows":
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
    if query.comparison_measure:
        field = column(query.comparison_measure)
        if source.columns[query.comparison_measure] not in {"integer", "number"}:
            raise InvalidQuery("Comparison requires a numeric measure")
        if query.split_by or query.shape_by:
            raise InvalidQuery("Comparison requires one group axis")
        fields.append(f"SUM({field}) AS comparison_value")
    sql = f"SELECT {', '.join(fields)} FROM {source.table}{source.where()}"
    if window:
        sql += f" GROUP BY {group}"
        name, periods = window
        ordering = "ORDER BY group_key NULLS LAST"
        if name == "lag":
            window_sql = f"LAG(measure_value, {periods}) OVER ({ordering})"
        else:
            operator = "AVG" if name == "moving_avg" else "SUM"
            start = "UNBOUNDED" if name == "running_sum" else str(periods - 1)
            window_sql = f"{operator}(measure_value) OVER ({ordering} ROWS BETWEEN {start} PRECEDING AND CURRENT ROW)"
        sql = (f"{source.with_clause()} grouped_values AS ({sql}) "
               f"SELECT group_key, {window_sql} AS measure_value, row_count "
               f"FROM grouped_values {ordering} LIMIT {query.limit + 1}")
        return QueryPlan(sql, (*source.source_parameters, *measure_parameters, *source.parameters), query.limit)
    if query.pivot_totals:
        split = dimensions[1]
        scope = f"GROUPING({group}) + 2 * GROUPING({split})"
        fields.append(f"{scope} AS total_scope")
        grouped = (f"SELECT {', '.join(fields)} FROM {source.table}{source.where()}"
                   f" GROUP BY GROUPING SETS (({group}, {split}), ({group}), ({split}), ())")
        sort = "measure_value" if query.sort.startswith("value_") else "group_key"
        direction = "DESC" if query.sort.endswith("_desc") else "ASC"
        sql = (f"{source.with_clause()} pivot_values AS ({grouped}), ranked_pivot AS ("
               f"SELECT *, ROW_NUMBER() OVER (PARTITION BY total_scope ORDER BY {sort} {direction} NULLS LAST, "
               "group_key NULLS LAST, split_key NULLS LAST) AS rank_in_scope FROM pivot_values) "
               "SELECT group_key, split_key, measure_value, row_count, total_scope FROM ranked_pivot "
               f"WHERE rank_in_scope <= {query.limit + 1} ORDER BY total_scope, rank_in_scope")
        return QueryPlan(sql, (*source.source_parameters, *measure_parameters, *source.parameters), 4 * (query.limit + 1))
    if query.group_by:
        sort_column = "measure_value" if query.sort.startswith("value_") else group
        direction = "DESC" if query.sort.endswith("_desc") else "ASC"
        order = [f"{sort_column} {direction} NULLS LAST"]
        order.extend(f"{dimension} NULLS LAST" for dimension in dimensions if dimension != sort_column)
        sql += f" GROUP BY {', '.join(dimensions)} ORDER BY {', '.join(order)}"
    sql += f" LIMIT {query.limit + 1}"
    return QueryPlan(source.prefix() + sql, (*source.source_parameters, *measure_parameters, *source.parameters), query.limit)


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
    selected = request.columns or list(source.columns)
    if len(set(selected)) != len(selected):
        raise InvalidQuery("Duplicate projected columns")
    fields = [quote(grant.row_id), *(source.column(name) for name in selected)]
    if request.histogram_bin is not None:
        if query.distribution != "histogram" or request.group_selected or request.histogram_bin >= query.bins:
            raise InvalidQuery("Choose an available histogram bin")
        if source.columns.get(query.measure) not in {"integer", "number"}:
            raise InvalidQuery("Distribution charts require a numeric measure")
        row_id = quote(grant.row_id)
        sql = (f"{histogram_input(source, query, row_key=row_id)} SELECT {', '.join(fields)} FROM {source.table} "
               f"WHERE {row_id} IN (SELECT source_id FROM assigned WHERE bin_index = ?) "
               f"ORDER BY {row_id} LIMIT {request.limit + 1} OFFSET {request.offset}")
        return QueryPlan(sql, (*source.source_parameters, *source.parameters, request.histogram_bin), request.limit)
    if request.group_selected:
        if query.distribution == "histogram":
            raise InvalidQuery("Choose a histogram bin")
        if query.distribution == "boxplot":
            if source.columns.get(query.measure) not in {"integer", "number"}:
                raise InvalidQuery("Distribution charts require a numeric measure")
            source.predicates.append(f"ABS(CAST({source.column(query.measure)} AS DOUBLE)) <= {FINITE_DOUBLE}")
        for name, value in ((query.group_by, request.group), (query.split_by, request.split),
                            (query.shape_by, request.shape)):
            if name:
                kind = source.columns.get(name)
                value = group_value(kind, value)
                source.filter(FilterSpec(column=name, operator="is_null" if value is None else "eq", value=value))
    row_id = quote(grant.row_id)
    sql = f"SELECT {', '.join(fields)} FROM {source.table}{source.where()} ORDER BY {row_id}"
    sql += f" LIMIT {request.limit + 1}"
    if request.offset:
        sql += f" OFFSET {request.offset}"
    return QueryPlan(source.prefix() + sql, tuple(source.source_parameters + source.parameters), request.limit)
