"""Черновики документов марки АТХ по составу учебной книги схем внешних.

Заполняются только поля, которые есть в составе листов. Модель, Ex, изготовитель
и паспортные пределы не подставляются. Выход пишется в runtime/.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from collections import defaultdict
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
BOOK = ROOT / "knowledge" / "atx" / "etalon" / "svp_book"
sys.path.insert(0, str(BOOK))
from sheets import SHEETS  # noqa: E402

CODE = "XXXX-XX-АТХ2"
UNKNOWN = "не задано в исходных данных"
DRAFT = (
    "ЧЕРНОВИК. Не является рабочей документацией, прошедшей проверку. "
    "Паспортные значения, Ex и модели не назначались."
)


def src_rows():
    rows = []
    seen = set()
    for sheet in SHEETS:
        for device in sheet["devices"]:
            tag = device["tag"]
            if tag in seen:
                continue
            seen.add(tag)
            rows.append(
                (
                    tag,
                    device["param"],
                    sheet["subsys"],
                    device["place"],
                    "",
                    UNKNOWN,
                    UNKNOWN,
                    "СВП",
                )
            )
    return rows


SRC = src_rows()
BY_TAG = {row[0]: row for row in SRC}

OL = [
    ("ОЛ3", "PT", "Опросный лист для заказа датчиков давления", [t for t, *_ in SRC if t.startswith("PT")]),
    ("ОЛ4", "LT", "Опросный лист для заказа датчиков уровня", [t for t, *_ in SRC if t.startswith("LT")]),
    ("ОЛ5", "LS", "Опросный лист для заказа сигнализаторов уровня", [t for t, *_ in SRC if t.startswith("LS")]),
    ("ОЛ6", "AT", "Опросный лист для заказа газоанализаторов", [t for t, *_ in SRC if t.startswith("AT")]),
    ("ОЛ7", "TE", "Опросный лист для заказа термопреобразователей", [t for t, *_ in SRC if t.startswith("TE")]),
    ("ОЛ8", "TT", "Опросный лист для заказа преобразователей температуры", [t for t, *_ in SRC if t.startswith("TT")]),
    ("ОЛ9", "JB", "Опросный лист для заказа коробок соединительных", [s["jb"] for s in SHEETS if s["jb"]]),
]


def load_sheet(sheet_id: str):
    os.environ["SVP_SHEET"] = sheet_id
    spec = importlib.util.spec_from_file_location("doc_" + sheet_id, BOOK / "gen_svp.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    from docx.oxml import OxmlElement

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
    add_p(doc, DRAFT, 10, True)
    add_p(doc, "Источник позиций: состав схем внешних учебной книги.", 10)
    return doc


def save(doc, out_dir: Path, name: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    doc.save(path)
    return path


def build_ol_devices(out_dir, code, title, tags, kind):
    doc = new_doc(title, f"{CODE}.{code}")
    add_p(doc, "Перечень позиций: " + ", ".join(tags) + f" ({len(tags)} шт.).", 11)
    fields = [
        "Позиция", "Количество", "Параметр", "Подсистема АСУ ТП", "Место установки",
        "DN / отметка", "Среда", "Агрегатное состояние", "Температура раб./расч.",
        "Давление раб./расч.", "Система управления", "Изготовитель", "Модель",
        "Маркировка взрывозащиты", "Выходной сигнал", "Шкала / уставка",
        "Погрешность", "Присоединение к процессу", "Кабельный ввод", "Схема подключения",
    ]
    for tag in tags:
        add_p(doc, tag, 12, True)
        row = BY_TAG.get(tag)
        values = {
            "Позиция": tag,
            "Количество": "1",
            "Параметр": "Температура, преобразователь" if kind == "TT" else (row[1] if row else UNKNOWN),
            "Подсистема АСУ ТП": (row[2] if row else "РСУ") or UNKNOWN,
            "Место установки": (f"у TE{tag[2:]}" if kind == "TT" else (row[3] if row else UNKNOWN)),
            "Система управления": (row[2] if row else UNKNOWN),
        }
        if kind == "AT":
            values["Схема подключения"] = "на схеме внешних принято: +, S, -; паспорт не приложен"
        elif kind == "LS":
            values["Схема подключения"] = "на схеме внешних принято: +, -, 3, 4; тип контакта паспортом не подтверждён"
        elif kind == "TE":
            values["Схема подключения"] = "на схеме внешних принято: 1, 2, 3 к TT; тип НСХ паспортом не подтверждён"
        elif kind == "TT":
            values["Выходной сигнал"] = "на схеме внешних принят выход 4-20 мА; паспорт не приложен"
            values["Схема подключения"] = "на схеме внешних: +, -; номера выводов паспорта не заданы"
        else:
            values["Схема подключения"] = "на схеме внешних принято: +, -; номера выводов паспорта не заданы"
        add_table(doc, ["Требование", "Значение"], [(field, values.get(field) or UNKNOWN) for field in fields])
    return save(doc, out_dir, f"{CODE}.{code}_{kind}.docx")


def build_ol_jb(out_dir):
    doc = new_doc("Опросный лист для заказа коробок соединительных", f"{CODE}.ОЛ9")
    rows = []
    for sheet in SHEETS:
        if not sheet["jb"]:
            continue
        tags = [d["tag"] for d in sheet["devices"] if d["route"] == "jb"]
        rows.append((sheet["jb"], sheet["subsys"], sheet["title"], ", ".join(tags), str(len(tags)), UNKNOWN, UNKNOWN))
    add_table(doc, ["Позиция", "Контур", "Лист СВП", "Входящие приборы", "Приборов", "Материал корпуса", "Ex / вводы"], rows)
    return save(doc, out_dir, f"{CODE}.ОЛ9_JB.docx")


def collect_cables_and_materials():
    cables = []
    mats = defaultdict(lambda: [0, ""])
    for sheet in SHEETS:
        gen = load_sheet(sheet["id"])
        for device in gen.DEVICES:
            cables.append((
                "C-" + device["tag"], sheet["title"], device["tag"],
                device["to"] if device["route"] == "local" else (sheet["jb"] if device["route"] == "jb" else "аппаратная"),
                device["cab"]["mark"], str(device["length"]),
                "длина принята без кабельного журнала",
            ))
        if getattr(gen, "PT", None):
            cables.append(("C-" + sheet["jb"], sheet["title"], sheet["jb"], "аппаратная", gen.CAB_TR["mark"], "250", "250 м приняты без кабельного журнала"))
        if getattr(gen, "PT", None) and getattr(gen, "CAB_TR_DI", None):
            cables.append(("C-" + sheet["jb"] + "-К", sheet["title"], sheet["jb"], "аппаратная", gen.CAB_TR_DI["mark"], "250", "250 м приняты без кабельного журнала"))
        for row in gen.ROWS:
            if row[0] != "item":
                continue
            name = " ".join(row[2])
            qty = row[3]
            num = int("".join(ch for ch in qty if ch.isdigit()) or "0")
            unit = "м" if " м" in qty else ("компл." if "компл" in qty else "шт.")
            key = (name, unit, row[4])
            mats[key][0] += num
            mats[key][1] = unit
    return cables, mats


def build_rest(out_dir, cables, mats):
    files = []
    doc = new_doc("Ведомость документов комплекта", f"{CODE}.ИД")
    rows = [
        ("1", f"{CODE}.ИД", "Ведомость документов", "черновик"),
        ("2", f"{CODE}.ПОЛ", "Перечень опросных листов", "черновик"),
        ("3", f"{CODE}.СМО", "Спецификация приборов и мест установки", "черновик"),
        ("4", f"{CODE}.СО", "Спецификация оборудования, изделий и материалов", "черновик"),
        ("5", f"{CODE}.КЖ", "Кабельный журнал", "длины приняты условно"),
        ("6", f"{CODE}.ПЗК", "Общие указания", "черновик"),
        ("7", CODE, "Схемы соединений внешних проводок", "учебная книга, 22 листа"),
    ]
    for i, (code, _kind, title, _tags) in enumerate(OL, 8):
        rows.append((str(i), f"{CODE}.{code}", title, "черновик"))
    add_table(doc, ["№", "Обозначение", "Наименование", "Примечание"], rows)
    files.append(save(doc, out_dir, f"{CODE}.ИД.docx"))

    doc = new_doc("Перечень опросных листов", f"{CODE}.ПОЛ")
    add_table(doc, ["Обозначение", "Наименование", "Позиции"], [(f"{CODE}.{code}", title, ", ".join(tags)) for code, _k, title, tags in OL])
    files.append(save(doc, out_dir, f"{CODE}.ПОЛ.docx"))

    doc = new_doc("Спецификация мест установки", f"{CODE}.СМО")
    smo = [(tag, param, subsys or "—", place, medium, "1", where) for tag, param, subsys, place, _dn, medium, _state, where in SRC]
    for sheet in SHEETS:
        if sheet["jb"]:
            smo.append((sheet["jb"], "Коробка соединительная", sheet["subsys"], sheet["title"], "—", "1", "СВП"))
    add_table(doc, ["Позиция", "Параметр", "Контур", "Место установки", "Среда", "Кол.", "Где показан"], smo)
    files.append(save(doc, out_dir, f"{CODE}.СМО.docx"))

    doc = new_doc("Спецификация оборудования, изделий и материалов", f"{CODE}.СО")
    so = []
    groups = defaultdict(list)
    for tag, param, *_rest in SRC:
        groups[param].append(tag)
    for name, tags in groups.items():
        so.append(("", name + ". Модель не задана в исходных данных", "", "шт.", str(len(tags)), ", ".join(tags)))
    boxes = [s["jb"] for s in SHEETS if s["jb"]]
    so.append(("", "Коробка соединительная. Исполнение " + UNKNOWN, f"{CODE}.ОЛ9", "шт.", str(len(boxes)), ", ".join(boxes)))
    for (name, unit, note), (qty, _u) in sorted(mats.items(), key=lambda x: x[0][0]):
        so.append(("", name, note, unit, str(qty), "сумма по листам СВП"))
    add_table(doc, ["Поз.", "Наименование", "ОЛ / документ", "Ед.", "Кол.", "Примечание"], so)
    files.append(save(doc, out_dir, f"{CODE}.СО.docx"))

    doc = new_doc("Кабельный журнал", f"{CODE}.КЖ")
    add_table(doc, ["Кабель", "Лист", "Откуда", "Куда", "Марка", "Длина, м", "Основание длины"], cables)
    files.append(save(doc, out_dir, f"{CODE}.КЖ.docx"))

    doc = new_doc("Общие указания", f"{CODE}.ПЗК")
    notes = [
        "Комплект разрабатывается по заданию КИП и составу схем внешних.",
        "Длины кабелей до выпуска журнала: 15 м до коробки, 250 м до аппаратной, 3 м от TE к TT.",
        "Марки кабеля, рукава, вводов и материалов оконцевания приняты для черновика схем. Наружный диаметр кабеля и паспорт ввода не подтверждены.",
        "План кабельных трасс не выпускался: трассы и отметки в исходных данных не заданы.",
        "Изготовитель, модель, маркировка взрывозащиты, шкала и погрешность по всем позициям не заданы.",
    ]
    for i, text in enumerate(notes, 1):
        add_p(doc, f"{i}. {text}", 11)
    files.append(save(doc, out_dir, f"{CODE}.ПЗК.docx"))
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "runtime" / "atx" / "docs_r1"))
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    written = []
    for code, kind, title, tags in OL:
        if kind == "JB":
            written.append(build_ol_jb(out_dir))
        else:
            written.append(build_ol_devices(out_dir, code, title, tags, kind))
    cables, mats = collect_cables_and_materials()
    written.extend(build_rest(out_dir, cables, mats))
    print("files", len(written))
    for path in written:
        print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
