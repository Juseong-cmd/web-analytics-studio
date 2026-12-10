"""Measure isolated DuckDB operations on deterministic synthetic data."""

import argparse
import concurrent.futures
import json
import math
import platform
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import duckdb

QUERIES = {
    "group": """
        SELECT region, source, SUM(amount), COUNT(*)
        FROM readings GROUP BY region, source ORDER BY ALL
    """,
    "filter": """
        SELECT region, SUM(amount), COUNT(*) FROM readings
        WHERE day BETWEEN 40 AND 60 GROUP BY region ORDER BY ALL
    """,
    "cross_filter": """
        SELECT region, COUNT(*), SUM(amount) FROM readings
        SEMI JOIN (SELECT row_id FROM readings WHERE source = 2 AND day < 31)
        USING (row_id) GROUP BY region ORDER BY ALL
    """,
    "pivot": """
        PIVOT readings ON source IN (0, 1, 2, 3, 4, 5)
        USING sum(amount) GROUP BY region ORDER BY region
    """,
}
CONFIG = {"threads": "2", "memory_limit": "1GiB",
          "autoinstall_known_extensions": "false", "autoload_known_extensions": "false"}


def measure(operation, repeats):
    values = []
    for _ in range(repeats):
        start = perf_counter()
        operation()
        values.append((perf_counter() - start) * 1000)
    rank = math.ceil(0.95 * len(values)) - 1
    return {"p50_ms": round(statistics.median(values), 3),
            "p95_ms": round(sorted(values)[rank], 3)}


def peak_rss_mib():
    if sys.platform == "win32":
        return None

    import resource
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(raw / (1024 ** 2 if sys.platform == "darwin" else 1024), 2)


def load_database(database, parquet):
    with duckdb.connect(str(database), config=CONFIG) as connection:
        connection.execute("CREATE TABLE readings AS SELECT * FROM read_parquet(?)", [str(parquet)])
        connection.execute("CHECKPOINT")


def generate_parquet(parquet, row_count):
    with duckdb.connect(config=CONFIG) as connection:
        relation = connection.sql("""
            SELECT i AS row_id, (i % 31)::INTEGER AS region,
                   ((i // 31) % 6)::INTEGER AS source, (i % 365)::INTEGER AS day,
                   CASE WHEN i % 97 != 0 THEN (i % 5000)::BIGINT END AS amount
            FROM range(?) t(i)
        """, params=[row_count])
        relation.to_parquet(str(parquet))


def benchmark(row_count, repeats):
    with tempfile.TemporaryDirectory(prefix="was-benchmark-") as directory:
        parquet = Path(directory) / "readings.parquet"
        database = Path(directory) / "readings.duckdb"
        generate_parquet(parquet, row_count)

        def load():
            database.unlink(missing_ok=True)
            load_database(database, parquet)

        ingestion = measure(load, repeats)

        def new_connection(statement):
            with duckdb.connect(str(database), read_only=True, config=CONFIG) as connection:
                return connection.execute(statement).fetchall()

        def concurrent_query(workers):
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(new_connection, [QUERIES["group"]] * workers))
            assert all(result == results[0] for result in results)

        with duckdb.connect(str(database), read_only=True, config=CONFIG) as connection:
            assert connection.execute("SELECT count(*) FROM readings").fetchone() == (row_count,)
            group = connection.execute(QUERIES["group"]).fetchall()
            assert sum(item[3] for item in group) == row_count
            payload_bytes = len(json.dumps(group, separators=(",", ":")).encode())
            warm = {}
            for key, query in QUERIES.items():
                connection.execute(query).fetchall()
                warm[key] = measure(lambda: connection.execute(query).fetchall(), repeats)

        cold = {key: measure(lambda: new_connection(query), repeats)
                for key, query in QUERIES.items()}
        concurrency = {str(workers): measure(lambda: concurrent_query(workers), repeats)
                       for workers in (1, 4)}
        return {"rows": row_count, "parquet_bytes": parquet.stat().st_size,
                "group_json_bytes": payload_bytes, "ingestion": ingestion,
                "same_connection": warm, "new_connection": cold,
                "concurrent_group_batch": concurrency, "process_peak_rss_mib": peak_rss_mib()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, nargs="+", default=[100_000, 1_000_000, 10_000_000])
    parser.add_argument("--repeats", type=int, default=7)
    arguments = parser.parse_args()
    if arguments.repeats < 1 or any(count < 1 for count in arguments.rows):
        parser.error("rows and repeats must be positive")
    print(json.dumps({"duckdb": duckdb.__version__, "python": platform.python_version(),
                      "platform": platform.platform(), "repeats": arguments.repeats,
                      "config": CONFIG}, ensure_ascii=False), flush=True)
    for row_count in arguments.rows:
        print(json.dumps(benchmark(row_count, arguments.repeats)), flush=True)


if __name__ == "__main__":
    main()
