"""Сверка длин кабеля: схема, перечень листа и сводная спецификация."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def _norm_mark(mark: str) -> str:
    return " ".join(str(mark).replace("x", "х").replace("X", "х").split())


def sum_by_mark(rows: list[dict[str, Any]]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for row in rows:
        mark = _norm_mark(row["mark"])
        totals[mark] += float(row["length_m"])
    return dict(totals)


def compare_cable_sums(payload: dict[str, Any]) -> dict[str, Any]:
    scheme = sum_by_mark(payload.get("scheme") or [])
    bom = sum_by_mark(payload.get("bom") or [])
    so_src = payload.get("so") or payload.get("soi") or {}
    so = {_norm_mark(mark): float(length) for mark, length in so_src.items()}
    marks = sorted(set(scheme) | set(bom) | set(so))
    rows = []
    mismatches = []
    for mark in marks:
        item = {
            "mark": mark,
            "scheme_m": scheme.get(mark, 0.0),
            "bom_m": bom.get(mark, 0.0),
            "so_m": so.get(mark, 0.0),
        }
        item["scheme_eq_so"] = item["scheme_m"] == item["so_m"]
        item["bom_eq_so"] = item["bom_m"] == item["so_m"]
        item["scheme_eq_bom"] = item["scheme_m"] == item["bom_m"]
        rows.append(item)
        if not (item["scheme_eq_so"] and item["bom_eq_so"] and item["scheme_eq_bom"]):
            mismatches.append(item)
    return {
        "rows": rows,
        "mismatches": mismatches,
        "scheme_equals_so_but_bom_differs": [
            item["mark"]
            for item in rows
            if item["scheme_eq_so"] and not item["bom_eq_so"]
        ],
    }


def main() -> None:
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Сверить суммы кабеля схемы, перечней и СО")
    parser.add_argument("payload")
    args = parser.parse_args()
    data = json.loads(Path(args.payload).read_text(encoding="utf-8"))
    print(json.dumps(compare_cable_sums(data), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
