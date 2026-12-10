from pathlib import Path

import duckdb

DATASET = Path(__file__).resolve().parents[1] / "examples/datasets/energy-golden.csv"


def test_golden_aggregations_and_selection():
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE readings AS SELECT * FROM read_csv_auto(?)", [str(DATASET)])

        aggregate = connection.execute("""
            SELECT sum(amount), avg(amount), count(*), count(amount),
                   min(amount), max(amount), count(DISTINCT amount)
            FROM readings
        """).fetchone()
        assert aggregate == (45, 9.0, 6, 5, 0, 20, 4)

        groups = connection.execute("""
            SELECT region, SUM(amount) FROM readings GROUP BY region ORDER BY region NULLS LAST
        """).fetchall()
        assert groups == [("North", 20), ("South", 25), (None, 0)]

        marked = connection.execute("""
            SELECT list(row_id ORDER BY row_id), sum(amount)
            FROM readings WHERE region = ? AND source = ?
        """, ["North", "Solar"]).fetchone()
        assert marked == ([1, 2], 20)

        pivot = connection.execute("""
            PIVOT readings ON source IN ('Solar', 'Wind')
            USING sum(amount) GROUP BY region ORDER BY region NULLS LAST
        """).fetchall()
        assert pivot == [("North", 20, None), ("South", 20, 5), (None, None, 0)]
