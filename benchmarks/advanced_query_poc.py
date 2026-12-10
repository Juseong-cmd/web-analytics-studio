"""Measure the production DuckDB plans for advanced analytics on synthetic rows."""

import argparse
import json
import platform
import tempfile
from pathlib import Path

import duckdb

from backend.app.query.engines import DuckDBEngine
from backend.app.query.models import ColumnDefinition, DatasetGrant, DatasetSummary, QuerySpec
from benchmarks.duckdb_poc import CONFIG, generate_parquet, load_database, measure, peak_rss_mib


def run(row_count, repeats):
    with tempfile.TemporaryDirectory(prefix="was-advanced-") as directory:
        parquet, database = (Path(directory) / file for file in ("readings.parquet", "readings.duckdb"))
        generate_parquet(parquet, row_count)
        ingestion = measure(lambda: rebuild(database, parquet), repeats)
        grant = DatasetGrant(
            DatasetSummary(id="readings", title="Synthetic readings", columns=[
                ColumnDefinition(id=column, kind="integer") for column in ("region", "source", "day", "amount")
            ]),
            ("readings",), "duckdb", "synthetic-1", "synthetic-1", row_id="row_id",
        )

        def connect():
            return duckdb.connect(str(database), read_only=True, config=CONFIG)

        base = {"dataset_id": grant.summary.id, "aggregation": "sum", "measure": "amount", "limit": 200}
        variants = {
            "conditional_ratio": dict(group_by="region", calculations=[
                {"name": "adjusted", "formula": "coalesce(amount, 0) * 2"},
            ], expression="sum(adjusted) / count_rows()", filters=[{"column": "day", "operator": "gte", "value": 40}]),
            "histogram": dict(distribution="histogram", bins=20),
            "boxplot": dict(distribution="boxplot", group_by="region"),
            "pivot_totals": dict(group_by="region", split_by="source", pivot_totals=True),
        }
        engine = DuckDBEngine(connect)
        results = {}
        for name, options in variants.items():
            spec = QuerySpec.model_validate({**base, **options})
            initial = engine.execute(spec, grant)
            assert initial.rows and not initial.truncated
            if name == "pivot_totals":
                assert initial.totals.grand.row_count == row_count
            results[name] = {
                **measure(lambda: engine.execute(spec, grant), repeats),
                "engine_json_bytes": len(initial.model_dump_json(exclude_unset=True).encode("utf-8")),
            }
        return {"rows": row_count, "ingestion": ingestion, "queries": results, "process_peak_rss_mib": peak_rss_mib()}


def rebuild(database, parquet):
    database.unlink(missing_ok=True)
    load_database(database, parquet)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, nargs="+", default=[100_000, 1_000_000, 10_000_000])
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    if args.repeats < 1 or any(count < 1 for count in args.rows):
        parser.error("rows and repeats must be positive")
    print(json.dumps({"python": platform.python_version(), "duckdb": duckdb.__version__, "platform": platform.platform(),
                      "config": CONFIG, "repeats": args.repeats}), flush=True)
    for size in args.rows:
        print(json.dumps(run(size, args.repeats)), flush=True)
