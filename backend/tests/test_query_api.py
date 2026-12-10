from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.demo import DEMO_PRINCIPAL, create_demo, demo_grant
from backend.app.identity import IdentityError
from backend.app.main import create_app
from backend.app.query.models import Principal, QueryResult

QUERY = {"dataset_id": "energy_readings", "aggregation": "sum", "measure": "amount",
         "group_by": "region"}
AUTH = {"Authorization": "Bearer synthetic-test-token"}
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def api():
    transport = ASGITransport(app=create_demo("synthetic-test-token"))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_protected_routes_have_a_default_deny_policy():
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as client:
        assert (await client.get("/api/health")).status_code == 200
        assert (await client.get("/api/v1/datasets", headers={"X-User": "demo"})).status_code == 401
        assert (await client.post("/api/v1/query", json=QUERY, headers=AUTH)).status_code == 401


async def test_query_returns_correct_values_and_cache_status():
    async with api() as client:
        result = await client.post("/api/v1/query", json=QUERY, headers=AUTH)
        assert result.status_code == 200, result.text
        assert result.headers["Cache-Control"] == "no-store"
        assert result.json() == {
            "rows": [{"group": "North", "value": 20, "row_count": 3},
                     {"group": "South", "value": 25, "row_count": 2},
                     {"group": None, "value": 0, "row_count": 1}],
            "truncated": False, "cache": "miss", "source_revision": "fixture-1",
        }
        assert (await client.post("/api/v1/query", json=QUERY, headers=AUTH)).json()["cache"] == "hit"
        filtered = (await client.post("/api/v1/query", json={**QUERY, "limit": 1, "filters": [
            {"column": "source", "operator": "eq", "value": "Wind"},
        ]}, headers=AUTH)).json()
        assert filtered["truncated"] is True
        assert filtered["rows"] == [{"group": "North", "value": None, "row_count": 1}]


@pytest.mark.parametrize("override", [
    {"group_by": "unregistered"},
    {"limit": 201},
    {"measure": "source"},
    {"filters": [{"column": "amount", "operator": "eq", "value": "thirty"}]},
    {"filters": [{"column": "source", "operator": "eq", "value": None}]},
    {"filters": [{"column": "source", "operator": "is_null", "value": "Wind"}]},
])
async def test_invalid_queries_are_rejected(override):
    async with api() as client:
        assert (await client.post("/api/v1/query", json={**QUERY, **override}, headers=AUTH)).status_code == 422


async def test_subject_cannot_read_another_subjects_cached_query():
    class FixtureIdentity:
        def verify(self, credential):
            if credential == "owner":
                return DEMO_PRINCIPAL
            if credential == "visitor":
                return Principal("local-synthetic", "visitor")
            raise IdentityError

    class RecordingEngine:
        calls = 0

        def execute(self, query, grant):
            self.calls += 1
            return QueryResult(rows=[], truncated=False)

    engine = RecordingEngine()
    app = create_app(verifier=FixtureIdentity(),
                     grants={DEMO_PRINCIPAL: {"energy_readings": demo_grant()}},
                     engines={"duckdb": engine})
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        owner = {"Authorization": "Bearer owner"}
        visitor = {"Authorization": "Bearer visitor"}
        assert (await client.post("/api/v1/query", json=QUERY, headers=owner)).json()["cache"] == "miss"
        assert (await client.post("/api/v1/query", json=QUERY, headers=owner)).json()["cache"] == "hit"
        assert (await client.get("/api/v1/datasets", headers=visitor)).json() == []
        assert (await client.post("/api/v1/query", json=QUERY, headers=visitor)).status_code == 404
        assert engine.calls == 1
