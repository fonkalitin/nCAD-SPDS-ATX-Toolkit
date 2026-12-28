"""Цветовая и шрифтовая разметка упоминаний документов и листов в отчёте."""
from __future__ import annotations

import html
import re

# Порядок важен: сначала длинные и составные имена.
RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "doc-file",
        re.compile(
            r"(?:[\w./\\-]+)?(?:АТХ|ATX|RD)[^\s,;]*\.(?:pdf|dwg|xlsx|docm)",
            re.I,
        ),
    ),
    ("doc-file", re.compile(r"АДРЕСАЦИЯ[^\s,;]*\.xlsx", re.I)),
    ("doc-ol", re.compile(r"АТХ1\.DSH\d+", re.I)),
    ("doc-soi", re.compile(r"АТХ[12]\.SOI", re.I)),
    ("doc-soi", re.compile(r"(?<![А-ЯA-Zа-яa-z])СО(?![А-ЯA-Zа-яa-z])")),
    ("doc-tbl", re.compile(r"АТХ2\.TBL", re.I)),
    ("doc-itl", re.compile(r"АТХ2\.ITL", re.I)),
    ("doc-boq", re.compile(r"АТХ2\.BOQ", re.I)),
    ("doc-tx", re.compile(r"ТХ\.(?:ТА|TBL|INT|ТИП|ТЗ|ПЭ)", re.I)),
    ("doc-atx1", re.compile(r"(?<![А-ЯA-Zа-яa-z])АТХ1(?![0-9A-Z])", re.I)),
    ("doc-atx2", re.compile(r"(?<![А-ЯA-Zа-яa-z])АТХ2(?![0-9A-Z])", re.I)),
    (
        "doc-scheme",
        re.compile(
            r"(?:схем(?:а|ы|е|у|ой|ою|ам|ами|ах)|черт[её]ж(?:а|е|у|ом|и|ей|ам|ами|ах)?)"
            r"(?:\s+соединений(?:\s+внешних(?:\s+проводок)?)?)?"
            r"(?:\s*[,:]?\s*(?:листа|листов|лист|л\.)\s*\d+(?:\s*(?:и|,|–|-)\s*\d+)*)?",
            re.I,
        ),
    ),
    (
        "doc-bom",
        re.compile(
            r"переч(?:ень|ня|ню|нем|не|ни|ней|ням|нями|нях)"
            r"(?:\s+элементов)?"
            r"(?:\s+(?:листа|листов|лист|л\.)(?:\s*\d+(?:\s*(?:и|,|–|-)\s*\d+)*)?)?",
            re.I,
        ),
    ),
    (
        "doc-tbl",
        re.compile(
            r"(?:таблиц(?:а|ы|е|у|ей|ею)\s+подключений|(?<![.\w])TBL)(?:\s+(?:листа|лист|л\.)\s*\d+)?",
            re.I,
        ),
    ),
    (
        "doc-soi",
        re.compile(
            r"(?:сводн(?:ая|ой|ую|ой)\s+)?спецификаци(?:я|и|ю|ей|ею|ям|ями|ях)|(?<![.\w])SOI",
            re.I,
        ),
    ),
    (
        "doc-ol",
        re.compile(
            r"опросн(?:ый|ого|ому|ым|ом|ые|ых|ым|ыми)\s+лист(?:а|у|ом|е|ы|ов|ам|ами|ах)?|(?<![.\w])DSH\d+|(?<![А-ЯA-Zа-яa-z])ОЛ(?![А-ЯA-Zа-яa-z])",
            re.I,
        ),
    ),
    ("doc-itl", re.compile(r"(?<![.\w])ITL|ведомост[ьи]\s+закладных", re.I)),
    ("doc-boq", re.compile(r"(?<![.\w])BOQ|исходн(?:ые|ых)\s+данн(?:ые|ых)\s+ПНР", re.I)),
    ("doc-plan", re.compile(r"план(?:а|у|ом|е|ы|ов|ам|ами|ах)?(?:\s+(?:листа|листов|лист)\s*\d+(?:\s*(?:и|,|–|-)\s*\d+)*)?", re.I)),
    ("doc-tx", re.compile(r"(?<![А-ЯA-Zа-яa-z])ТХ(?![А-ЯA-Zа-яa-z0-9])", re.I)),
    ("doc-addr", re.compile(r"адресаци[яиею]|Ввод_вывод", re.I)),
    ("doc-dwg", re.compile(r"(?<![A-Z])DWG(?![A-Z])", re.I)),
    ("doc-file", re.compile(r"(?<![A-Z])PDF(?![A-Z])", re.I)),
    (
        "doc-sheet",
        re.compile(r"(?:лист(?:а|ов|е|ы)?|л\.|стр\.)\s*\d+(?:\s*(?:и|,|–|-)\s*\d+)*", re.I),
    ),
]


LEGEND = [
    ("doc-atx1", "том АТХ1"),
    ("doc-atx2", "том АТХ2"),
    ("doc-scheme", "схема / чертёж"),
    ("doc-bom", "перечень листа"),
    ("doc-soi", "спецификация СО"),
    ("doc-ol", "опросный лист"),
    ("doc-tbl", "таблица подключений"),
    ("doc-itl", "ведомость закладных"),
    ("doc-boq", "смета / ПНР"),
    ("doc-plan", "план"),
    ("doc-tx", "исходные ТХ"),
    ("doc-addr", "адресация АСУТП"),
    ("doc-dwg", "DWG"),
    ("doc-sheet", "номер листа / страницы"),
    ("doc-file", "имя файла"),
]


CSS = """
.doc-legend { margin: 8px 0 16px; }
.doc-legend .doc { margin: 0 6px 6px 0; }
.doc {
  display: inline;
  padding: 0 4px;
  border-radius: 3px;
  font-weight: 650;
  white-space: normal;
}
.doc-atx1 { color: #0b3a6e; background: #d9e8f8; font-family: "Segoe UI", Arial, sans-serif; }
.doc-atx2 { color: #3b1d6e; background: #e6dcf6; font-family: "Segoe UI", Arial, sans-serif; }
.doc-scheme { color: #0b4f4a; background: #d4f0ec; font-family: Consolas, "Cascadia Mono", monospace; }
.doc-bom { color: #5a4300; background: #f3e6b8; font-family: Cambria, Georgia, serif; }
.doc-soi { color: #5b1d5e; background: #f3d9f4; font-family: Cambria, Georgia, serif; }
.doc-ol { color: #7a3b00; background: #f8e0c8; font-family: "Segoe UI", Arial, sans-serif; font-style: italic; }
.doc-tbl { color: #0d3d73; background: #d6e6fb; font-family: Cambria, Georgia, serif; }
.doc-itl { color: #6b1d2a; background: #f6d6dc; font-family: Cambria, Georgia, serif; }
.doc-boq { color: #5c4a00; background: #f7efc2; font-family: "Segoe UI", Arial, sans-serif; }
.doc-plan { color: #0a4d68; background: #d3eef7; font-family: Consolas, "Cascadia Mono", monospace; }
.doc-tx { color: #1d5a2a; background: #d9efd8; font-family: Georgia, serif; }
.doc-addr { color: #6a1b4d; background: #f6d7ea; font-family: Consolas, "Cascadia Mono", monospace; }
.doc-dwg { color: #243447; background: #e2e7ec; font-family: Consolas, "Cascadia Mono", monospace; }
.doc-sheet { color: #1f2933; background: #ece7d8; font-family: Consolas, "Cascadia Mono", monospace; }
.doc-file { color: #1b1f24; background: #eef1f4; font-family: Consolas, "Cascadia Mono", monospace; font-size: 12px; }
"""


def mark_html(text: object) -> str:
    raw = html.escape(str(text), quote=True)
    spans: list[tuple[int, int, str]] = []
    occupied = [False] * (len(raw) + 1)

    def free(start: int, end: int) -> bool:
        return not any(occupied[start:end])

    for css, pattern in RULES:
        for match in pattern.finditer(raw):
            start, end = match.span()
            before = raw[start - 1] if start else ""
            after = raw[end] if end < len(raw) else ""
            if before.isalnum() or after.isalnum():
                continue
            if start == end or not free(start, end):
                continue
            spans.append((start, end, css))
            for i in range(start, end):
                occupied[i] = True
    if not spans:
        return raw
    spans.sort()
    out: list[str] = []
    cursor = 0
    for start, end, css in spans:
        out.append(raw[cursor:start])
        out.append(f'<span class="doc {css}">{raw[start:end]}</span>')
        cursor = end
    out.append(raw[cursor:])
    return "".join(out)


def legend_html() -> str:
    chips = "".join(f'<span class="doc {css}">{html.escape(label)}</span>' for css, label in LEGEND)
    return f'<div class="doc-legend"><strong>Документы и листы.</strong> {chips}</div>'
