import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.demo import create_demo


HEADERS = {"Authorization": "Bearer analyst"}
QUERY = {"dataset_id": "energy_readings", "aggregation": "count_rows"}


async def query(client, **options):
    response = await client.post("/api/v1/query", json={**QUERY, **options}, headers=HEADERS)
    assert response.status_code == 200, response.text
    return response.json()["rows"]


def test_typed_calculations_filters_and_exact_marking():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("analyst")), base_url="http://test") as client:
            calculations = [
                {"name": "adjusted", "formula": "if_else(is_null(amount), 0, amount * 2)", "kind": "integer"},
                {"name": "label", "formula": "concat(lower(region), '-zone')", "kind": "text"},
            ]
            config = dict(calculations=calculations, group_by="label", expression="sum(adjusted) / count_rows()",
                          filters=[{"column": "adjusted", "operator": "gte", "value": 10}])
            rows = await query(client, **config)
            assert [(row["group"], row["value"], row["row_count"]) for row in rows] == [
                ("north-zone", 20, 2), ("south-zone", 25, 2),
            ]
            marked = await client.post("/api/v1/rows", json={
                "query": {**QUERY, **config}, "group_selected": True, "group": "south-zone",
            }, headers=HEADERS)
            assert marked.status_code == 200, marked.text
            payload = marked.json()
            assert [(row["id"], row["values"]["adjusted"]) for row in payload["rows"]] == [(4, 40), (5, 10)]
            limited = await query(client, **config, selection={"revision": payload["revision"], "rows": [2, 5]})
            assert [row["value"] for row in limited] == [20, 10]
            zero = await query(client, expression="sum(amount) / (count_rows() - count_rows())")
            assert zero[0]["value"] is None
            ratio = await query(client, dataset_id="energy_workspace", expression="sum(usage) / sum(capacity)")
            assert ratio[0]["value"] == pytest.approx(2610 / 1116)
            transformed = await query(client, dataset_id="energy_workspace", calculations=[
                {"name": "month_number", "formula": "month(month)"},
                {"name": "period_label", "formula": "if_else(day(month) == 1 and year(month) == 2025, upper(source), 'other')"},
            ], group_by="month_number", expression='count(if_else(period_label == "SOLAR", 1, None))')
            assert [row["value"] for row in transformed] == [3] * 6
            assert [row["group"] for row in transformed] == [1, 2, 3, 4, 5, 6]
            assert len(await query(client, expression="moving_avg(sum(amount), 2)", group_by="region", limit=2)) == 2
            moving = await query(client, expression="moving_avg(sum(amount), 2)", group_by="region")
            assert [row["value"] for row in moving] == [20, 22.5, 12.5]

    asyncio.run(run())


@pytest.mark.parametrize("formula", ["missing + 1", "amount.real", "upper(amount)", "amount + 'x'", "1 +"])
def test_expression_editor_reports_type_or_syntax_error(formula):
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("analyst")), base_url="http://test") as client:
            response = await client.post("/api/v1/expressions/check", json={
                "dataset_id": QUERY["dataset_id"], "formula": formula,
            }, headers=HEADERS)
            assert response.status_code == 200
            result = response.json()
            assert result["error"] and result["kind"] is None
            assert result["line"] == 1 and result["column"] >= 1
            assert set(result["columns"]) == {"amount", "region", "source"}
            assert "sum" not in result["functions"]

    asyncio.run(run())


def test_calculation_names_and_type_are_validated_on_execution():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("analyst")), base_url="http://test") as client:
            for item in [{"name": "Amount", "formula": "1"}, {"name": "row_id", "formula": "1"},
                         {"name": "scaled", "formula": "1", "kind": "text"}]:
                response = await client.post("/api/v1/query", json={
                    **QUERY, "calculations": [item], "expression": "count_rows()",
                }, headers=HEADERS)
                assert response.status_code == 422, response.text

    asyncio.run(run())


def test_distributions_and_comparison():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("analyst")), base_url="http://test") as client:
            config = {"aggregation": "sum", "measure": "amount"}
            histogram = await query(client, **config, distribution="histogram", bins=4)
            assert [(row["group"], row["upper"], row["value"]) for row in histogram] == [
                (0, 5, 1), (5, 10, 1), (10, 15, 2), (15, 20, 1),
            ]
            box = await query(client, **config, distribution="boxplot")
            assert [(row["group"], row["box"], row["outliers"], row["row_count"]) for row in box] == [
                (None, [0, 5, 10, 10, 10], 1, 5),
            ]
            grouped = await query(client, **config, distribution="boxplot", group_by="region")
            assert [row["group"] for row in grouped] == ["North", "South", None]
            assert grouped[0]["box"] == [10, 10, 10, 10, 10]
            empty = await query(client, **config, distribution="histogram", filters=[
                {"column": "region", "operator": "eq", "value": "No match"},
            ])
            assert empty == []
            repeated = await query(client, **config, distribution="histogram", filters=[
                {"column": "region", "operator": "eq", "value": "North"},
            ])
            assert [(row["group"], row["upper"], row["value"]) for row in repeated] == [(10, 10, 2)]
            comparison = await query(client, **config, comparison_measure="amount", group_by="region")
            assert [(row["value"], row["comparison"]) for row in comparison] == [(20, 20), (25, 25), (0, 0)]

    asyncio.run(run())


def test_pivot_totals_reaggregate_and_distinguish_actual_null_groups():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=create_demo("analyst")), base_url="http://test") as client:
            response = await client.post("/api/v1/query", json={
                **QUERY, "group_by": "region", "split_by": "source", "expression": "avg(amount)",
                "pivot_totals": True, "limit": 10,
            }, headers=HEADERS)
            assert response.status_code == 200, response.text
            result = response.json()
            totals = result["totals"]
            assert {(row["group"], row["split"]): row["value"] for row in result["rows"]}[(None, "Wind")] == 0
            assert {item["group"]: item["value"] for item in totals["rows"]} == {"North": 10, "South": 12.5, None: 0}
            assert {item["split"]: item["value"] for item in totals["columns"]} == {"Solar": 40 / 3, "Wind": 2.5}
            assert totals["grand"]["value"] == 9 and totals["grand"]["row_count"] == 6
            assert not totals["truncated"]
            cached = await client.post("/api/v1/query", json={
                **QUERY, "group_by": "region", "split_by": "source", "expression": "avg(amount)",
                "pivot_totals": True, "limit": 10,
            }, headers=HEADERS)
            assert cached.json()["cache"] == "hit" and cached.json()["totals"] == totals

    asyncio.run(run())
