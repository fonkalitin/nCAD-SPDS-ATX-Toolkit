"""Запись читаемой таблицы СУЗ в XLSX без внешних зависимостей."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _col_letter(col: int) -> str:
    letters = ""
    n = col
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _clean(value: object) -> str:
    return _ILLEGAL_XML.sub("", str(value))


def _cell(col: int, row: int, value: str, style: int) -> str:
    text = escape(_clean(value)).replace("\n", "&#10;")
    return (
        f'<c r="{_col_letter(col)}{row}" s="{style}" t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is></c>'
    )


def _row_height(values: list[str], widths: list[float]) -> float:
    lines = 1
    for value, width in zip(values, widths):
        chars = max(int(width * 1.15), 8)
        parts = str(value).splitlines() or [""]
        used = 0
        for part in parts:
            used += max(1, (len(part) + chars - 1) // chars)
        lines = max(lines, used)
    return min(96.0, 18.0 + lines * 14.0)


def _sheet_name(name: str) -> str:
    cleaned = re.sub(r'[:\\/?*\[\]]', " ", name).strip() or "СУЗ"
    return cleaned[:31]


def write_xlsx(
    path: Path,
    headers: list[str],
    rows: list[list[str]],
    fills: list[str] | None = None,
    widths: list[float] | None = None,
    sheet_name: str = "СУЗ",
) -> None:
    fills = fills or [""] * len(rows)
    widths = widths or [14.0] * len(headers)
    sheet_name = _sheet_name(sheet_name)
    sheet_rows = []
    header_cells = "".join(_cell(i, 1, header, 1) for i, header in enumerate(headers, 1))
    sheet_rows.append(f'<row r="1" ht="24" customHeight="1">{header_cells}</row>')
    style_by_status = {
        "fail": 2,
        "needs_review": 3,
        "pass": 4,
        "not_evaluated": 5,
        "not_applicable": 6,
    }
    for r_i, row in enumerate(rows, 2):
        style = style_by_status.get(fills[r_i - 2], 7)
        height = _row_height([str(v) for v in row], widths)
        cells = "".join(_cell(c_i, r_i, str(value), style) for c_i, value in enumerate(row, 1))
        sheet_rows.append(f'<row r="{r_i}" ht="{height:.1f}" customHeight="1">{cells}</row>')
    last_col = _col_letter(len(headers))
    last_row = len(rows) + 1
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>'
        for i, width in enumerate(widths, 1)
    )
    # Порядок элементов листа задан схемой OOXML. Excel чинит файл, если printOptions стоит после pageSetup.
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>'
        f'<dimension ref="A1:{last_col}{last_row}"/>'
        '<sheetViews><sheetView workbookViewId="0" zoomScale="110">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>'
        "</sheetView></sheetViews>"
        '<sheetFormatPr defaultRowHeight="18"/>'
        f"<cols>{cols_xml}</cols><sheetData>"
        + "".join(sheet_rows)
        + "</sheetData>"
        f'<autoFilter ref="A1:{last_col}{last_row}"/>'
        '<printOptions horizontalCentered="1"/>'
        '<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.2" footer="0.2"/>'
        '<pageSetup orientation="landscape" paperSize="8" fitToWidth="1" fitToHeight="0"/>'
        "</worksheet>"
    )
    styles = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="3">
    <font><sz val="10"/><name val="Calibri"/><family val="2"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/><family val="2"/></font>
    <font><b/><sz val="10"/><name val="Calibri"/><family val="2"/></font>
  </fonts>
  <fills count="7">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF243447"/><bgColor rgb="FF243447"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF8D0D0"/><bgColor rgb="FFF8D0D0"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFE2B8"/><bgColor rgb="FFFFE2B8"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFD7EFD4"/><bgColor rgb="FFD7EFD4"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE6E8EB"/><bgColor rgb="FFE6E8EB"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFB7C0C8"/></left>
      <right style="thin"><color rgb="FFB7C0C8"/></right>
      <top style="thin"><color rgb="FFB7C0C8"/></top>
      <bottom style="thin"><color rgb="FFB7C0C8"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="8">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="center" horizontal="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="0" fillId="5" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="0" fillId="6" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
  </cellXfs>
  <cellStyles count="1">
    <cellStyle name="Normal" xfId="0" builtinId="0"/>
  </cellStyles>
</styleSheet>"""
    quoted = "'" + sheet_name.replace("'", "''") + "'"
    workbook = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <bookViews><workbookView/></bookViews>
  <sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets>
  <definedNames>
    <definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">{quoted}!$A$1:${last_col}${last_row}</definedName>
  </definedNames>
</workbook>"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
    workbook_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


def check_xlsx(path: Path) -> list[str]:
    """Проверить пакет СУЗ до открытия в Excel."""
    errors: list[str] = []
    required = {
        "[Content_Types].xml",
        "_rels/.rels",
        "xl/workbook.xml",
        "xl/_rels/workbook.xml.rels",
        "xl/styles.xml",
        "xl/worksheets/sheet1.xml",
    }
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        missing = sorted(required - names)
        if missing:
            errors.append("нет частей: " + ", ".join(missing))
            return errors
        styles = archive.read("xl/styles.xml").decode("utf-8")
        workbook = archive.read("xl/workbook.xml").decode("utf-8")
        sheet = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    if 'cellStyle name="Normal"' not in styles:
        errors.append("в styles.xml нет стиля Normal")
    if 'numFmtId="0"' not in styles:
        errors.append("в styles.xml нет полного описания стиля по умолчанию")
    if "_xlnm._FilterDatabase" not in workbook:
        errors.append("в workbook.xml нет имени автофильтра")
    order = ["<autoFilter", "<printOptions", "<pageMargins", "<pageSetup"]
    positions = [sheet.find(token) for token in order]
    if any(pos < 0 for pos in positions) or positions != sorted(positions):
        errors.append("нарушен порядок элементов листа OOXML")
    if 't="inlineStr"' in sheet and "<is><t" not in sheet:
        errors.append("ячейка inlineStr без текста")
    return errors
