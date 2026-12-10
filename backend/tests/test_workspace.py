import asyncio
from uuid import uuid4

import duckdb
import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.demo import DEMO_PRINCIPAL, demo_grant, readings_connection, create_demo
from backend.app.documents import MemoryDocuments, PostgresDocuments
from backend.app.identity import IdentityError
from backend.app.main import create_app
from backend.app.query.engines import DuckDBEngine
from backend.app.query.models import Principal
from backend.app.uploads import UploadStore

OWNER = {"Authorization": "Bearer owner"}
VISITOR = {"Authorization": "Bearer visitor"}
OTHER = Principal("local-synthetic", "visitor")
QUERY = {"dataset_id": "energy_readings", "group_by": "region", "measure": "amount", "aggregation": "sum"}


class Identity:
    def verify(self, token):
        if token == "owner":
            return DEMO_PRINCIPAL
        if token == "visitor":
            return OTHER
        raise IdentityError


def an_analysis():
    return {"schema_version": 1, "title": "Regional summary", "pages": [{
        "id": str(uuid4()), "title": "Overview", "visualizations": [{"id": str(uuid4()), "kind": "bar",
            "title": "Use by region", "query": QUERY}],
    }]}


def exercise_docs(repo):
    async def run():
        grant = demo_grant()
        app = create_app(verifier=Identity(), grants={DEMO_PRINCIPAL: {grant.summary.id: grant}},
                         documents=repo)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            spec = an_analysis()
            created = await client.post("/api/v1/documents", json=spec, headers=OWNER)
            assert created.status_code == 201, created.text
            assert created.headers["etag"] == '"1"'
            url = f"/api/v1/documents/{created.json()['id']}"
            assert (await client.get(url, headers=VISITOR)).status_code == 404
            assert (await client.get("/api/v1/documents", headers=VISITOR)).json() == []
            assert (await client.put(url, json=spec, headers=OWNER)).status_code == 428
            awaiteds = await asyncio.gather(*(
                client.put(url, json={**spec, "title": title}, headers={**OWNER, "If-Match": '"1"'})
                for title in ("First update", "Second update")
            ))
            assert sorted(response.status_code for response in awaiteds) == [200, 412]
            restored = (await client.get(url, headers=OWNER)).json()
            assert restored["revision"] == 2
            assert restored["analysis"]["title"] in ("First update", "Second update")
            assert restored["analysis"]["pages"][0]["visualizations"][0]["query"]["group_by"] == "region"
            assert (await client.get(url + "/revisions", headers=OWNER)).json() == [2, 1]
            first = await client.get(url + "/revisions/1", headers=OWNER)
            assert first.json()["analysis"]["title"] == "Regional summary"
            assert (await client.get(url + "/revisions/1", headers=VISITOR)).status_code == 404
            applied = await client.put(url, headers={**OWNER, "If-Match": '"2"'}, json=first.json()["analysis"])
            assert applied.json()["revision"] == 3
            assert (await client.put(url, json={**spec, "pages": []},
                                     headers={**OWNER, "If-Match": '"2"'})).status_code == 422

    asyncio.run(run())


def test_owner_scoped_document_and_concurrent_revision():
    exercise_docs(MemoryDocuments())


def test_postgres_document_contract_and_concurrent_revision():
    import os
    dsn = os.environ.get("WAS_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set WAS_TEST_POSTGRES_DSN to run PostgreSQL integration")
    repo = PostgresDocuments(dsn)
    repo.initialize()
    exercise_docs(repo)


def test_pivot_and_selection_apply_exact_source_rows():
    async def run():
        app = create_demo("owner")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            pivot_query = {**QUERY, "split_by": "source"}
            result = (await client.post("/api/v1/query", json=pivot_query, headers=OWNER)).json()
            assert {(row["group"], row["split"]): row["value"] for row in result["rows"]} == {
                ("North", "Solar"): 20, ("North", "Wind"): None,
                ("South", "Solar"): 20, ("South", "Wind"): 5, (None, "Wind"): 0,
            }
            rows = (await client.post("/api/v1/rows", json={
                "query": pivot_query, "group_selected": True, "group": "North", "split": "Solar",
            }, headers=OWNER)).json()
            assert [row["id"] for row in rows["rows"]] == [1, 2]
            limited = (await client.post("/api/v1/query", json={
                **QUERY, "selection": {"revision": rows["revision"], "rows": [2, 2, 5]},
            }, headers=OWNER)).json()["rows"]
            assert [(row["group"], row["value"], row["row_count"]) for row in limited] == [
                ("North", 10, 1), ("South", 5, 1),
            ]
            empty = (await client.post("/api/v1/query", json={
                **QUERY, "selection": {"revision": rows["revision"], "rows": []},
            }, headers=OWNER)).json()
            assert empty["rows"] == []
            stale = await client.post("/api/v1/query", json={
                **QUERY, "selection": {"revision": "unrelated", "rows": [1]},
            }, headers=OWNER)
            assert stale.status_code == 422

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["csv", "tsv", "parquet"])
def test_upload_is_immutable_and_isolated(tmp_path, kind):
    if kind == "parquet":
        path = tmp_path / "input.parquet"
        with duckdb.connect() as connection:
            connection.sql("SELECT * FROM (VALUES ('North', 10), ('North', 10)) t(region, amount)").write_parquet(str(path))
        content = path.read_bytes()
    else:
        separator = "," if kind == "csv" else "\t"
        content = f"region{separator}amount\nNorth{separator}10\nNorth{separator}10\n".encode()

    async def run():
        store = UploadStore(tmp_path / "store")
        app = create_app(verifier=Identity(), uploads=store,
                         engines={"duckdb": DuckDBEngine(readings_connection)})
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/v1/datasets/upload", content=content, headers={
                **OWNER, "X-Dataset-Name": "Example", "X-Dataset-Format": kind,
            })
            assert response.status_code == 201, response.text
            summary = response.json()
            assert [column["id"] for column in summary["columns"]] == ["region", "amount"]
            assert (await client.get("/api/v1/datasets", headers=VISITOR)).json() == []
            query = {**QUERY, "dataset_id": summary["id"]}
            assert (await client.post("/api/v1/query", json=query, headers=VISITOR)).status_code == 404
            result = (await client.post("/api/v1/query", json=query, headers=OWNER)).json()
            assert result["rows"][0]["value"] == 20
            rows = (await client.post("/api/v1/rows", json={"query": query}, headers=OWNER)).json()
            assert [row["id"] for row in rows["rows"]] == [1, 2]
            invalid = await client.post("/api/v1/datasets/upload", content=b"not parquet", headers={
                **OWNER, "X-Dataset-Name": "Invalid input", "X-Dataset-Format": "parquet",
            })
            assert invalid.status_code == 422
            assert len((await client.get("/api/v1/datasets", headers=OWNER)).json()) == 1
            route = f"/api/v1/datasets/{summary['id']}/type"
            assert (await client.post(route, json={"column": "amount", "kind": "text"},
                                      headers=VISITOR)).status_code == 404
            converted = await client.post(route, json={"column": "amount", "kind": "text"}, headers=OWNER)
            assert converted.status_code == 201, converted.text
            assert converted.json()["id"] != summary["id"]
            assert converted.json()["columns"][1]["kind"] == "text"
            assert (await client.post("/api/v1/query", json=query, headers=OWNER)).json()["rows"][0]["value"] == 20

    asyncio.run(run())


def test_transformations_preserve_duplicates_and_validate_ownership(tmp_path):
    async def run():
        store = UploadStore(tmp_path / "datasets")
        app = create_app(verifier=Identity(), uploads=store, engines={"duckdb": DuckDBEngine(readings_connection)})
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            async def upload(data):
                response = await client.post("/api/v1/datasets/upload", content=data, headers={
                    **OWNER, "X-Dataset-Name": "Example", "X-Dataset-Format": "csv",
                })
                assert response.status_code == 201, response.text
                return response.json()["id"]

            left = await upload(b"region,amount\nNorth,10\nNorth,10\nSouth,6\n")
            right = await upload(b"region,amount\nNorth,2\nWest,3\n")
            union = {"operation": "union_all", "left": left, "right": right}
            assert (await client.post("/api/v1/datasets/transform", json=union, headers=VISITOR)).status_code == 404
            combined = await client.post("/api/v1/datasets/transform", json=union, headers=OWNER)
            assert combined.status_code == 201, combined.text
            assert combined.json()["lineage"]["inputs"] == [left, right]
            summary = await client.post("/api/v1/query", json={**QUERY, "dataset_id": combined.json()["id"]}, headers=OWNER)
            assert {row["group"]: row["value"] for row in summary.json()["rows"]} == {"North": 22, "South": 6, "West": 3}

            join = await client.post("/api/v1/datasets/transform", headers=OWNER,
                                     json={**union, "operation": "left", "left_key": "region", "right_key": "region"})
            assert join.status_code == 201, join.text
            result = await client.post("/api/v1/rows", json={"query": {
                **QUERY, "dataset_id": join.json()["id"],
            }}, headers=OWNER)
            assert [row["values"]["right_amount"] for row in result.json()["rows"]] == [2, 2, None]

    asyncio.run(run())


def test_rejects_chunked_json_over_limit_before_parsing():
    async def run():
        async def oversized():
            for _ in range(3):
                yield b"x" * (1024 * 1024)

        async with AsyncClient(transport=ASGITransport(app=create_demo("owner")), base_url="http://test") as client:
            response = await client.post("/api/v1/documents", content=oversized(), headers={
                **OWNER, "Content-Type": "application/json",
            })
            assert response.status_code == 413
            assert (await client.get("/api/v1/documents", headers=OWNER)).json() == []

    asyncio.run(run())
