import csv
from pathlib import Path

import perspective

DATASET = Path(__file__).resolve().parents[1] / "examples/datasets/energy-golden.csv"


def test_split_view_preserves_golden_cells():
    with DATASET.open(newline="", encoding="utf-8") as dataset:
        records = [
            {"row_id": int(row["row_id"]), "region": row["region"] or None,
             "source": row["source"], "amount": int(row["amount"]) if row["amount"] else None}
            for row in csv.DictReader(dataset)
        ]
    table = perspective.table(records, index="row_id")
    view = table.view(group_by=["region"], split_by=["source"], columns=["amount"],
                      aggregates={"amount": "sum"})
    try:
        rows = {tuple(row["__ROW_PATH__"]): row for row in view.to_records()}
        assert rows[()]["Solar|amount"] == 40
        assert rows[()]["Wind|amount"] == 5
        assert rows[("North",)]["Solar|amount"] == 20
        assert rows[("South",)]["Wind|amount"] == 5
        assert rows[(None,)]["Wind|amount"] == 0
    finally:
        view.delete()
        table.delete()
