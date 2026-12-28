"""Заполненные учебные документы марки АТХ.

Процессные условия заданы как учебный пример. Требования к прибору взяты
из справочных шаблонов. Изготовитель и модель — «Определяет поставщик».
Не является рабочей документацией текущего комплекта.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
CAT = ROOT / "knowledge" / "atx" / "catalogs"
BOOK = ROOT / "knowledge" / "atx" / "etalon" / "svp_book"
sys.path.insert(0, str(BOOK))
from sheets import CAB_AI as BOOK_AI  # noqa: E402
from sheets import CAB_DI as BOOK_DI  # noqa: E402
from sheets import SHEETS  # noqa: E402

FORMS = json.loads((CAT / "questionnaire_forms.json").read_text(encoding="utf-8"))
TYPES = json.loads((CAT / "questionnaire_types.json").read_text(encoding="utf-8"))["types"]
CABLE_MATS = json.loads((CAT / "cable_materials.json").read_text(encoding="utf-8"))["items"]
WIRE = json.loads((CAT / "wire_materials.json").read_text(encoding="utf-8"))
CONNECTIONS = json.loads((CAT / "connections.json").read_text(encoding="utf-8"))

BANNER = (
    "УЧЕБНЫЙ ПРИМЕР. Значения процесса заданы для примера. "
    "Требования к прибору взяты из справочных шаблонов. "
    "Изготовитель и модель не назначались. Не является рабочей документацией."
)
SUPPLIER = "Определяет поставщик"
CAB_AI = "13,9 мм (ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0)"
CAB_DI = "15,2 мм (ИнСил-ОЭз-нг(А)-FRLS 3x2x1,0)"
CAB_AT = "12,1 мм (ИнСил-ОЭз-нг(А)-FRLS 5x1,5)"

MEDIA = {
    "diesel": dict(medium="Дизельное топливо", phase="Жидкость", temp="+20 / +40 °C",
                   press_tank="0,03 / 0,10 МПа", press_pump="0,35 / 0,60 МПа",
                   density="840 кг/м3", viscosity="4 сП", special="Горючая жидкость",
                   scale_tank="0...0,6", scale_pump="0...1,0"),
    "oil": dict(medium="Масло затворное", phase="Жидкость", temp="+45 / +70 °C",
                press_tank="0,25 / 0,40 МПа", press_pump="0,25 / 0,40 МПа",
                density="880 кг/м3", viscosity="32 сП", special="—",
                scale_tank="0...0,6", scale_pump="0...0,6"),
    "kero": dict(medium="Керосин", phase="Жидкость", temp="+15 / +35 °C",
                 press_tank="0,02 / 0,08 МПа", press_pump="0,30 / 0,50 МПа",
                 density="800 кг/м3", viscosity="1,5 сП", special="Горючая жидкость",
                 scale_tank="0...0,6", scale_pump="0...1,0"),
    "storm": dict(medium="Промливневые стоки", phase="Жидкость", temp="+10 / +30 °C",
                  press_tank="атмосферное / 0,05 МПа", press_pump="0,10 / 0,20 МПа",
                  density="1000 кг/м3", viscosity="1 сП", special="Возможны механические примеси",
                  scale_tank="0...0,6", scale_pump="0...0,6"),
    "vapors": dict(medium="Пары дизельного топлива", phase="Газ", temp="+20 / +40 °C",
                   press_tank="атмосферное", press_pump="атмосферное",
                   density="—", viscosity="—", special="Взрывоопасная зона",
                   scale_tank="0...100 % НКПР", scale_pump="0...100 % НКПР"),
}

KIND_FILE = {
    "PT": "давление", "LT": "уровень", "LS": "сигнализатор", "AT": "газоанализ",
    "TE": "термопреобразователь", "TT": "преобразователь_температуры",
    "PG": "манометр", "TG": "термометр", "FT": "расход", "XV": "клапан",
}


def set_run_font(run, size=11, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold


def add_p(doc, text, size=11, bold=False, center=False):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_run_font(run, size, bold)
    p.paragraph_format.space_after = Pt(4)
    return p


def shade_header(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "D9D9D9")
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(header)
        set_run_font(run, 9, True)
        shade_header(cell)
    for r, row in enumerate(rows, 1):
        for c, value in enumerate(row):
            cell = table.rows[r].cells[c]
            cell.text = ""
            run = cell.paragraphs[0].add_run("" if value is None else str(value))
            set_run_font(run, 9)
    doc.add_paragraph()
    return table


def new_doc(title, designation):
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(1.5)
        section.right_margin = Cm(1.5)
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
    add_p(doc, "Учебный объект", 12, True, True)
    add_p(doc, designation, 12, True, True)
    add_p(doc, title, 14, True, True)
    add_p(doc, BANNER, 10, True)
    return doc


def save(doc, out_dir: Path, name: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    doc.save(path)
    return path


def form_slots(kind: str, needle: str):
    type_key = "AT_DVK" if kind == "AT" else ("UV" if kind == "XV" else kind)
    for item in TYPES.get(type_key, {}).get("templates") or []:
        name = item.get("name") or ""
        if needle in name:
            slots = [{"par": s.get("par"), "default": s.get("default")} for s in item.get("slots") or []]
            return name, slots
    for item in FORMS["forms"].get(kind) or []:
        name = item.get("name") or ""
        if needle in name:
            return name, item.get("slots") or []
    raise KeyError(f"{kind}: {needle}")


def pick_connection(substr: str) -> str:
    for rec in CONNECTIONS.get("pairs") or []:
        inst = rec.get("instrument") or ""
        proc = rec.get("process") or ""
        if substr.lower() in inst.lower():
            return f"{inst}; процесс: {proc}" if proc else inst
    return substr


def process_for(place: str, param: str, pack: str) -> dict:
    text = (place or "").lower()
    if param == "Загазованность" or any(x in text for x in ("обвалован", "эстакад", "пост", "площадк", "насосн")):
        key, pump = "vapors", False
    elif "затворн" in text:
        key, pump = "oil", False
    elif pack == "local" and any(x in text for x in ("б-4", "б-5")):
        key, pump = "kero", False
    elif pack == "local" and "б-1" in text:
        key, pump = "oil", False
    elif "сток" in text or (pack == "local" and "е-3" in text):
        key, pump = "storm", False
    elif "гидрозатвор" in text:
        key, pump = ("oil" if pack == "local" else "diesel"), False
    elif "насос" in text:
        key, pump = "diesel", True
    else:
        key, pump = "diesel", False
    media = dict(MEDIA[key])
    media["press"] = media["press_pump"] if pump else media["press_tank"]
    media["scale"] = media["scale_pump"] if pump else media["scale_tank"]
    if any(x in text for x in ("ёмкост", "емкост", "резервуар", "бачок", "гидрозатвор")):
        media.update(vessel="Атмосферный аппарат", pipe="штуцер DN 50", material="09Г2С", nozzle="Сбоку / сверху")
    elif "затворн" in text:
        media.update(vessel="Трубопровод", pipe="32х3 / DN 25", material="12Х18Н10Т", nozzle="—")
    elif "насос" in text or "линия" in text:
        media.update(vessel="Трубопровод", pipe="57х3,5 / DN 50", material="09Г2С", nozzle="—")
    else:
        media.update(vessel="Открытая площадка", pipe="—", material="—", nozzle="—")
    return media


def override_slots(kind: str, slots: list, rec: dict) -> list:
    media = rec["media"]
    if kind == "TT":
        return [
            ("Производитель и модель", SUPPLIER),
            ("Маркировка взрывозащиты", "1Ex ia IIC T4 Gb"),
            ("Входной сигнал", f"Pt100 от {rec['pair']}"),
            ("Выходной сигнал", "4-20 мА +HART"),
            ("Схема подключения", "2-х проводная (+, -); вход сенсора 1, 2, 3"),
            ("Шкала прибора", "-50...+150 °C"),
            ("Погрешность измерения", "± 0,2 %"),
            ("Местный индикатор (жк-экран)", "Да"),
            ("Способ монтажа", "Кронштейн для крепления на плоскую поверхность"),
            ("Количество кабельных вводов", "2 шт."),
            ("Диаметр кабеля, мм", CAB_AI),
            ("Степень защиты оболочки (IP)", "IP68"),
            ("Место размещения КИП", "На открытой площадке"),
        ]
    out = []
    for slot in slots:
        par = slot.get("par") or ""
        val = slot.get("default") or ""
        low = par.lower()
        if "производитель" in low:
            val = SUPPLIER
        elif "шкала" in low and kind in {"PT", "PG"}:
            val = media["scale"]
        elif "шкала термометра" in low:
            val = "0...+100" if "Дизель" in media["medium"] else "0...+150"
        elif par.startswith("Шкала прибора") and kind in {"TE", "TT"}:
            val = "-50...+150"
        elif "тип чувствительного" in low or "нсх" in low:
            val = "Термопреобразователь сопротивления (ТСП): Pt100"
        elif "выходной сигнал сенсора" in low:
            val = "Pt100, 3-проводная схема"
        elif "схема подключения" in low and kind == "LS":
            val = "4-х проводная"
        elif "схема подключения" in low and kind == "AT":
            val = "3-х проводная (+, S, -)"
        elif "схема подключения" in low and kind == "TE":
            val = "3-х проводная"
        elif "диаметр" in low and "кабел" in low:
            val = CAB_DI if kind == "LS" else (CAB_AT if kind == "AT" else CAB_AI)
        elif "измеряемый компонент №1" in low:
            val = "Пары дизельного топлива / 20 / 50 / % от НКПР"
        elif "присоединение к технологическому" in low and kind == "PG":
            val = pick_connection("М20")
        elif "длина сенсора" in low and kind == "LS":
            val = "200"
        elif "длина погружаемой" in low and kind in {"TE", "TG"}:
            val = "160" if "32х3" in media.get("pipe", "") else "200"
        elif not val or val in {"-", "0"}:
            val = "—"
        out.append((par, val))
    return out


def process_rows(rec: dict) -> list:
    media = rec["media"]
    if rec["kind"] == "AT":
        return [
            ("Измеряемая концентрация", "ДВК"),
            ("Среда", media["medium"]),
            ("Давление раб./расч.", "атмосферное"),
            ("Место установки", rec["place"]),
            ("Система управления", rec["subsys"]),
        ]
    return [
        ("Агрегатное состояние", media["phase"]),
        ("Среда", media["medium"]),
        ("Особые условия", media["special"]),
        ("Температура раб./расч.", media["temp"]),
        ("Давление раб./расч.", media["press"]),
        ("Плотность среды", media["density"]),
        ("Вязкость среды", media["viscosity"]),
        ("Место установки / отбора", rec["place"]),
        ("Система управления", rec["subsys"] or "по месту"),
        ("Параметр", rec["param"]),
    ]


def vessel_rows(rec: dict) -> list:
    if rec["kind"] == "AT":
        return []
    media = rec["media"]
    return [
        ("Тип ёмкости / трубопровода", media["vessel"]),
        ("Размер трубопровода (ДнхS) / Ду, мм", media["pipe"]),
        ("Материал ёмкости (трубопровода)", media["material"]),
        ("Расположение штуцера", media["nozzle"]),
    ]


def attach_form(rec: dict):
    kind = rec["kind"]
    if kind == "PT":
        rec["form"], rec["slots"] = form_slots("PT", "2х-вентильным")
    elif kind == "LT":
        rec["form"], rec["slots"] = form_slots("LT", "буйковый без выносной")
    elif kind == "LS":
        rec["form"], rec["slots"] = form_slots("LS", "без вторичного")
    elif kind == "AT":
        rec["form"], rec["slots"] = form_slots("AT_DVK", "ДВК")
    elif kind == "TE":
        rec["form"], rec["slots"] = form_slots("TE", "без преобразователя")
    elif kind == "PG":
        rec["form"], rec["slots"] = form_slots("PG", "отборным устройством")
    elif kind == "TG":
        rec["form"], rec["slots"] = form_slots("TG", "биметаллический")
    elif kind == "FT":
        rec["form"], rec["slots"] = form_slots("FT", "вихревой")
    elif kind == "XV":
        rec["form"], rec["slots"] = form_slots("XV", "отсекатель")
    else:
        rec["form"], rec["slots"] = "Требования к преобразователю", []
    rec["media"] = process_for(rec["place"], rec["param"], rec["pack"])
    return rec


def svp_records():
    recs = []
    seen = set()
    for sheet in SHEETS:
        for device in sheet["devices"]:
            tag = device["tag"]
            if tag in seen:
                continue
            seen.add(tag)
            kind = "".join(ch for ch in tag if ch.isalpha())
            recs.append(attach_form({
                "tag": tag, "kind": kind, "param": device["param"] if kind != "TT" else "Температура, преобразователь",
                "place": device["place"] if kind != "TT" else f"у TE{tag[2:]}",
                "subsys": sheet["subsys"], "pack": "svp",
                "pair": f"TE{tag[2:]}" if kind == "TT" else "",
            }))
    return recs


def local_sheets():
    def gas(tag, place):
        return dict(tag=tag, param="Загазованность", place=place, route="jb", cab=BOOK_AI, length=15)

    def ai(tag, param, place, route="jb"):
        return dict(tag=tag, param=param, place=place, route=route, cab=BOOK_AI, length=250 if route == "direct" else 15)

    def di(tag, param, place, route="jb"):
        return dict(tag=tag, param=param, place=place, route=route, cab=BOOK_DI, length=250 if route == "direct" else 15)

    def te(tag, place, to):
        return dict(tag=tag, param="Температура", place=place, route="local", to=to, cab=BOOK_AI, length=3)

    def tt(tag, place):
        return dict(tag=tag, param="Температура", place=place, route="jb", cab=BOOK_AI, length=15)

    return [
        dict(id="GAS", title="Закрытая насосная. Загазованность", subsys="ПАЗ", jb="JBAI201",
             devices=[gas("AT1", "Закрытая насосная, у насосов Н-1/Н-2"), gas("AT2", "Закрытая насосная, у насосов Н-1/Н-2")]),
        dict(id="LS_ESD", title="Насосы. Сигнализаторы залива", subsys="ПАЗ", jb="JBD201",
             devices=[di("LS1", "Залив насоса", "Насос Н-1, линия 1"),
                      di("LS2", "Залив насоса", "Насос Н-2, линия 1"),
                      di("LS3", "Залив насоса", "Насос Н-3, линия 1")]),
        dict(id="TANK_ESD", title="Бачки масла. Уровень ПАЗ", subsys="ПАЗ", jb="JBD202",
             devices=[di("LS4", "Уровень", "Бачок Б-1"), di("LS12", "Уровень", "Бачок Б-1"), di("LS14", "Уровень", "Бачок Б-1")]),
        dict(id="PT", title="Бачки. Давление", subsys="РСУ", jb="JBAI202",
             devices=[ai("PT2", "Давление", "Бачок Б-1"), ai("PT3", "Давление", "Бачок Б-1"), ai("PT4", "Давление", "Бачок Б-1")]),
        dict(id="TT", title="Насосы. Температура затворной жидкости", subsys="РСУ", jb="JBAI203",
             devices=[te("TE1", "Насос Н-1, обратная линия затворной жидкости", "TT1"), tt("TT1", "Насос Н-1, у TE1"),
                      te("TE2", "Насос Н-2, обратная линия затворной жидкости", "TT2"), tt("TT2", "Насос Н-2, у TE2"),
                      te("TE3", "Насос Н-3, обратная линия затворной жидкости", "TT3"), tt("TT3", "Насос Н-3, у TE3")]),
        dict(id="LS_DCS", title="Бачки масла. Уровень РСУ", subsys="РСУ", jb="JBD203",
             devices=[di("LS11", "Уровень", "Бачок Б-1"), di("LS13", "Уровень", "Бачок Б-1"), di("LS15", "Уровень", "Бачок Б-1")]),
        dict(id="ARM_GAS", title="Пост арматуры. Загазованность", subsys="ПАЗ", jb="JBAI204",
             devices=[gas("AT3", "Пост арматуры"), gas("AT4", "Пост арматуры")]),
        dict(id="PARK", title="Парк резервуаров. Загазованность", subsys="ПАЗ", jb="JBAI205",
             devices=[gas(f"AT{n}", "Обвалование парка резервуаров") for n in range(5, 16)]),
        dict(id="R1", title="Резервуар Р-1. Верхний уровень", subsys="ПАЗ", jb="JBD204",
             devices=[di("LS18", "Уровень", "Резервуар Р-1, HH"), di("LS19", "Уровень", "Резервуар Р-1, HH")]),
        dict(id="R2", title="Резервуар Р-2. Верхний уровень", subsys="ПАЗ", jb="JBD205",
             devices=[di("LS20", "Уровень", "Резервуар Р-2, HH"), di("LS21", "Уровень", "Резервуар Р-2, HH")]),
        dict(id="R3", title="Резервуар Р-3. Верхний уровень", subsys="ПАЗ", jb="JBD206",
             devices=[di("LS22", "Уровень", "Резервуар Р-3, HH"), di("LS23", "Уровень", "Резервуар Р-3, HH")]),
        dict(id="E1", title="Ёмкость Е-1. ПАЗ", subsys="ПАЗ", jb="JBAI206",
             devices=[ai("LT8", "Уровень", "Ёмкость Е-1"), gas("AT16", "Площадка у ёмкости Е-1"),
                      di("LS17", "Уровень", "Бачок Б-4", route="direct")]),
        dict(id="E1D", title="Ёмкость Е-1 / насос Н-4. РСУ", subsys="РСУ", jb="JBAI207",
             devices=[te("TE4", "Насос Н-4, обратная линия затворной жидкости", "TT4"), tt("TT4", "Насос Н-4, у TE4"),
                      ai("PT1", "Давление", "Бачок Б-4"), di("LS16", "Уровень", "Бачок Б-4", route="direct")]),
        dict(id="E2", title="Ёмкость Е-2. ПАЗ", subsys="ПАЗ", jb="JBAI208",
             devices=[ai("LT9", "Уровень", "Ёмкость Е-2"), gas("AT20", "Площадка у ёмкости Е-2"),
                      di("LS25", "Уровень", "Бачок Б-5", route="direct")]),
        dict(id="E2D", title="Ёмкость Е-2 / насос Н-5. РСУ", subsys="РСУ", jb="JBAI209",
             devices=[te("TE5", "Насос Н-5, обратная линия затворной жидкости", "TT5"), tt("TT5", "Насос Н-5, у TE5"),
                      ai("PT5", "Давление", "Бачок Б-5"), di("LS24", "Уровень", "Бачок Б-5", route="direct")]),
        dict(id="SEAL", title="Гидрозатвор ГЗ-1", subsys="РСУ", jb="JBAI210",
             devices=[ai("LT10", "Уровень", "Гидрозатвор ГЗ-1"), di("LS26", "Уровень", "Гидрозатвор ГЗ-1", route="direct")]),
        dict(id="E3", title="Ёмкость Е-3. Уровень", subsys="РСУ", jb="",
             devices=[ai("LT5", "Уровень", "Ёмкость Е-3", route="direct")]),
        dict(id="RACK", title="Эстакада путей. Загазованность", subsys="ПАЗ", jb="JBAI211",
             devices=[gas("AT17", "Эстакада путей, запад"), gas("AT18", "Эстакада путей, центр"), gas("AT19", "Эстакада путей, восток")]),
        dict(id="LOAD", title="Эстакада налива. Загазованность", subsys="ПАЗ", jb="JBAI212",
             devices=[gas("AT21", "Пост налива 2"), gas("AT22", "Пост налива 1")]),
        dict(id="FLOW", title="Насос Н-1. Расход и отсечка", subsys="ПАЗ", jb="JBAI213",
             devices=[ai("FT1", "Расход", "Насос Н-1, линия нагнетания"),
                      di("XV1", "Отсечка", "Резервуар Р-1, линия выдачи")]),
    ]


def local_records():
    recs = []
    local_only = [
        ("PG1", "PG", "Давление", "Гидрозатвор ГЗ-1", ""),
        ("TG1", "TG", "Температура", "Гидрозатвор ГЗ-1", ""),
        ("PG2", "PG", "Давление", "Насос Н-1, линия 2", ""),
        ("PG4", "PG", "Давление", "Насос Н-2, линия 2", ""),
        ("PG6", "PG", "Давление", "Насос Н-3, линия 2", ""),
        ("PG3", "PG", "Давление", "Бачок Б-1", ""),
        ("PG5", "PG", "Давление", "Бачок Б-1", ""),
        ("PG7", "PG", "Давление", "Бачок Б-1", ""),
        ("PG8", "PG", "Давление", "Бачок Б-4", ""),
        ("PG9", "PG", "Давление", "Ёмкость Е-1", ""),
        ("PG10", "PG", "Давление", "Ёмкость Е-2", ""),
        ("PG11", "PG", "Давление", "Бачок Б-5", ""),
    ]
    for tag, kind, param, place, subsys in local_only:
        recs.append(attach_form({"tag": tag, "kind": kind, "param": param, "place": place, "subsys": subsys, "pack": "local", "pair": ""}))
    seen = {r["tag"] for r in recs}
    for sheet in local_sheets():
        for device in sheet["devices"]:
            tag = device["tag"]
            if tag in seen:
                continue
            seen.add(tag)
            kind = "".join(ch for ch in tag if ch.isalpha())
            recs.append(attach_form({
                "tag": tag, "kind": kind,
                "param": "Температура, преобразователь" if kind == "TT" else device["param"],
                "place": device["place"] if kind != "TT" else f"у TE{tag[2:]}",
                "subsys": sheet["subsys"], "pack": "local",
                "pair": f"TE{tag[2:]}" if kind == "TT" else "",
            }))
    return recs


def questionnaires_for(pack: str):
    if pack == "svp":
        return [
            ("3", "PT", "Опросный лист для заказа датчиков давления"),
            ("4", "LT", "Опросный лист для заказа датчиков уровня"),
            ("5", "LS", "Опросный лист для заказа сигнализаторов уровня"),
            ("6", "AT", "Опросный лист для заказа газоанализаторов"),
            ("7", "TE", "Опросный лист для заказа термопреобразователей"),
            ("8", "TT", "Опросный лист для заказа преобразователей температуры"),
            ("9", "JB", "Опросный лист для заказа коробок соединительных"),
        ]
    return [
        ("1", "PG", "Опросный лист для заказа манометров по месту"),
        ("2", "TG", "Опросный лист для заказа термометров по месту"),
        ("3", "PT", "Опросный лист для заказа датчиков давления"),
        ("4", "LT", "Опросный лист для заказа датчиков уровня"),
        ("5", "LS", "Опросный лист для заказа сигнализаторов уровня"),
        ("6", "AT", "Опросный лист для заказа газоанализаторов"),
        ("7", "TE", "Опросный лист для заказа термопреобразователей"),
        ("8", "TT", "Опросный лист для заказа преобразователей температуры"),
        ("9", "FT", "Опросный лист для заказа расходомера"),
        ("10", "XV", "Опросный лист для заказа клапана отсекателя"),
        ("11", "JB", "Опросный лист для заказа коробок соединительных"),
    ]


def build_questionnaire(out_dir, designation, title, recs, kind):
    doc = new_doc(title, designation)
    add_p(doc, "Перечень позиций: " + ", ".join(r["tag"] for r in recs) + f" ({len(recs)} шт.).", 11)
    add_table(doc, ["Позиция", "Кол.", "Параметр", "Место установки", "Среда", "Контур"],
              [(r["tag"], "1", r["param"], r["place"], r["media"]["medium"], r["subsys"] or "по месту") for r in recs])
    for rec in recs:
        add_p(doc, f"{rec['tag']} (1 шт.)", 12, True)
        add_p(doc, "Технологические параметры", 11, True)
        add_table(doc, ["Требование", "Значение"], process_rows(rec))
        vrows = vessel_rows(rec)
        if vrows:
            add_p(doc, "Характеристики трубопровода / ёмкости", 11, True)
            add_table(doc, ["Требование", "Значение"], vrows)
        add_p(doc, rec.get("form") or "Требования к прибору", 11, True)
        add_table(doc, ["Требование", "Значение"], override_slots(kind, rec.get("slots") or [], rec))
    return save(doc, out_dir, f"{designation}_{KIND_FILE[kind]}.docx")


def jb_table(sheet):
    tags = [d["tag"] for d in sheet["devices"] if d.get("route") == "jb"]
    n = max(len(tags), 1)
    return [
        ("Позиция (количество)", f"{sheet['jb']} (1 шт.)"),
        ("Производитель и модель", SUPPLIER),
        ("Материал корпуса", "Алюминиевый сплав"),
        ("Габаритные размеры", "Определяет поставщик по числу вводов"),
        ("Маркировка взрывозащиты", "1Ex e IIC T5 Gb"),
        ("Входящие приборы", ", ".join(tags)),
        ("Контур", sheet["subsys"]),
        ("Сторона «B» (справа), вводы", str(n)),
        ("Сторона «C» (снизу), вводы", "1 (магистраль)"),
        ("Сторона «A» / «D»", "заглушки / резерв"),
        ("Тип ввода", "взрывозащищённый кабельный ввод"),
        ("Наружный диаметр кабеля", CAB_DI if any(t.startswith("LS") for t in tags) else CAB_AI),
        ("Количество клемм", "20" if n > 6 else "12"),
        ("Цвет клемм", "Синий (для искробезопасных цепей Exi)"),
        ("Тип клемм", "проходные, на DIN-рейке"),
        ("Штырь защитного заземления", "внешний и внутренний"),
        ("Дренажный клапан", "Да"),
        ("Кронштейны", "для установки на вертикальную поверхность"),
        ("Шина PE / FE", "Да"),
        ("DIN-рейка", "по ГОСТ Р МЭК 60715"),
    ]


def build_jb(out_dir, designation, sheets):
    doc = new_doc("Опросный лист для заказа коробок соединительных", designation)
    boxes = [s for s in sheets if s.get("jb")]
    add_p(doc, "Перечень позиций: " + ", ".join(s["jb"] for s in boxes) + f" ({len(boxes)} шт.).", 11)
    add_table(doc, ["Позиция", "Контур", "Лист", "Входящие приборы", "Приборов"],
              [(s["jb"], s["subsys"], s["title"],
                ", ".join(d["tag"] for d in s["devices"] if d.get("route") == "jb"),
                str(sum(1 for d in s["devices"] if d.get("route") == "jb"))) for s in boxes])
    for sheet in boxes:
        add_p(doc, f"{sheet['jb']} (1 шт.)", 12, True)
        add_p(doc, "Общие требования", 11, True)
        add_table(doc, ["Требование", "Значение"], jb_table(sheet))
    return save(doc, out_dir, f"{designation}_коробка.docx")


def collect_cables(sheets):
    cables = []
    for sheet in sheets:
        for device in sheet["devices"]:
            dest = device.get("to") if device.get("route") == "local" else (sheet.get("jb") if device.get("route") == "jb" else "аппаратная")
            cab = device.get("cab")
            mark = cab.get("mark") if isinstance(cab, dict) else (cab or "")
            if not mark:
                mark = BOOK_DI["mark"] if str(device["tag"]).startswith("LS") else BOOK_AI["mark"]
            length = device.get("length") or (3 if device.get("route") == "local" else (250 if device.get("route") == "direct" else 15))
            cables.append((f"C-{device['tag']}", sheet["title"], device["tag"], dest or "аппаратная", mark, str(length), "учебная длина"))
        if sheet.get("jb"):
            cables.append((f"C-{sheet['jb']}", sheet["title"], sheet["jb"], "аппаратная", "ИнСил-ОЭз-нг(А)-FRLS 10x2x1,0", "250", "учебная длина магистрали"))
    return cables


def cable_mat_for(mark: str):
    text = mark.replace("х", "x")
    if "10x2" in text or "8x2" in text:
        section = "8х2х1,0"
    elif "3x2" in text or "4x2" in text:
        section = "4х2х1,0"
    elif "2x2" in text:
        section = "2х2х1,0"
    else:
        section = "4х1,0"
    for item in CABLE_MATS:
        if item["cable_section"] == section:
            return item
    return CABLE_MATS[0]


def build_rest(out_dir, code, recs, sheets, qlist):
    files = []
    doc = new_doc("Ведомость документов комплекта", f"{code}.ведомость")
    rows = [
        ("1", f"{code}.ведомость", "Ведомость документов", "учебный пример"),
        ("2", f"{code}.перечень", "Перечень опросных листов", "учебный пример"),
        ("3", f"{code}.места", "Спецификация приборов и мест установки", "учебный пример"),
        ("4", f"{code}.спецификация", "Спецификация оборудования, изделий и материалов", "учебный пример"),
        ("5", f"{code}.журнал", "Кабельный журнал", "учебные длины"),
        ("6", f"{code}.указания", "Общие указания", "учебный пример"),
    ]
    for i, (num, kind, title) in enumerate(qlist, 7):
        rows.append((str(i), f"{code}.{num}", title, "учебный пример"))
    add_table(doc, ["№", "Обозначение", "Наименование", "Примечание"], rows)
    files.append(save(doc, out_dir, f"{code}.ведомость.docx"))

    doc = new_doc("Перечень опросных листов", f"{code}.перечень")
    listing = []
    by_kind = defaultdict(list)
    for rec in recs:
        by_kind[rec["kind"]].append(rec["tag"])
    boxes = [s["jb"] for s in sheets if s.get("jb")]
    for num, kind, title in qlist:
        tags = boxes if kind == "JB" else by_kind[kind]
        listing.append((f"{code}.{num}", title, ", ".join(tags)))
    add_table(doc, ["Обозначение", "Наименование", "Позиции"], listing)
    files.append(save(doc, out_dir, f"{code}.перечень.docx"))

    doc = new_doc("Спецификация мест установки", f"{code}.места")
    smo = [(r["tag"], r["param"], r["subsys"] or "по месту", r["place"], r["media"]["medium"], "1",
            "по месту" if r["kind"] in {"PG", "TG"} else "схема внешних") for r in recs]
    for sheet in sheets:
        if sheet.get("jb"):
            smo.append((sheet["jb"], "Коробка соединительная", sheet["subsys"], sheet["title"], "—", "1", "схема внешних"))
    add_table(doc, ["Позиция", "Параметр", "Контур", "Место установки", "Среда", "Кол.", "Где показан"], smo)
    files.append(save(doc, out_dir, f"{code}.места.docx"))

    cables = collect_cables(sheets)
    doc = new_doc("Кабельный журнал", f"{code}.журнал")
    add_table(doc, ["Кабель", "Лист", "Откуда", "Куда", "Марка", "Длина, м", "Основание длины"], cables)
    files.append(save(doc, out_dir, f"{code}.журнал.docx"))

    doc = new_doc("Спецификация оборудования, изделий и материалов", f"{code}.спецификация")
    so = []
    groups = defaultdict(list)
    for rec in recs:
        groups[rec.get("form") or rec["param"]].append(rec["tag"])
    for name, tags in groups.items():
        so.append(("", f"{name}. {SUPPLIER}", "", "шт.", str(len(tags)), ", ".join(tags)))
    so.append(("", "Коробка соединительная взрывозащищённая. " + SUPPLIER, "", "шт.", str(len(boxes)), ", ".join(boxes)))
    mark_len = defaultdict(int)
    hose_len = defaultdict(int)
    for _cab, _sheet, _src, _dst, mark, length, _note in cables:
        mark_len[mark] += int(length)
        mat = cable_mat_for(mark)
        hose_len[mat["hose"]] += int(length)
    for mark, qty in sorted(mark_len.items()):
        so.append(("", mark, "справочник кабелей", "м", str(qty), "сумма учебных длин"))
    for hose, qty in sorted(hose_len.items()):
        so.append(("", hose, "материалы кабеля", "м", str(qty), "по сечению кабеля"))
    pipe_len = defaultdict(int)
    for mark, qty in mark_len.items():
        mat = cable_mat_for(mark)
        pipe_len[mat["pipe"]] += qty
        so.append(("", f"{mat['fitting']}, {mat['fitting_qty']} на кабель", mat["cable_section"], "шт.", str(max(qty // 15, 1) * 2), "типовая связка"))
    for pipe, qty in sorted(pipe_len.items()):
        so.append(("", pipe, "материалы кабеля", "м", str(max(qty // 10, 1)), "участки защиты"))
    n_end = sum(mark_len.values())  # not used as cores
    cores = 0
    for mark, qty in mark_len.items():
        cores += 4 * (qty > 0)
    n_cables = len(cables)
    for item in WIRE.get("ending_and_marking") or []:
        unit = item.get("unit") or "шт."
        qty = n_cables if "кабел" in item.get("role", "") else n_cables * 4
        so.append(("", f"{item['name']} {item.get('code', '')}".strip(), item.get("role", ""), unit, str(qty), "оконцевание и маркировка"))
    for item in WIRE.get("grounding") or []:
        unit = item.get("unit") or "шт."
        qty = str(len(recs) + len(boxes)) if unit.startswith("шт") else "50"
        so.append(("", item["name"], item.get("role", ""), unit, qty, "заземление"))
    add_table(doc, ["Поз.", "Наименование", "Основание", "Ед.", "Кол.", "Примечание"], so)
    files.append(save(doc, out_dir, f"{code}.спецификация.docx"))

    doc = new_doc("Общие указания", f"{code}.указания")
    notes = [
        "Комплект собран как учебный пример по составу схем внешних и справочным шаблонам опросных листов.",
        "Технологические параметры заданы согласованно с местом установки и средой учебного объекта.",
        "Изготовитель и модель приборов: определяет поставщик. Маркировка взрывозащиты и шкалы взяты из справочных шаблонов как типовые значения примера.",
        "Длины кабелей учебные: 15 м до коробки, 250 м до аппаратной, 3 м от термопреобразователя к преобразователю.",
        "Марка кабеля, рукав, труба, фитинг и ввод взяты из справочников кабелей и материалов кабеля.",
        "В перечень включены оконцевание и маркировка жил и кабелей, заземлители приборов и коробок и стальная полоса заземления.",
        "Если в задании текущего комплекта другие значения, брать задание, а не этот пример.",
    ]
    for i, text in enumerate(notes, 1):
        add_p(doc, f"{i}. {text}", 11)
    files.append(save(doc, out_dir, f"{code}.указания.docx"))
    return files


def build_pack(pack: str, out_dir: Path):
    if pack == "svp":
        code = "XXXX-XX-АТХ2"
        recs = svp_records()
        sheets = SHEETS
    else:
        code = "XXXX-YY-АТХ2"
        recs = local_records()
        sheets = local_sheets()
    qlist = questionnaires_for(pack)
    written = []
    by_kind = defaultdict(list)
    for rec in recs:
        by_kind[rec["kind"]].append(rec)
    for num, kind, title in qlist:
        designation = f"{code}.{num}"
        if kind == "JB":
            written.append(build_jb(out_dir, designation, sheets))
        else:
            written.append(build_questionnaire(out_dir, designation, title, by_kind[kind], kind))
    written.extend(build_rest(out_dir, code, recs, sheets, qlist))
    payload = {
        "pack": pack,
        "code": code,
        "positions": [{k: rec[k] for k in ("tag", "kind", "param", "place", "subsys")} | {"medium": rec["media"]["medium"]} for rec in recs],
        "files": [p.name for p in written],
    }
    (out_dir / "source.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", choices=("svp", "local", "all"), default="all")
    parser.add_argument("--out-root", default=str(ROOT / "examples" / "atx-docs"))
    args = parser.parse_args()
    root = Path(args.out_root)
    packs = ("svp", "local") if args.pack == "all" else (args.pack,)
    for pack in packs:
        folder = root / ("filled-svp" if pack == "svp" else "filled-local")
        written = build_pack(pack, folder)
        print(pack, len(written), folder)


if __name__ == "__main__":
    main()
