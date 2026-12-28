"""Как отличить чертёж плана в миллиметрах натуры от листа, начерченного в миллиметрах бумаги.

Единицы DWG «Millimeters» или «Undefined» сами по себе этого не говорят.
Проверка: шаг осей или размер и подпись масштаба.
"""
from __future__ import annotations

import re

from scale import ScaleError, scales_agree


_SCALE = re.compile(r"(?:м|m)?\s*1\s*:\s*(\d+)", re.IGNORECASE)


def parse_scale_label(text: str) -> int | None:
    """Вернуть знаменатель масштаба из подписи вида M1:100 или 1:50."""
    if not text:
        return None
    match = _SCALE.search(text.replace(" ", ""))
    if not match:
        return None
    denom = int(match.group(1))
    return denom if denom > 0 else None


def classify_drawing_space(
    drawing_span: float,
    real_mm: float,
    scale_denom: int | None,
    tolerance: float = 0.05,
) -> str:
    """Классифицировать отрезок чертежа.

    drawing_span — длина того же размера в единицах чертежа.
    real_mm — размер, подписанный на плане.
    Возвращает paper_mm, model_mm или unknown.
    """
    if drawing_span <= 0 or real_mm <= 0:
        raise ScaleError("для классификации нужны положительные длины")
    model_ratio = real_mm / drawing_span
    if scales_agree(model_ratio, 1.0, tolerance=tolerance):
        return "model_mm"
    if scale_denom and scales_agree(model_ratio, float(scale_denom), tolerance=tolerance):
        return "paper_mm"
    return "unknown"


def real_metres(drawing_span: float, space: str, scale_denom: int | None) -> float:
    """Перевести длину чертежа в метры натуры. Без классификации перевод запрещён."""
    if drawing_span < 0:
        raise ScaleError("длина чертежа не может быть отрицательной")
    if space == "model_mm":
        return float(drawing_span) / 1000.0
    if space == "paper_mm":
        if not scale_denom:
            raise ScaleError("для бумажного листа нужен знаменатель масштаба")
        return float(drawing_span) * float(scale_denom) / 1000.0
    raise ScaleError("пространство чертежа не классифицировано")
