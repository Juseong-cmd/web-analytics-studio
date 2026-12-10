import logging
from contextlib import closing, suppress
from datetime import date
from decimal import Decimal
from time import perf_counter
from typing import Protocol

from .models import DatasetGrant, QueryResult, QuerySpec, ResultRow, RowResult, SourceRow
from .planner import InvalidQuery, build_plan, build_rows, duckdb_identifier


_LOGGER = logging.getLogger("uvicorn.error.analytics_query")
_JS_SAFE_INTEGER = 2**53 - 1


class QueryEngine(Protocol):
    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult: ...
    def rows(self, request, grant: DatasetGrant) -> RowResult: ...


def json_cell(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal) or (type(value) is int and abs(value) > _JS_SAFE_INTEGER):
        return str(value)
    return value


def format_rows(records, limit: int, query: QuerySpec | None = None) -> QueryResult:
    rows = []
    for record in records[:limit]:
        group, *values = record
        iterator = iter(values)
        extra = {}
        if query and query.split_by:
            extra["split"] = json_cell(next(iterator))
        if query and query.shape_by:
            extra["shape"] = json_cell(next(iterator))
        value, count = next(iterator), next(iterator)
        if query and query.size_by:
            extra["size"] = json_cell(next(iterator))
        rows.append(ResultRow(group=json_cell(group), value=json_cell(value), row_count=count, **extra))
    return QueryResult(rows=rows, truncated=len(records) > limit)


def format_source_rows(records, grant, limit):
    columns = [column.id for column in grant.summary.columns]
    rows = []
    for row_id, *values in records[:limit]:
        if type(row_id) is not int or not 1 <= row_id <= _JS_SAFE_INTEGER:
            raise InvalidQuery("Source row ID is outside the supported range")
        rows.append(SourceRow(id=row_id, values=dict(zip(columns, map(json_cell, values), strict=True))))
    return RowResult(revision=grant.data_revision, rows=rows, truncated=len(records) > limit)


class DuckDBEngine:
    def __init__(self, connect):
        self._connect = connect

    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult:
        plan = build_plan(query, grant, quote=duckdb_identifier)
        return format_rows(self._fetch(plan, grant), plan.limit, query)

    def rows(self, request, grant):
        plan = build_rows(request, grant, quote=duckdb_identifier)
        return format_source_rows(self._fetch(plan, grant), grant, plan.limit)

    def _fetch(self, plan, grant):
        with closing(self._connect()) as connection:
            self._prepare(connection, grant)
            return connection.execute(plan.sql, plan.parameters).fetchmany(plan.limit + 1)

    def _prepare(self, connection, grant):
        if grant.parquet_path:
            connection.from_parquet(grant.parquet_path).create_view(grant.table[0])


class ImpalaEngine:
    def __init__(self, connect, *, execution_seconds: int = 15):
        if execution_seconds < 1:
            raise ValueError("Execution time must be positive")
        self._connect = connect
        self._execution_seconds = execution_seconds

    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult:
        plan = build_plan(query, grant)
        return format_rows(self._fetch(plan), plan.limit, query)

    def rows(self, request, grant):
        plan = build_rows(request, grant)
        return format_source_rows(self._fetch(plan), grant, plan.limit)

    def _fetch(self, plan):
        started = perf_counter()
        with closing(self._connect()) as connection, closing(connection.cursor()) as cursor:
            ready = perf_counter()
            try:
                cursor.execute(plan.sql, plan.parameters, configuration={
                    "paramstyle": "qmark",
                    "EXEC_TIME_LIMIT_S": str(self._execution_seconds),
                    "FETCH_ROWS_TIMEOUT_MS": str(self._execution_seconds * 1000),
                })
                executed = perf_counter()
                # Drivers may return fewer rows than requested before reaching EOF.
                records = []
                while len(records) <= plan.limit:
                    batch = cursor.fetchmany(plan.limit + 1 - len(records))
                    if not batch:
                        break
                    records.extend(batch)
                fetched = perf_counter()
            except Exception:
                with suppress(Exception):
                    cursor.cancel_operation()
                raise
        _LOGGER.info(
            "impala_connect_ms=%.2f impala_execute_ms=%.2f impala_fetch_ms=%.2f rows=%d",
            (ready - started) * 1000, (executed - ready) * 1000,
            (fetched - executed) * 1000, len(records),
        )
        return records
