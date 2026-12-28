"""Чтение линий плана из PDF с учётом поворота страницы.

Сумма линий сама по себе не является длиной лотка: в сумму попадают рамка,
таблицы, стены и обе кромки лотка, если их не отделить.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

from scale import paper_mm_from_pt


def displayed_segments(page: Any) -> list[dict[str, Any]]:
    import pymupdf

    rot = page.rotation_matrix
    rows: list[dict[str, Any]] = []
    for drawing in page.get_drawings():
        width = float(drawing.get("width") or 0.0)
        color = tuple(round(float(c), 3) for c in (drawing.get("color") or (0, 0, 0)))
        for item in drawing.get("items") or []:
            if item[0] != "l":
                continue
            p1 = pymupdf.Point(item[1]) * rot
            p2 = pymupdf.Point(item[2]) * rot
            length_pt = math.hypot(p2.x - p1.x, p2.y - p1.y)
            if length_pt <= 0:
                continue
            rows.append(
                {
                    "x1": p1.x,
                    "y1": p1.y,
                    "x2": p2.x,
                    "y2": p2.y,
                    "length_pt": length_pt,
                    "paper_mm": paper_mm_from_pt(length_pt),
                    "width": width,
                    "color": color,
                }
            )
    return rows


def in_box(segment: dict[str, Any], box: tuple[float, float, float, float]) -> bool:
    mx = (segment["x1"] + segment["x2"]) / 2.0
    my = (segment["y1"] + segment["y2"]) / 2.0
    x0, y0, x1, y1 = box
    return x0 <= mx <= x1 and y0 <= my <= y1


def sum_paper_mm(
    segments: Iterable[dict[str, Any]],
    *,
    color: tuple[float, float, float] | None = None,
    min_width: float | None = None,
    box: tuple[float, float, float, float] | None = None,
) -> float:
    total = 0.0
    for segment in segments:
        if color is not None and tuple(segment["color"]) != tuple(color):
            continue
        if min_width is not None and float(segment["width"]) < min_width:
            continue
        if box is not None and not in_box(segment, box):
            continue
        total += float(segment["paper_mm"])
    return total
