"""Калибровка масштаба плана и перевод бумажной длины в метры трассы.

Масштаб одного вида нельзя переносить на другой вид того же листа.
Без измеренного размера перевод в метры не выполняется.
"""
from __future__ import annotations

PT_TO_PAPER_MM = 25.4 / 72.0


class ScaleError(ValueError):
    """Масштаб не задан или исходные длины непригодны."""


def paper_mm_from_pt(length_pt: float) -> float:
    if length_pt <= 0:
        raise ScaleError("длина на бумаге должна быть больше нуля")
    return float(length_pt) * PT_TO_PAPER_MM


def scale_ratio(paper_mm: float, real_mm: float) -> float:
    """Сколько миллиметров натуры приходится на 1 мм бумаги."""
    if paper_mm <= 0 or real_mm <= 0:
        raise ScaleError("для масштаба нужны положительные длина на бумаге и размер в натуре")
    return float(real_mm) / float(paper_mm)


def length_m(paper_mm: float, scale: float | None) -> float:
    if scale is None:
        raise ScaleError("масштаб вида не откалиброван")
    if paper_mm < 0 or scale <= 0:
        raise ScaleError("длина и масштаб должны быть положительными")
    return float(paper_mm) * float(scale) / 1000.0


def tray_metres(pieces: float, piece_mm: float = 3000.0) -> float:
    if pieces < 0 or piece_mm <= 0:
        raise ScaleError("число лотков и длина секции должны быть заданы")
    return float(pieces) * float(piece_mm) / 1000.0


def scales_agree(left: float, right: float, tolerance: float = 0.03) -> bool:
    """Два независимых размера одного вида считаются согласованными в пределах допуска."""
    if left <= 0 or right <= 0:
        raise ScaleError("сравнивать можно только положительные масштабы")
    return abs(left - right) / max(left, right) <= tolerance
