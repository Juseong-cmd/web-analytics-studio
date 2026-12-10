import asyncio

from httpx import ASGITransport, AsyncClient

from backend.app.main import app


def test_health_is_available_with_documented_response():
    async def read_contract():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.get("/api/health"), (await client.get("/openapi.json")).json()

    response, openapi = asyncio.run(read_contract())
    operation = openapi["paths"]["/api/health"]["get"]
    response_schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    field = openapi["components"]["schemas"]["HealthResponse"]["properties"]["status"]

    assert response.status_code == 200
    assert response.json() == {"status": field["const"]}
    assert operation["operationId"] == "getHealth"
    assert response_schema == {"$ref": "#/components/schemas/HealthResponse"}
