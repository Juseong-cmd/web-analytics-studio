import asyncio
import json
import logging
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from backend.app.demo import create_demo
from backend.app.documents import PostgresDocuments
from backend.app.main import create_app
from backend.app.uploads import UploadStore
from scripts import operations_backup


OWNER = {"Authorization": "Bearer owner"}
VISITOR = {"Authorization": "Bearer visitor"}
UPLOAD = {**OWNER, "X-Dataset-Name": "synthetic.csv", "X-Dataset-Format": "csv"}


def test_readiness_fails_closed_and_logs_only_bounded_fields(tmp_path, caplog):
    class UnavailableDocuments:
        def probe(self):
            raise OSError("sensitive-probe-detail")

    app = create_app(documents=UnavailableDocuments(), uploads=UploadStore(tmp_path, min_free_bytes=0))

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/health")).status_code == 200
            ready = await client.get("/api/ready?private=synthetic-secret")
            assert ready.status_code == 503 and ready.json() == {"status": "unavailable"}
            assert ready.headers["Cache-Control"] == "no-store"
            assert (await client.get("/api/nonexistent-123-private")).status_code == 404
        unavailable = create_app(uploads=UploadStore(tmp_path, min_free_bytes=2**100))
        async with AsyncClient(transport=ASGITransport(app=unavailable), base_url="http://test") as client:
            assert (await client.get("/api/ready")).status_code == 503
        missing = create_app(uploads=UploadStore(tmp_path / "unmounted", min_free_bytes=0))
        async with AsyncClient(transport=ASGITransport(app=missing), base_url="http://test") as client:
            assert (await client.get("/api/ready")).status_code == 503
        available = create_app(uploads=UploadStore(tmp_path, min_free_bytes=0))
        async with AsyncClient(transport=ASGITransport(app=available), base_url="http://test") as client:
            assert (await client.get("/api/ready")).json() == {"status": "ready"}

    with caplog.at_level(logging.INFO, logger="uvicorn.error.operations"):
        asyncio.run(run())
    assert "sensitive-probe-detail" not in caplog.text
    assert "synthetic-secret" not in caplog.text
    assert "nonexistent-123-private" not in caplog.text
    events = [json.loads(record.message) for record in caplog.records]
    assert any(event.get("operation") == "getReadiness" and event.get("status") == 503 for event in events)
    assert {event.get("component") for event in events if event["event"] == "readiness_failed"} == {"uploads", "documents"}
    assert not list(tmp_path.iterdir())


def test_refresh_records_status_and_preserves_latest_success_across_versions(tmp_path):
    async def run():
        app = create_demo("owner", visitor_token="visitor", uploads=UploadStore(tmp_path))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            created = await client.post("/api/v1/datasets/upload", headers=UPLOAD, content=b"part,count\nA,1\n")
            assert created.status_code == 201
            source = created.json()
            path = f"/api/v1/datasets/{source['id']}/refresh-history"
            initial = (await client.get(path, headers=OWNER)).json()
            assert initial["runs"] == [] and initial["published_at"] == source["published_at"]
            assert (await client.get(path, headers=VISITOR)).status_code == 404
            headers = {**UPLOAD, "X-Refresh-Dataset": source["id"]}
            rejected = await client.post("/api/v1/datasets/upload", headers=headers, content=b"part,other\nA,2\n")
            assert rejected.status_code == 422
            refreshed = await client.post("/api/v1/datasets/upload", headers=headers, content=b"part,count\nA,5\n")
            assert refreshed.status_code == 201
            newest = refreshed.json()
            rejected = await client.post("/api/v1/datasets/upload", headers=headers, content=b"part,other\nA,3\n")
            assert rejected.status_code == 422
            result = (await client.get(path, headers=OWNER)).json()
            assert [run["status"] for run in result["runs"]] == ["rejected", "succeeded", "rejected"]
            assert result["current_snapshot_id"] == source["id"]
            assert result["latest_success"]["snapshot_id"] == newest["id"]
            assert result["latest_success"]["finished_at"] == newest["published_at"]
            path = f"/api/v1/datasets/{newest['id']}/refresh-history"
            current = (await client.get(path, headers=OWNER)).json()
            assert current["published_at"] == newest["published_at"] and current["runs"] == result["runs"]

    asyncio.run(run())


def test_published_snapshot_recovers_refresh_result_without_terminal_record(tmp_path):
    from backend.app.query.models import Principal

    source = tmp_path / "sample.csv"
    source.write_text("part,count\nA,1\n", encoding="utf8")
    store = UploadStore(tmp_path / "uploads")
    owner = Principal("test", "owner")
    initial = store.add(owner, "Test", "csv", source)
    _, run = store.start_refresh(owner, initial.id)
    latest = store.add(owner, "New Test", "csv", source, initial.id, run)
    result = store.refresh_history(owner, initial.id)
    assert result.latest_success.status == "succeeded"
    assert result.latest_success.snapshot_id == latest.id


def test_real_postgres_and_upload_backup_restore(tmp_path):
    dsn = os.environ.get("WAS_TEST_POSTGRES_DSN")
    tools = os.environ.get("WAS_TEST_BACKUP_BIN")
    if not dsn or not tools:
        pytest.skip("Set WAS_TEST_POSTGRES_DSN and WAS_TEST_BACKUP_BIN for real backup validation")
    bin_dir = Path(tools)
    current_name = "was_ops_" + uuid4().hex
    restored_name = "was_ops_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(current_name)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restored_name)))
        try:
            primary = make_conninfo(dsn, dbname=current_name)
            recovery = make_conninfo(dsn, dbname=restored_name)
            documents = PostgresDocuments(primary)
            documents.initialize()
            uploads = tmp_path / "uploads"
            recovered_uploads = tmp_path / "recovered"
            backup = tmp_path / "backup"

            async def populate():
                app = create_demo("owner", visitor_token="visitor", documents=documents, uploads=UploadStore(uploads))
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    original = (await client.post("/api/v1/datasets/upload", headers=UPLOAD,
                                                  content=b"part,count\nA,1\n")).json()["id"]
                    dataset = (await client.post("/api/v1/datasets/upload", headers={**UPLOAD, "X-Refresh-Dataset": original},
                                                 content=b"part,count\nA,8\n")).json()["id"]
                    spec = {"title": "Synthetic backup", "pages": [{"id": str(uuid4()), "title": "Overview",
                            "visualizations": [{"id": str(uuid4()), "title": "Total", "kind": "kpi",
                              "query": {"dataset_id": dataset, "aggregation": "sum", "measure": "count"}}]}]}
                    created = await client.post("/api/v1/documents", json=spec, headers=OWNER)
                    assert created.status_code == 201, created.text
                    return created.json()["id"], dataset

            identifier, dataset = asyncio.run(populate())
            operations_backup.create(backup, uploads, primary, bin_dir=bin_dir)
            manifest = operations_backup.verify(backup, bin_dir=bin_dir)
            assert len(manifest["files"]) == 6
            operations_backup.restore(backup, recovered_uploads, recovery, bin_dir=bin_dir)

            async def inspect():
                recovered = PostgresDocuments(recovery)
                recovered.probe()
                app = create_demo("owner", visitor_token="visitor", documents=recovered, uploads=UploadStore(recovered_uploads))
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    opened = await client.get(f"/api/v1/documents/{identifier}", headers=OWNER)
                    assert opened.json()["analysis"]["title"] == "Synthetic backup"
                    query = await client.post("/api/v1/query", headers=OWNER, json={
                        "dataset_id": dataset, "aggregation": "sum", "measure": "count",
                    })
                    assert query.json()["rows"][0]["value"] == 8
                    result = await client.get(f"/api/v1/datasets/{dataset}/refresh-history", headers=OWNER)
                    assert result.json()["latest_success"]["snapshot_id"] == dataset
                    assert (await client.get(f"/api/v1/documents/{identifier}", headers=VISITOR)).status_code == 404

            asyncio.run(inspect())
            with pytest.raises(ValueError, match="empty database"):
                operations_backup.restore(backup, tmp_path / "alternate", recovery, bin_dir=bin_dir)
            parquet = next((backup / "uploads").rglob("*.parquet"))
            with parquet.open("ab") as corrupted:
                corrupted.write(b"tampered")
            with pytest.raises(ValueError, match="checksums"):
                operations_backup.verify(backup, bin_dir=bin_dir)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(current_name)))
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(restored_name)))
