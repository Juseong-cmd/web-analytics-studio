import asyncio
import os
import shutil
import subprocess
from dataclasses import replace

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.demo import DEMO_PRINCIPAL, DemoIdentity, create_demo, demo_grant
from backend.app.function_registry import FunctionFailure, FunctionRegistry
from backend.app.main import create_app
from backend.app.uploads import UploadStore

OWNER = {"Authorization": "Bearer owner"}
VISITOR = {"Authorization": "Bearer visitor"}


async def upload(client, data):
    reply = await client.post("/api/v1/datasets/upload", content=data,
                              headers={**OWNER, "X-Dataset-Name": "synthetic.csv", "X-Dataset-Format": "csv"})
    assert reply.status_code == 201, reply.text
    return reply.json()["id"]


async def rows(client, identifier, headers=OWNER):
    return await client.post("/api/v1/rows", headers=headers, json={
        "query": {"dataset_id": identifier, "aggregation": "count_rows"},
    })


def test_python_function_registers_isolated_snapshot(tmp_path):
    async def run():
        app = create_demo("owner", visitor_token="visitor", uploads=UploadStore(tmp_path))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            path = "/api/v1/data-functions"
            assert (await client.get(path)).status_code == 401
            catalog = (await client.get(path, headers=OWNER)).json()
            assert {item["runtime"] for item in catalog} == {"python", "r"}
            assert all("script" not in item for item in catalog)
            identifier = await upload(client, b"group,value\nkeep,1\nkeep,2\nkeep,3\nkeep,100\nother,1000\n")
            run_path = path + "/robust_outliers/runs"
            spec = {"version": "1.0.0", "dataset_id": identifier, "inputs": {"value": "value"},
                    "filters": [{"column": "group", "operator": "eq", "value": "keep"}]}
            assert (await client.post(run_path, json=spec, headers=VISITOR)).status_code == 404
            assert (await client.post(run_path, json={**spec, "version": "2.0.0"}, headers=OWNER)).status_code == 404
            assert (await client.post(run_path, json={**spec, "inputs": {"value": "group"}}, headers=OWNER)).status_code == 422
            assert (await client.post(run_path, json={**spec, "script": "hello.py"}, headers=OWNER)).status_code == 422
            assert (await client.post(run_path, json={**spec, "parameters": {"threshold": -1}}, headers=OWNER)).status_code == 422
            reply = await client.post(run_path, json=spec, headers=OWNER)
            assert reply.status_code == 201, reply.text
            dataset = reply.json()
            assert dataset["lineage"] == {"inputs": [identifier], "operation": "data_function",
                                          "function_id": "robust_outliers", "function_version": "1.0.0"}
            snapshot = await rows(client, dataset["id"])
            values = [item["values"] for item in snapshot.json()["rows"]]
            assert [item["value"] for item in values] == [1, 2, 3, 100]
            assert [item["outlier"] for item in values] == [False, False, False, True]
            assert (await rows(client, dataset["id"], VISITOR)).status_code == 404
            assert (await rows(client, identifier)).json()["rows"][-1]["values"]["value"] == 1000
            too_many = await upload(client, b"value\n" + b"1\n" * 1001)
            reply = await client.post(run_path, headers=OWNER, json={
                "version": "1.0.0", "dataset_id": too_many, "inputs": {"value": "value"},
            })
            assert reply.status_code == 422
            assert "1,000" in reply.json()["detail"]

    asyncio.run(run())


def test_registered_r_function_uses_actual_r_runtime(tmp_path):
    if not shutil.which("Rscript"):
        if os.environ.get("WAS_TEST_R") == "1":
            pytest.fail("Rscript is required for this test environment")
        pytest.skip("Rscript is not installed")

    async def run():
        app = create_demo("owner", uploads=UploadStore(tmp_path))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            identifier = await upload(client, b"predictor,response\n1,3\n2,5\n3,7\n")
            response = await client.post("/api/v1/data-functions/linear_fit/runs", headers=OWNER, json={
                "version": "1.0.0", "dataset_id": identifier, "inputs": {"x": "predictor", "y": "response"},
            })
            assert response.status_code == 201, response.text
            output = await rows(client, response.json()["id"])
            values = [item["values"] for item in output.json()["rows"]]
            assert [item["fitted"] for item in values] == pytest.approx([3, 5, 7])
            assert [item["residual"] for item in values] == pytest.approx([0, 0, 0])

    asyncio.run(run())


def test_rejects_persistent_outputs_from_external_grants(tmp_path):
    async def run():
        external = replace(demo_grant(), engine="impala")
        uploads = UploadStore(tmp_path)
        app = create_app(verifier=DemoIdentity("owner"), grants={DEMO_PRINCIPAL: {external.summary.id: external}},
                         uploads=uploads, data_functions=True)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/v1/data-functions/robust_outliers/runs", headers=OWNER, json={
                "version": "1.0.0", "dataset_id": external.summary.id, "inputs": {"value": "amount"},
            })
            assert response.status_code == 403, response.text
            assert not uploads.grants(DEMO_PRINCIPAL)

    asyncio.run(run())


def test_function_timeout_uses_fixed_script_and_discards_errors(monkeypatch):
    registry = FunctionRegistry(timeout=0.1)

    def timeout(command, **options):
        assert command[-1].endswith("/robust_outliers.py") or command[-1].endswith("\\robust_outliers.py")
        assert options["timeout"] == 0.1
        assert "SYNTHETIC_FUNCTION_SECRET" not in options["env"]
        raise subprocess.TimeoutExpired("synthetic", 0.1)

    monkeypatch.setenv("SYNTHETIC_FUNCTION_SECRET", "secret")
    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(FunctionFailure):
        registry.run(registry.definitions["robust_outliers", "1.0.0"], [(1,)], {"threshold": 3.5})
