"""Build the anonymized teaching fixture from the corrected portable CAD snapshot."""
import json
import re
from pathlib import Path

OUT = Path("knowledge/atx/reference/external-wiring-v1")
SOURCE = Path("cases/pressure-loops-5-corrections/portable_snapshot.json")
LABELS = set("""+|-|A2|FE|FE*|JB1|Давление|Дата|Датчики давления|Изм.|Инв. № подл.|Взам. инв. №|ГИП|Кол.|Кол. уч.|Лист|Листов|Название|Наименование|Н. контр.|Нач. КБ|Нач. отд.|Перечень элементов|Подп.|Подп. и дата|Подсистема АСУ ТП|Поз.|Поз. обозначение|Приборы КИПиА|Примечание|Пров.|Разраб.|Согласовано|Стадия|Точка отбора|Указания по монтажу|Фамилии|Формат|оборудования и|параметра или|место установки|Кабельная продукция|Материалы для заземления|Материалы для защиты и крепления кабеля|Коробки соединительные|Кабельные принадлежности и аксессуары|Кабель монтажный для промышленных сетей|Рукав защитный металлический в ПВХ оболочке,|и кабельными вводами|По опросному листу|Аппаратная АСУ ТП|Схема соединений|внешних проводок""".split("|"))
NOTES = [
 "1. Маркировку кабелей проверить по ведомости.",
 "2. Полярность жил проверить по схеме подключения.",
 "3. Клеммы коробки проверить по таблице соединений.",
 "4. Резервные пары изолировать и маркировать по проекту.",
 "5. Подключение экранов, FE и PE уточнить по проекту.",
 "6. Длины кабелей уточнить по трассам.",
 "7. Исполнение кабеля и вводов уточнить по условиям объекта.",
 "8. Питание и тип входов проверить по паспортам.",
 "9. Цепи питания проверить по схеме шкафа.",
 "10. Назначение входов проверить по перечню сигналов."
]
def redact(s):
    if s in LABELS or re.fullmatch(r"[1-9]", s):
        return s
    if re.fullmatch(r"PT10[1-5][+-]?", s):
        return s.replace("PT10", "PT0")
    if s in ("PT101-PT105", "PT101–PT105"):
        return "PT01-PT05"
    if re.fullmatch(r"C-PT10[1-5]", s):
        return s.replace("PT10", "PT0")
    if s == "C-JB1":
        return s
    if re.fullmatch(r"\d+ (м|шт\.|компл\.)", s):
        return s
    m = re.match(r"^(\d+)\. ", s)
    if m and 1 <= int(m[1]) <= 10:
        return NOTES[int(m[1])-1]
    if s == "Схема соединений\nвнешних проводок":
        return s
    if s in ("Р",):
        return s
    return "Позиция уточняется"

def role(e):
    layer = e["layer"]["name"]
    t = e["type"]
    if layer == "СПДС_ФОРМАТЫ":
        return "sheet_format"
    if t in ("Text", "MText"):
        return "annotation"
    if layer == "ATX_CIRCUIT":
        return "circuit_or_symbol"
    if layer == "ATX_LABEL":
        return "terminal_or_shield_symbol"
    return "sheet_graphics"

def region(e):
    g = e["geometry"]
    pts = []
    for key in ("start", "end", "center", "position", "alignment_point", "location"):
        if key in g and isinstance(g[key], list) and len(g[key]) >= 2:
            if key == "alignment_point" and g[key][:2] == [0, 0]:
                continue
            pts.append(g[key][:2])
    pts += [v["point_wcs"][:2] for v in g.get("vertices", [])]
    if not pts:
        return "junction_box" if e["type"] == "Hatch" else "unclassified"
    x = sum(p[0] for p in pts)/len(pts)
    y = sum(p[1] for p in pts)/len(pts)
    if e["layer"]["name"] == "СПДС_ФОРМАТЫ":
        return "sheet_format"
    if x >= 404 and y >= 210:
        return "element_list"
    if x >= 404 and y > 60:
        return "installation_notes"
    if x < 283 and y >= 372:
        return "instrument_header"
    if 65 <= x <= 280 and 295 <= y < 372:
        return "field_instruments"
    if 110 <= x <= 190 and 110 <= y <= 180:
        return "junction_box"
    if y <= 23 and x < 386:
        return "cabinet_reference"
    return "cable_routing"

def build():
    source = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    objects = []
    for e in source:
        g = dict(e["geometry"])
        for field in ("text", "plain_text"):
            if field in g:
                g[field] = redact(g[field])
        objects.append({"type": e["type"], "layer": e["layer"]["name"],
                        "role": role(e), "region": region(e), "geometry": g,
                        "lineweight_100mm": e["properties"]["lineweight"]["native_value"]})
    objects.sort(key=lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True))
    for i, e in enumerate(objects, 1):
        e["id"] = f"G{i:04d}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "geometry.json").write_text(json.dumps(objects, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

if __name__ == "__main__":
    build()
