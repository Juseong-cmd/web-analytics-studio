import asyncio
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from backend.app.demo import create_demo
from backend.app.main import create_app
from backend.app.uploads import UploadStore
from backend.app.web import serve_workspace


OWNER = {"Authorization": "Bearer owner"}
VISITOR = {"Authorization": "Bearer visitor"}
SOURCE = {"dataset_id": "energy_readings", "aggregation": "count_rows"}
TARGET = {"dataset_id": "energy_workspace", "group_by": "region", "aggregation": "count_rows"}


def test_relationship_propagates_exact_rows_and_validates_both_datasets(tmp_path):
    async def run():
        app = create_demo("owner", visitor_token="visitor", uploads=UploadStore(tmp_path))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            scope = {"source_dataset": "energy_readings", "source_column": "region", "target_column": "region",
                     "filters": [{"column": "source", "operator": "eq", "value": "Solar"}]}
            response = await client.post("/api/v1/query", json={**TARGET, "related_scope": scope}, headers=OWNER)
            assert response.status_code == 200
            assert {(row["group"], row["value"]) for row in response.json()["rows"]} == {("North", 12), ("South", 12)}
            preview = await client.post("/api/v1/rows", json={"query": {**TARGET, "related_scope": scope}}, headers=OWNER)
            assert {row["values"]["region"] for row in preview.json()["rows"]} == {"North", "South"}

            source = await client.post("/api/v1/query", json=SOURCE, headers=OWNER)
            selection = {"revision": source.json()["source_revision"], "rows": [1]}
            marked = {**scope, "selection": selection}
            response = await client.post("/api/v1/query", json={**TARGET, "related_scope": marked}, headers=OWNER)
            assert [(row["group"], row["value"]) for row in response.json()["rows"]] == [("North", 12)]
            marked["selection"]["rows"] = []
            response = await client.post("/api/v1/query", json={**TARGET, "related_scope": marked}, headers=OWNER)
            assert response.json()["rows"] == []
            response = await client.post("/api/v1/query", json={
                **TARGET, "related_scope": {**scope, "source_column": "amount"},
            }, headers=OWNER)
            assert response.status_code == 422
            upload = await client.post("/api/v1/datasets/upload", headers={
                **OWNER, "X-Dataset-Name": "synthetic.csv", "X-Dataset-Format": "csv",
            }, content=b"region,amount\nNorth,2\n")
            hidden = {**scope, "source_dataset": upload.json()["id"]}
            response = await client.post("/api/v1/query", json={**TARGET, "related_scope": hidden}, headers=VISITOR)
            assert response.status_code == 404

            origin = str(uuid4())
            spec = {"title": "Synthetic report", "pages": [{
                "id": str(uuid4()), "title": "Overview", "text_widgets": [
                    {"id": str(uuid4()), "title": "Notes", "body": "**Synthetic** <b>text</b>"},
                ], "visualizations": [
                    {"id": origin, "title": "Input", "kind": "bar", "query": SOURCE},
                    {"id": str(uuid4()), "title": "Output", "kind": "bar", "query": TARGET,
                     "relationship": {"source_visualization": origin, "source_column": "region", "target_column": "region"}},
                ],
            }]}
            saved = await client.post("/api/v1/documents", json=spec, headers=OWNER)
            assert saved.status_code == 201, saved.text
            url = "/api/v1/documents/" + saved.json()["id"]
            opened = await client.get(url, headers=OWNER)
            assert opened.json()["analysis"]["pages"][0]["text_widgets"][0]["body"] == "**Synthetic** <b>text</b>"

    asyncio.run(run())


def test_snapshot_refresh_projection_and_filter_keep_versions_isolated(tmp_path):
    async def run():
        app = create_demo("owner", visitor_token="visitor", uploads=UploadStore(tmp_path))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            headers = {**OWNER, "X-Dataset-Name": "synthetic.csv", "X-Dataset-Format": "csv"}
            path = "/api/v1/datasets/upload"
            created = await client.post(path, headers=headers, content=b"region,amount\nA,3\nB,4\n")
            old = created.json()["id"]
            refreshed = await client.post(path, headers={**headers, "X-Refresh-Dataset": old},
                                          content=b"region,amount\nA,6\nB,8\n")
            assert refreshed.status_code == 201, refreshed.text
            new = refreshed.json()["id"]
            assert new != old and refreshed.json()["lineage"] == {"operation": "refresh", "inputs": [old]}
            malformed = await client.post(path, headers={**headers, "X-Refresh-Dataset": old}, content=b"typ,amount\nA,2\n")
            assert malformed.status_code == 422
            denied = await client.post(path, headers={**headers, **VISITOR, "X-Refresh-Dataset": old},
                                       content=b"region,amount\nA,6\n")
            assert denied.status_code == 404
            projects = f"/api/v1/datasets/{new}/snapshots"
            filtered = await client.post(projects, headers=OWNER, json={
                "filters": [{"column": "region", "operator": "eq", "value": "B"}],
            })
            identifier = filtered.json()["id"]
            projection = await client.post(f"/api/v1/datasets/{identifier}/snapshots", headers=OWNER, json={"columns": ["amount"]})
            assert projection.status_code == 201, projection.text
            for version, expected in [(old, 7), (new, 14), (projection.json()["id"], 8)]:
                query = await client.post("/api/v1/query", headers=OWNER, json={
                    "dataset_id": version, "aggregation": "sum", "measure": "amount",
                })
                assert query.json()["rows"][0]["value"] == expected
            raw = await client.post("/api/v1/rows", headers=OWNER, json={
                "query": {"dataset_id": projection.json()["id"], "aggregation": "count_rows"},
            })
            assert raw.json()["rows"] == [{"id": 2, "values": {"amount": 8}}]

    asyncio.run(run())


def test_same_origin_build_does_not_override_the_api(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/app.js").write_text("/* synthetic build */", encoding="utf-8")
    (tmp_path / "index.html").write_text("<title>Synthetic build</title>", encoding="utf-8")
    app = create_app()
    serve_workspace(app, tmp_path)
    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/analysis")).text == "<title>Synthetic build</title>"
            assert (await client.get("/assets/app.js")).status_code == 200
            assert (await client.get("/api/health")).json() == {"status": "ok"}
            assert (await client.get("/api/v1/datasets")).status_code == 401
            assert (await client.get("/api/unknown")).status_code == 404

    asyncio.run(run())


def test_dependent_calculations_windows_and_exact_distribution_selection():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("owner")), base_url="http://test") as client:
            formula = [
                {"name": "day_offset", "formula": 'days_between(date_value("2025-01-01"), month)'},
                {"name": "shifted", "formula": "day_offset + 1"},
            ]
            query = {**TARGET, "group_by": "month", "calculations": formula, "expression": "running_sum(max(shifted))"}
            response = await client.post("/api/v1/query", headers=OWNER, json=query)
            assert response.status_code == 200, response.text
            assert [item["value"] for item in response.json()["rows"]] == [1, 33, 93, 184, 305, 457]
            response = await client.post("/api/v1/query", headers=OWNER, json={**query, "expression": "lag(max(shifted), 1)"})
            assert [item["value"] for item in response.json()["rows"]] == [None, 1, 32, 60, 91, 121]
            response = await client.post("/api/v1/query", headers=OWNER, json={**query, "calculations": list(reversed(formula))})
            assert response.status_code == 422

            histogram = {**SOURCE, "aggregation": "sum", "measure": "amount", "distribution": "histogram", "bins": 4}
            response = await client.post("/api/v1/query", headers=OWNER, json=histogram)
            assert response.status_code == 200, response.text
            result = response.json()
            counts = [row["row_count"] for row in result["rows"]]
            assert counts == [1, 1, 2, 1]
            for index, ids in enumerate(([6], [5], [1, 2], [4])):
                raw = await client.post("/api/v1/rows", headers=OWNER, json={
                    "query": histogram, "histogram_bin": index, "expected_revision": result["source_revision"],
                })
                assert raw.status_code == 200, raw.text
                assert [row["id"] for row in raw.json()["rows"]] == ids
            box = await client.post("/api/v1/rows", headers=OWNER, json={
                "query": {**histogram, "distribution": "boxplot", "group_by": "region"},
                "group_selected": True, "group": "North",
            })
            assert [row["id"] for row in box.json()["rows"]] == [1, 2]

    asyncio.run(run())


def test_duckdb_timer_interrupts_a_query_and_closes_connection():
    from threading import Event

    import pytest

    from backend.app.query.engines import DuckDBEngine
    from backend.app.query.planner import QueryPlan

    called = Event()

    class PendingConnection:
        closed = False

        def execute(self, _sql, _params):
            assert called.wait(2)
            raise TimeoutError

        def interrupt(self):
            called.set()

        def close(self):
            self.closed = True

    connection = PendingConnection()
    engine = DuckDBEngine(lambda: connection, execution_seconds=0.01)
    with pytest.raises(TimeoutError):
        engine._fetch(QueryPlan("SELECT 1", (), 1), type("Grant", (), {"parquet_path": None})())
    assert connection.closed
