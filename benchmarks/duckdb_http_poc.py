"""Measure fixed DuckDB queries through a local FastAPI/HTTP boundary."""

import argparse
import concurrent.futures
import json
import socket
import tempfile
import threading
from pathlib import Path
from time import monotonic, sleep
from typing import Literal
from urllib.request import urlopen

import duckdb
import uvicorn
from fastapi import FastAPI

from duckdb_poc import CONFIG, QUERIES, generate_parquet, load_database, measure

QueryName = Literal["group", "filter", "cross_filter", "pivot"]


def benchmark(rows, repeats):
    with tempfile.TemporaryDirectory(prefix="was-http-poc-") as directory:
        parquet = Path(directory) / "readings.parquet"
        database = Path(directory) / "readings.duckdb"
        generate_parquet(parquet, rows)
        load_database(database, parquet)

        app = FastAPI()

        @app.get("/query/{name}")
        def query(name: QueryName):
            with duckdb.connect(str(database), read_only=True, config=CONFIG) as connection:
                return connection.execute(QUERIES[name]).fetchall()

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{listener.getsockname()[1]}"
            server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                deadline = monotonic() + 10
                while not server.started:
                    if not thread.is_alive() or monotonic() >= deadline:
                        raise RuntimeError("Local benchmark server failed to start")
                    sleep(0.01)

                def fetch(name):
                    with urlopen(f"{url}/query/{name}", timeout=10) as response:
                        body = response.read()
                        assert int(response.headers["Content-Length"]) == len(body)
                        return body

                samples = {name: fetch(name) for name in QUERIES}
                assert sum(row[3] for row in json.loads(samples["group"])) == rows
                serial = {name: measure(lambda: fetch(name), repeats) for name in QUERIES}

                def batch(workers):
                    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                        assert all(body == samples["group"] for body in pool.map(fetch, ["group"] * workers))

                parallel = {str(workers): measure(lambda: batch(workers), repeats) for workers in (1, 4)}
                return {"rows": rows, "payload_bytes": {k: len(v) for k, v in samples.items()},
                        "http": serial, "http_group_batch": parallel}
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                if thread.is_alive():
                    raise RuntimeError("Local benchmark server failed to stop")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, nargs="+", default=[100_000, 1_000_000, 10_000_000])
    parser.add_argument("--repeats", type=int, default=10)
    args = parser.parse_args()
    if args.repeats < 1 or any(rows < 1 for rows in args.rows):
        parser.error("rows and repeats must be positive")
    print(json.dumps({"repeats": args.repeats, "duckdb": duckdb.__version__,
                      "uvicorn": uvicorn.__version__}), flush=True)
    for rows in args.rows:
        print(json.dumps(benchmark(rows, args.repeats)), flush=True)


if __name__ == "__main__":
    main()
