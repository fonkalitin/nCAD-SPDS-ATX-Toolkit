"""Длина полилинии и отделение осевой линии лотка от пары кромок.

Сумма обеих кромок лотка даёт удвоенную длину. Замкнутый контур участка
тоже не является длиной трассы.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence


def _xy(point) -> tuple[float, float] | None:
    if isinstance(point, dict):
        point = point.get("point_wcs") or point.get("point") or point.get("wcs")
    if isinstance(point, (list, tuple)) and len(point) >= 2:
        return float(point[0]), float(point[1])
    return None


def polyline_length(vertices: Sequence, closed: bool = False) -> float | None:
    pts = [_xy(v) for v in vertices]
    pts = [p for p in pts if p is not None]
    if len(pts) < 2:
        return None
    total = 0.0
    for a, b in zip(pts, pts[1:]):
        total += math.hypot(b[0] - a[0], b[1] - a[1])
    if closed and (pts[0] != pts[-1]):
        total += math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1])
    return total


def looks_like_outline(length: float, dx: float, dy: float, closed: bool) -> bool:
    """Длинный узкий замкнутый или почти замкнутый контур — обход участка, не ось."""
    if length <= 0:
        return False
    span = max(dx, dy)
    narrow = min(dx, dy)
    if span <= 0:
        return False
    if closed and length > 1.6 * span and narrow < 0.08 * span:
        return True
    if (not closed) and length > 1.8 * span and narrow < 0.05 * max(span, 1.0):
        return True
    return False


def centerline_from_pair(length_a: float, length_b: float, tolerance: float = 0.08) -> float | None:
    """Если две кромки почти одной длины, вернуть одну длину оси."""
    if length_a <= 0 or length_b <= 0:
        return None
    if abs(length_a - length_b) / max(length_a, length_b) <= tolerance:
        return (length_a + length_b) / 2.0
    return None


def sum_centerlines(lengths: Iterable[float]) -> float:
    return float(sum(lengths))
