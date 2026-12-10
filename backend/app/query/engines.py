import logging
from contextlib import closing, suppress
from datetime import date
from decimal import Decimal
from time import perf_counter
from typing import Protocol

from .models import DatasetGrant, QueryResult, QuerySpec, ResultRow
from .planner import build_plan, duckdb_identifier


_LOGGER = logging.getLogger("uvicorn.error.analytics_query")
_JS_SAFE_INTEGER = 2**53 - 1


class QueryEngine(Protocol):
    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult: ...


def json_cell(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal) or (type(value) is int and abs(value) > _JS_SAFE_INTEGER):
        return str(value)
    return value


def format_rows(records, limit: int) -> QueryResult:
    rows = [
        ResultRow(group=json_cell(group), value=json_cell(value), row_count=count)
        for group, value, count in records[:limit]
    ]
    return QueryResult(rows=rows, truncated=len(records) > limit)


class DuckDBEngine:
    def __init__(self, connect):
        self._connect = connect

    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult:
        plan = build_plan(query, grant, quote=duckdb_identifier)
        with closing(self._connect()) as connection:
            records = connection.execute(plan.sql, plan.parameters).fetchmany(plan.limit + 1)
        return format_rows(records, plan.limit)


class ImpalaEngine:
    def __init__(self, connect, *, execution_seconds: int = 15):
        if execution_seconds < 1:
            raise ValueError("Execution time must be positive")
        self._connect = connect
        self._execution_seconds = execution_seconds

    def execute(self, query: QuerySpec, grant: DatasetGrant) -> QueryResult:
        plan = build_plan(query, grant)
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
        return format_rows(records, plan.limit)
