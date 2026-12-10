"""Compare uncached and cached ASGI requests on a synthetic query."""

import asyncio
import json
import math
from statistics import median
from time import perf_counter

from httpx import ASGITransport, AsyncClient

from backend.app.demo import create_demo

TOKEN = "synthetic-benchmark-token"
BODY = {"dataset_id": "energy_readings", "group_by": "region", "aggregation": "sum", "measure": "amount"}


async def main():
    async with AsyncClient(transport=ASGITransport(app=create_demo(TOKEN)), base_url="http://test") as client:
        async def query(cache, limit):
            started = perf_counter()
            response = await client.post("/api/v1/query", headers={"Authorization": "Bearer " + TOKEN},
                                         json={**BODY, "limit": limit})
            elapsed = (perf_counter() - started) * 1000
            response.raise_for_status()
            data = response.json()
            assert data["cache"] == cache
            assert [row["value"] for row in data["rows"]] == [20, 25, 0]
            return elapsed

        misses = [await query("miss", limit) for limit in range(21, 72)]
        await query("miss", 100)
        hits = [await query("hit", 100) for _ in misses]

    def report(values):
        return {"p50_ms": round(median(values), 3),
                "p95_ms": round(sorted(values)[math.ceil(0.95 * len(values)) - 1], 3)}

    print(json.dumps({"transport": "ASGI", "samples_per_mode": len(misses),
                      "miss": report(misses), "hit": report(hits)}))


if __name__ == "__main__":
    asyncio.run(main())
