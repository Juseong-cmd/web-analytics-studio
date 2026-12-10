from dataclasses import replace
from decimal import Decimal

import pytest

from backend.app.demo import demo_grant
from backend.app.query.engines import ImpalaEngine, format_rows
from backend.app.query.models import FilterSpec, QuerySpec
from backend.app.query.planner import InvalidQuery


class Cursor:
    def __init__(self, *, fail=False):
        self.rows = iter([("North", 10, 1), ("South", 20, 2), ("West", 30, 1)])
        self.fail = fail
        self.closed = False
        self.cancelled = False

    def execute(self, sql, parameters, configuration):
        if self.fail:
            raise TimeoutError
        self.query = (sql, parameters, configuration)

    def fetchmany(self, size):
        assert size > 0
        row = next(self.rows, None)
        return [row] if row else []

    def cancel_operation(self):
        self.cancelled = True

    def close(self):
        self.closed = True


class Connection:
    def __init__(self, cursor):
        self.result_cursor = cursor
        self.closed = False

    def cursor(self):
        return self.result_cursor

    def close(self):
        self.closed = True


def run(engine, *, required_filter=None):
    query = QuerySpec(
        dataset_id="energy_readings", group_by="region", aggregation="sum", measure="amount", limit=2,
        filters=[FilterSpec(column="source", operator="eq", value="Wind")],
    )
    grant = replace(demo_grant(), table=("analytics", "readings_view"), engine="impala",
                    required_filter=required_filter)
    return engine.execute(query, grant)


def test_impala_select_uses_bounded_fetch_and_parameters():
    cursor = Cursor()
    connection = Connection(cursor)
    result = run(ImpalaEngine(lambda: connection, execution_seconds=4), required_filter="source")

    sql, parameters, options = cursor.query
    assert "`analytics`.`readings_view`" in sql
    assert "`source` = ?" in sql
    assert "Wind" not in sql
    assert parameters == ("Wind",)
    assert options == {"paramstyle": "qmark", "EXEC_TIME_LIMIT_S": "4", "FETCH_ROWS_TIMEOUT_MS": "4000"}
    assert sql.endswith("LIMIT 3")
    assert [row.value for row in result.rows] == [10, 20]
    assert result.truncated
    assert cursor.closed and connection.closed


def test_impala_fails_before_connecting_without_partition_filter():
    with pytest.raises(InvalidQuery, match="partition"):
        run(ImpalaEngine(lambda: pytest.fail("DB connection opened")), required_filter="region")


def test_impala_cleans_up_on_execution_failure():
    cursor = Cursor(fail=True)
    connection = Connection(cursor)
    with pytest.raises(TimeoutError):
        run(ImpalaEngine(lambda: connection))
    assert cursor.cancelled and cursor.closed and connection.closed


def test_precise_values_use_strings_when_required_by_browser_transport():
    result = format_rows([(2**53, Decimal("12345.123456789"), 1)], 1)
    assert result.rows[0].group == str(2**53)
    assert result.rows[0].value == "12345.123456789"
