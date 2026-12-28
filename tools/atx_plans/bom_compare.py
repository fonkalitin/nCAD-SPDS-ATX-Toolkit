"""Сверка количеств плана, листа монтажа и сводной спецификации."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def sum_quantities(rows: list[dict[str, Any]]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for row in rows:
        key = str(row["key"]).strip()
        totals[key] += float(row["quantity"])
    return dict(totals)


def compare_quantities(
    sheet_rows: list[dict[str, Any]],
    so: dict[str, float],
) -> dict[str, Any]:
    sheets = sum_quantities(sheet_rows)
    keys = sorted(set(sheets) | set(so))
    rows = []
    mismatches = []
    for key in keys:
        item = {
            "key": key,
            "sheets": sheets.get(key, 0.0),
            "so": float(so.get(key, 0.0)),
        }
        item["match"] = item["sheets"] == item["so"]
        rows.append(item)
        if not item["match"]:
            mismatches.append(item)
    return {"rows": rows, "mismatches": mismatches, "matched": not mismatches}
