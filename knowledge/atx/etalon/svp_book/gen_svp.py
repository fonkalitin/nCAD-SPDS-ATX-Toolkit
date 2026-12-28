"""Схема соединений внешних проводок учебной книги листов.

Лист выбирается переменной окружения SVP_SHEET (см. sheets.py).
Копия gen_svp_2TT_PT_LS.py; графика и правила эталона те же.

Графика: утверждённые правила листа и правки пользователя.
снятые с SVP_3PT_2LS_user_ref.dwg и зафиксированные в knowledge/atx/docs/205_SVP_USER_CORRECTIONS_ETALON.md.
Все жилы и кабели - только H/V. Трасса кабеля 0.60 мм, капсула и полка 0.25 мм.
  python gen_svp.py dxf  -> SVP_3PT_2LS.dxf + SVP_3PT_2LS.png
"""
import json
import math
import os
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from sheets import BY_ID, SHEETS  # noqa: E402

SHEET = BY_ID[os.environ.get("SVP_SHEET", SHEETS[0]["id"])]
OUT = HERE / SHEET["file"]
WF = 0.8

# Только смысловые слои SVP_*: контент не кладётся на 0, Defpoints и слои СПДС по умолчанию.
# Геометрия схемы - белая (ACI 7) по слою; слои, где лежат только объекты одной цветовой группы,
# окрашены цветом этой группы (ROLE_RGB). Канон: 205_SVP_USER_CORRECTIONS_ETALON.md, «Слои».
L_FRM = "SVP_FRMT"
L_TAB = "SVP_TBL"
L_NOTE = "SVP_NOTE"
L_KIP = "SVP_KIP"
L_JB = "SVP_JB"
L_JB_BUS = "SVP_JB_BUS"
L_RUN = "SVP_CAB_RUN"
L_CAB = "SVP_CAB_TAG"
L_SHELF = "SVP_CAB_SHELF"
L_WIRE = "SVP_WIRE_MARK"
L_FE = "SVP_FE"
L_GND = "SVP_FE_GND"
L_ROOM = "SVP_ROOM"
# color: ACI или rgb=(r, g, b); lw: сотые мм, -3 = по умолчанию (веса линий форматки задаёт McFormat).
LAYERS = {
    L_FRM: dict(color=8, lw=-3, desc="Форматка СПДС (McFormat): рамка и основная надпись"),
    L_TAB: dict(color=7, rgb=(100, 140, 200), lw=25,
                desc="Таблицы СПДС (McTable): таблица КИП, перечень элементов, аппаратная"),
    L_NOTE: dict(color=9, lw=25, desc="Примечания (MText)"),
    L_KIP: dict(color=7, lw=25, desc="Приборы КИП: контур, клеммы и выводы, жилы в приборе, знак PE, сальник"),
    L_JB: dict(color=7, lw=25, desc="Коробки: клеммник, номера клемм, стояки, обозначение коробки и подсистемы"),
    L_JB_BUS: dict(color=7, lw=60, desc="Коробки: контур, перемычки пар, выходная шина (0,6)"),
    L_RUN: dict(color=7, lw=60, desc="Трассы кабелей от сбора жил прибора до клеммы (0,6)"),
    L_CAB: dict(color=7, lw=25, desc="Капсулы и маркировка кабелей C-..."),
    L_SHELF: dict(color=7, lw=25, desc="Полки кабелей: линия, засечки, длины, марка кабеля, рукав, ввод"),
    L_WIRE: dict(color=7, rgb=(210, 190, 120), lw=25, desc="Маркировка жил у приборов и на клеммниках"),
    L_FE: dict(color=7, rgb=(135, 180, 125), lw=25, linetype="ГОСТ 2.303 4",
               desc="Шина и выводы FE, эллипсы экранов (пунктир)"),
    L_GND: dict(color=7, rgb=(135, 180, 125), lw=25, desc="Заземление экранов: знак заземления, подписи FE, FE*"),
    L_ROOM: dict(color=7, lw=25, desc="Аппаратная: клеммы кабелей"),
}
# «ГОСТ 2.303 4»: штрих 5, пробел 2. Масштаб типа линий объекта при LTSCALE = 1 задан
# правкой пользователя: пунктир FE — период 1,4 мм, контур экрана — 0,28 мм (выглядит сплошным).
LT_PATTERN = {"ГОСТ 2.303 4": [7.0, 5.0, -2.0]}
LT_SCALE = {(L_FE, "line"): 0.2, (L_FE, "poly"): 0.2, (L_FE, "ellipse"): 0.04}
# Цвет по смыслу элемента: одна группа - один цвет. Сдержанные тона под чёрный фон модели,
# всё остальное (геометрия, номера клемм) - по слою.
ROLE_RGB = {
    "tag": (125, 180, 200),      # обозначения: кабели C-..., коробки, подсистема
    "wire": (210, 190, 120),     # маркировка жил
    "product": (180, 150, 200),  # изделия на полке: марка кабеля, рукав, ввод
    "qty": (205, 135, 120),      # количества на полке: засечка, длины, штуки
    "fe": (135, 180, 125),       # шина FE, экраны, заземление экранов и их подписи
}
ROLE = {}
# Отметки полок: низ текста рукава и ввода, снято с правки пользователя.
HOSE_DROP, FIT_DROP = 5.57, 10.58
# Экран в коробке: центр эллипса над перемычкой входа и под шиной выхода.
SCR_RX, SCR_RY = 2.0, 1.0
# Раскладка листа 21 (RAIL_AT), утверждённая пользователем 2026-12-28.
# Коробка опущена, полка 15 м ниже, изгибы разведены, маркер магистрали сразу под коробкой.
JB_T0, JB_B0 = 273.08, 206.64
JB_T, JB_B = 193.50, 127.06
JB_SHIFT = JB_T - JB_T0
GLAND_H = 2.99
SHELF_DROP = 256.50
JOG = [None, 234.50, 224.00]
TRUNK_CAP = (87.50, 110.50)
TRUNK_SHELF = 77.20
TRUNK_SHELF_DI = 57.20
SCR_IN_Y, SCR_OUT_Y = 268.47 + JB_SHIFT, 213.84 + JB_SHIFT
BUS_TOP, BUS_BOT = 256.48 + JB_SHIFT, 218.29 + JB_SHIFT

E = []


def _role(role):
    if role:
        assert role in ROLE_RGB, role
        ROLE[len(E) - 1] = role


def entity_role(i):
    return ROLE.get(i) or ("fe" if E[i][1] == L_FE else None)


def line(x1, y1, x2, y2, layer=L_KIP, role=None):
    E.append(("line", layer, (x1, y1), (x2, y2)))
    _role(role)


def poly(pts, closed=False, layer=L_KIP):
    """pts: (x, y) или (x, y, bulge)."""
    E.append(("poly", layer, [p if len(p) == 3 else (p[0], p[1], 0.0) for p in pts], closed))


def rect(x1, y1, x2, y2, layer=L_KIP):
    poly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], True, layer)


def circle(cx, cy, r, layer=L_KIP):
    E.append(("circle", layer, (cx, cy), r))


def text(x, y, s, h=3.0, rot=0.0, ha="left", va="baseline", layer=L_KIP, role=None):
    """Однострочный Text: только номера клемм, обозначения клеммников и коробок, маркировка жил и кабелей."""
    E.append(("text", layer, (x, y), s, h, rot, ha, va))
    _role(role)


MTEXT_STYLE = "Standard"
ATTACH = ("top_left", "top_center", "top_right", "middle_left", "middle_center", "middle_right",
          "bottom_left", "bottom_center", "bottom_right")


def mtext(x, y, paragraphs, h, width, attach="top_left", rot=0.0, layer=L_NOTE, role=None):
    """MText для всех надписей, которые могут быть многострочными. (x, y) - точка привязки attach."""
    if isinstance(paragraphs, str):
        paragraphs = [paragraphs]
    assert attach in ATTACH
    E.append(("mtext", layer, (x, y), list(paragraphs), h, width, attach, rot))
    _role(role)


# Таблицы и форматка - объекты СПДС (McTable, McFormat). Примитивами в DWG не рисуются,
# в DXF-превью показываются линиями только для просмотра.
TABLES = []
FORMAT = {}


def spds_table(name, x, y, columns, rows, cells, merges=(), column_align=None, cell_style=(), row_borders=(),
               borders=None, text_height=3.0, layer=L_TAB):
    """(x, y) - левый верхний угол. Аргументы совпадают с drawing.table.create."""
    assert all(len(r) == len(columns) for r in cells) and len(cells) == len(rows)
    TABLES.append(dict(name=name, x=x, y=y, columns=list(columns), rows=list(rows), cells=[list(r) for r in cells],
                       merges=[list(m) for m in merges], columnAlign=column_align or ["center"] * len(columns),
                       cellStyle=list(cell_style), rowBorders=list(row_borders),
                       borders=borders or dict(inner=25, outer=60), textHeight=text_height, layer=layer))


# ================================================================ исходные данные
SUBSYS = SHEET["subsys"]
CAB_PT = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 (Синий)", hose="Герда-МГ-20-нг-LS-ХЛ", fit="РКн20")
CAB_LS = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 3x2x1,0 (Черный)", hose="Герда-МГ-25-нг-LS-ХЛ", fit="РКн25")
HOSE_LEN, FIT_QTY = 3, 2
TRUNK_LEN = 250

# route: local - местным кабелем в преобразователь (to), jb - через коробку, direct - в аппаратную.
DEVICES = [dict(d) for d in SHEET["devices"]]
BY_TAG = {d["tag"]: d for d in DEVICES}
JB_TAG = SHEET["jb"]

for d in DEVICES:
    d["marks"] = [d["tag"] + (t if t in "+-" else "-" + t) for t in d["terms"]]
    # Группы клемм на кабельный ввод: (первая, последняя клемма).
    d["groups"] = [(0, len(d["terms"]) - 1)]
for d in DEVICES:
    if d["route"] == "local":
        conv = BY_TAG[d["to"]]
        conv["marks"][:3] = d["marks"]
        conv["groups"] = [(0, 2), (3, 4)]
for d in DEVICES:
    d["out_marks"] = d["marks"][d["groups"][-1][0]:]

def _is_ls(d):
    return list(d.get("terms") or []) == ["+", "-", "3", "4"]


def _trunk_mark(n_cores, color):
    pairs = max(2, (n_cores + 1) // 2 + 1) if n_cores else 2
    known = {
        2: f"ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 ({color})",
        3: f"ИнСил-ОЭз-нг(А)-FRLS 3x2x1,0 ({color})",
        4: f"ИнСил-ОЭз-нг(А)-FRLS 4x2x1,0 ({color})",
        5: f"ИнСил-ОЭз-нг(А)-FRLS 5x2x1,0 ({color})",
        7: f"ИнСил-ОЭз-нг(А)-FRLS 7x2x1,0 ({color})",
        10: f"ИнСил-ОЭз-нг(А)-FRLS 10x2x1,0 ({color})",
    }
    return dict(mark=known.get(pairs, f"ИнСил-ОЭз-нг(А)-FRLS {pairs}x2x1,0 ({color})"),
                hose="Герда-МГ-25-нг-LS-ХЛ", fit="РКн25")


JB_DEVS = [d for d in DEVICES if d["route"] == "jb"]
LS_JB = [d for d in JB_DEVS if _is_ls(d)]
JB_SPLIT = bool(LS_JB) and len(LS_JB) == len(JB_DEVS)
if LS_JB and not JB_SPLIT:
    raise SystemExit("сигнализаторы с сухими контактами нельзя смешивать в одной коробке с другими приборами")
_core = 0
if JB_SPLIT:
    for d in JB_DEVS:
        d["jb_k"] = _core
        d["jb_n"] = 2
        d["jb_di_k"] = None
        _core += 2
    _core += 2  # резерв питания
    JB_PWR_TERMS = _core
    for d in JB_DEVS:
        d["jb_di_k"] = _core
        _core += 2
    _core += 2  # резерв контактов
    JB_TERMS = _core
    CAB_TR = _trunk_mark(2 * len(JB_DEVS), "Синий")
    CAB_TR_DI = _trunk_mark(2 * len(JB_DEVS), "Черный")
else:
    for d in JB_DEVS:
        d["jb_k"] = _core
        d["jb_n"] = len(d["out_marks"])
        d["jb_di_k"] = None
        _core += d["jb_n"]
    JB_PWR_TERMS = (_core + 2) if JB_DEVS else 0
    JB_TERMS = JB_PWR_TERMS
    CAB_TR = _trunk_mark(_core, "Синий")
    CAB_TR_DI = None

# ================================================================ формат A2 (594 x 420): форматка СПДС
FW, FH = 594, 420
DOC_CODE = "XXXX-XX-АТХ2"
_sheet_no = next(i for i, s in enumerate(SHEETS, 1) if s["id"] == SHEET["id"])
FORMAT.update(format="A2", horizontal=True, standard="SPDS", first=True, x=0, y=0, name=DOC_CODE,
              sheet=_sheet_no, sheetCount=len(SHEETS), layer=L_FRM,
              template="5214962222804069248",
              fields={"Designation": DOC_CODE,
                      "DrawingName1": "Наименование объекта",
                      "Drawing type": "Схема соединений внешних проводок. " + SHEET["title"],
                      "Stage": "Р",
                      "Enterprise": "Организация"})

COL0, CW = 62.36, 42.0
for i, d in enumerate(DEVICES):
    d["x0"] = COL0 + CW * i
    d["cx"] = d["x0"] + CW / 2

# ================================================================ шапка (эталон: лист 8, +123 по Y)
T_TOP, T_R1, T_R2, T_R3, T_BOT = 415.26, 409.26, 384.91, 378.91, 372.91
HX0 = 20.39
# Первая колонка - заголовки строк, дальше по колонке на прибор. Линия над позицией тонкая.
spds_table(
    "Таблица КИП", HX0, T_TOP,
    [COL0 - HX0] + [CW] * len(DEVICES),
    [T_TOP - T_R1, T_R1 - T_R2, T_R2 - T_R3, T_R3 - T_BOT],
    [["Наименование параметра или оборудования и место установки"] + [d["param"] for d in DEVICES],
     [""] + [d["place"] for d in DEVICES],
     ["Подсистема АСУ ТП"] + [SUBSYS] * len(DEVICES),
     ["Поз. обозначение"] + [d["tag"] for d in DEVICES]],
    merges=[(0, 0, 1, 0)],
    row_borders=[dict(row=2, side="Bottom", weight=25)],
    borders=dict(inner=60, outer=60))

# ================================================================ блок КИП (эталон FV2195 / LS4023)
B_BOT, B_TOP = 332.89, 368.44
GLAND_Y = 329.9


def kip(d):
    cx, n = d["cx"], len(d["terms"])
    hb = 2.5 * n + 7.5
    bl, br = cx - hb, cx + hb
    pe = br - 2.0
    poly([(br - 1, B_BOT), (br, B_BOT), (br, B_TOP), (bl, B_TOP), (bl, B_BOT), (br - 3, B_BOT)])
    circle(pe, B_BOT, 1.0)
    line(pe, B_BOT - 1.0, pe, 328.25)
    for y, w in ((328.25, 3.145), (327.40, 2.295), (326.55, 1.325)):
        line(pe - w, y, pe + w, y)
    xs = [cx + 5.0 * (k - (n - 1) / 2) for k in range(n)]
    for x, t, m in zip(xs, d["terms"], d["marks"]):
        circle(x, 361.56, 1.03)
        text(x, 365.09, t, 2.5, ha="center", va="middle")
        line(x, 360.53, x, 335.53)
        text(x - 2.36, 336.33, m, 3, rot=90, ha="left", va="middle", layer=L_WIRE, role="wire")
    d["glands"] = []
    for a, b in d["groups"]:
        gx = (xs[a] + xs[b]) / 2
        d["glands"].append(gx)
        line(xs[a], 335.53, xs[b], 335.53, L_RUN)
        line(gx, 335.53, gx, GLAND_Y, L_RUN)
        rect(gx - 3, GLAND_Y, gx + 3, B_BOT)
    d["out_x"] = d["glands"][-1]


# Капсулы и полки не пересекаются: полка и её надписи обходят капсулы (check_collisions).
CAPSULES, SHELVES = [], []
CLEAR = 2.0


def hcapsule(cx, label, y0=314.02, y1=319.02, half=9.44):
    poly([(cx - half, y0, 0), (cx + half, y0, 1), (cx + half, y1, 0), (cx - half, y1, 1)], True, L_CAB)
    text(cx, (y0 + y1) / 2, label, 2.5, ha="center", va="middle", layer=L_CAB, role="tag")
    CAPSULES.append((label, (cx - half - 2.5, y0, cx + half + 2.5, y1)))


def vcapsule(cx, label, y0, y1):
    poly([(cx + 2.5, y0 + 2.5, 0), (cx + 2.5, y1 - 2.5, 1), (cx - 2.5, y1 - 2.5, 0), (cx - 2.5, y0 + 2.5, 1)],
         True, L_CAB)
    text(cx, (y0 + y1) / 2, label, 2.5, rot=90, ha="center", va="middle", layer=L_CAB, role="tag")
    CAPSULES.append((label, (cx - 2.5, y0, cx + 2.5, y1)))


def free_vcapsule_top(cx, top, length):
    """Верх вертикальной капсулы на кабеле cx: не выше top и ниже каждой полки, что её пересекла бы."""
    y1 = top
    while True:
        hit = [s["y"] for s in SHELVES if s["x0"] <= cx <= s["x1"] and y1 - length - CLEAR <= s["y"] < y1 + CLEAR]
        if not hit:
            return y1
        y1 = min(hit) - CLEAR


def _text_box(x, y, s, h, ha, va):
    w = len(s) * h * WF * 0.62
    x0 = {"left": x, "right": x - w}.get(ha, x - w / 2)
    y0 = {"bottom": y, "top": y - h}.get(va, y - h / 2)
    return (x0, y0, x0 + w, y0 + h)


def shelf(y, x0, x1, cables, cab):
    """Полка: засечка и длины у каждого кабеля, марка/рукав/ввод справа (эталон 5A969603/5A969604)."""
    xr = x1 - 1.04
    SHELVES.append(dict(y=y, x0=x0, x1=x1, texts=[
        _text_box(xr, y + 1.34, cab["mark"], 3, "right", "bottom"),
        _text_box(xr, y - HOSE_DROP, cab["hose"], 3, "right", "bottom"),
        _text_box(xr, y - FIT_DROP, cab["fit"], 3, "right", "bottom")]))
    line(x0, y, x1, y, L_SHELF)
    for cx, length in cables:
        line(cx + 1.15, y - 1.14, cx - 1.14, y + 1.14, L_SHELF, role="qty")
        text(cx + 2.04, y + 2.64, f"{length} м", 3, ha="left", va="middle", layer=L_SHELF, role="qty")
        text(cx + 2.04, y - 2.66, f"{HOSE_LEN} м", 3, ha="left", va="middle", layer=L_SHELF, role="qty")
        text(cx + 2.04, y - 7.67, f"{FIT_QTY} шт.", 3, ha="left", va="middle", layer=L_SHELF, role="qty")
    xr = x1 - 1.04
    text(xr, y + 1.34, cab["mark"], 3, ha="right", va="bottom", layer=L_SHELF, role="product")
    text(xr, y - HOSE_DROP, cab["hose"], 3, ha="right", va="bottom", layer=L_SHELF, role="product")
    text(xr, y - FIT_DROP, cab["fit"], 3, ha="right", va="bottom", layer=L_SHELF, role="product")


def screen(cx, cy):
    """Эллипс экрана 4 x 2 мм. Вывод FE касается края эллипса."""
    E.append(("ellipse", L_FE, (cx, cy), SCR_RX, SCR_RY))


def room_end(cx):
    """Ввод в аппаратную: клемма и экран на FE (эталон 5A9695C4/5A9695C7)."""
    circle(cx, 14.74, 1.1, L_ROOM)
    screen(cx, 19.42)
    g = cx + 6.27
    line(cx + SCR_RX, 19.42, g, 19.42, L_FE)
    line(g, 19.42, g, 15.98, L_FE)
    for y, w in ((15.98, 3.0), (15.13, 2.25), (14.27, 1.25)):
        line(g - w, y, g + w, y, L_GND, role="fe")
    text(cx + 7.37, 16.98, "FE*", 2.5, ha="left", va="bottom", layer=L_GND, role="fe")


for d in DEVICES:
    kip(d)

# ================================================================ коробка (эталон JBAI195, +123 по Y)
PT = [d for d in DEVICES if d["route"] == "jb"]
if PT:
    T1 = PT[0]["out_x"]
    JL, JR = T1 - 12.5, T1 + 5.0 * JB_TERMS + 6.0 - 2.5
    rect(JL, JB_B, JR, JB_T, L_JB_BUS)
    SX0, SX1 = T1 - 2.5, T1 - 2.5 + 5.0 * JB_TERMS
    rect(SX0, 220.99 + JB_SHIFT, SX1, 253.48 + JB_SHIFT, L_JB)
    for y in (225.99 + JB_SHIFT, 248.48 + JB_SHIFT):
        line(SX0, y, SX1, y, L_JB)
    for k in range(1, JB_TERMS):
        line(SX0 + 5.0 * k, 220.99 + JB_SHIFT, SX0 + 5.0 * k, 253.48 + JB_SHIFT, L_JB)
    marks_at = [None] * JB_TERMS
    if JB_SPLIT:
        for d in PT:
            marks_at[d["jb_k"]] = d["marks"][0]
            marks_at[d["jb_k"] + 1] = d["marks"][1]
            marks_at[d["jb_di_k"]] = d["marks"][2]
            marks_at[d["jb_di_k"] + 1] = d["marks"][3]
    else:
        k = 0
        for d in PT:
            for m in d["out_marks"]:
                marks_at[k] = m
                k += 1
    for k in range(JB_TERMS):
        tx = T1 + 5.0 * k
        text(tx, 250.98 + JB_SHIFT, str(k + 1), 2, rot=90, ha="center", va="middle", layer=L_JB)
        text(tx, 223.49 + JB_SHIFT, str(k + 1), 2, rot=90, ha="center", va="middle", layer=L_JB)
        if marks_at[k]:
            text(tx, 226.79 + JB_SHIFT, marks_at[k], 3, rot=90, ha="left", va="middle", layer=L_WIRE, role="wire")
            line(tx, 253.48 + JB_SHIFT, tx, BUS_TOP, L_JB)
        line(tx, 220.99 + JB_SHIFT, tx, BUS_BOT, L_JB)
    for d in PT:
        tx = T1 + 5.0 * d["jb_k"]
        if d["jb_n"] > 1:
            line(tx, BUS_TOP, tx + 5.0 * (d["jb_n"] - 1), BUS_TOP, L_JB_BUS)
        if JB_SPLIT:
            tdi = T1 + 5.0 * d["jb_di_k"]
            line(tdi, BUS_TOP, tdi + 5.0, BUS_TOP, L_JB_BUS)
    if JB_SPLIT:
        line(T1, BUS_BOT, T1 + 5.0 * (JB_PWR_TERMS - 1), BUS_BOT, L_JB_BUS)
        tdi0 = T1 + 5.0 * PT[0]["jb_di_k"]
        line(tdi0, BUS_BOT, T1 + 5.0 * (JB_TERMS - 1), BUS_BOT, L_JB_BUS)
    else:
        line(T1, BUS_BOT, T1 + 5.0 * (JB_TERMS - 1), BUS_BOT, L_JB_BUS)
    FE_X, FE_Y = T1 - 8.5, 265.58 + JB_SHIFT
    last_tx = T1 + 5.0 * PT[-1]["jb_k"]
    line(FE_X, FE_Y, FE_X, SCR_OUT_Y, L_FE)
    line(FE_X, FE_Y, last_tx + 5.29, FE_Y, L_FE)
    text(T1 - 6.5, 267.98 + JB_SHIFT, "FE", 2.5, rot=90, ha="left", va="bottom", layer=L_GND, role="fe")
    for d in PT:
        tx = T1 + 5.0 * d["jb_k"]
        screen(tx, SCR_IN_Y)
        line(tx + 5.29, FE_Y, tx + 5.29, SCR_IN_Y, L_FE)
        line(tx + 5.29, SCR_IN_Y, tx + SCR_RX, SCR_IN_Y, L_FE)
    screen(T1, SCR_OUT_Y)
    line(FE_X, SCR_OUT_Y, T1 - SCR_RX, SCR_OUT_Y, L_FE)
    if JB_SPLIT:
        tdi_fe = T1 + 5.0 * PT[0]["jb_di_k"]
        line(T1 + SCR_RX, SCR_OUT_Y, tdi_fe - SCR_RX, SCR_OUT_Y, L_FE)
        screen(tdi_fe, SCR_OUT_Y)
    mtext(JR - 1.0, 272.08 + JB_SHIFT, SUBSYS, 3.5, 20, "bottom_right", rot=90, layer=L_JB, role="tag")
    text(JR - 1.0, (JB_B + JB_T) / 2 - 2.6, JB_TAG, 3.5, rot=90, ha="center", va="bottom", layer=L_JB, role="tag")

    def jb_gland(cx, y0, y1):
        """Кабельный ввод коробки: прямоугольник 6 × 2.99 мм, как сальник прибора."""
        rect(cx - 3.0, y0, cx + 3.0, y1, L_KIP)

    if len(PT) > 3:
        raise SystemExit("на листе больше трёх приборов через коробку: не хватает полосы обхода")
    split_in = BUS_TOP + 6.0
    for i, d in enumerate(PT):
        cx = d["out_x"]
        line(cx, GLAND_Y, cx, 319.02, L_RUN)
        hcapsule(cx, "C-" + d["tag"])
        tx = T1 + 5.0 * d["jb_k"]
        jb_gland(tx, JB_T, JB_T + GLAND_H)
        if abs(cx - tx) < 1e-6:
            line(cx, 314.02, cx, BUS_TOP, L_RUN)
        else:
            poly([(cx, 314.02), (cx, JOG[i]), (tx, JOG[i]), (tx, BUS_TOP)], False, L_RUN)
        if JB_SPLIT:
            tdi = T1 + 5.0 * d["jb_di_k"]
            # Один кабель — один ввод. Жилы 3/4 отделяются уже внутри коробки.
            poly([(tx, split_in), (tdi, split_in), (tdi, BUS_TOP)], False, L_RUN)
    jb_cabs = []
    for d in PT:
        if d["cab"] not in jb_cabs:
            jb_cabs.append(d["cab"])
    for k, cab in enumerate(jb_cabs):
        group = [d for d in PT if d["cab"] is cab]
        shelf(SHELF_DROP - 20.0 * k, group[0]["out_x"] - 6.14, 394.0, [(d["out_x"], d["length"]) for d in group], cab)

    jb_gland(T1, JB_B - GLAND_H, JB_B)
    line(T1, BUS_BOT, T1, TRUNK_CAP[1], L_RUN)
    vcapsule(T1, "C-" + JB_TAG, TRUNK_CAP[0], TRUNK_CAP[1])
    line(T1, TRUNK_CAP[0], T1, 15.84, L_RUN)
    shelf(TRUNK_SHELF, T1, 214.29, [(T1, TRUNK_LEN)], CAB_TR)
    room_end(T1)
    if JB_SPLIT:
        tdi0 = T1 + 5.0 * PT[0]["jb_di_k"]
        jb_gland(tdi0, JB_B - GLAND_H, JB_B)
        line(tdi0, BUS_BOT, tdi0, TRUNK_CAP[1], L_RUN)
        vcapsule(tdi0, "C-" + JB_TAG + "-К", TRUNK_CAP[0], TRUNK_CAP[1])
        line(tdi0, TRUNK_CAP[0], tdi0, 15.84, L_RUN)
        shelf(TRUNK_SHELF_DI, tdi0, 394.0, [(tdi0, TRUNK_LEN)], CAB_TR_DI)
        room_end(tdi0)

# ---------------------------------------------------------------- термосопротивления -> преобразователи (H/V)
LOCAL = [d for d in DEVICES if d["route"] == "local"]
U_Y = 297.0
for d in LOCAL:
    cx, xin = d["cx"], BY_TAG[d["to"]]["glands"][0]
    line(cx, GLAND_Y, cx, 319.02, L_RUN)
    hcapsule(cx, "C-" + d["tag"])
    poly([(cx, 314.02), (cx, U_Y), (xin, U_Y), (xin, GLAND_Y)], False, L_RUN)
if LOCAL:
    shelf(309.0, LOCAL[0]["cx"] - 6.14, 394.0, [(d["cx"], d["length"]) for d in LOCAL], LOCAL[0]["cab"])

# ---------------------------------------------------------------- прямые кабели -> аппаратная
LS = [d for d in DEVICES if d["route"] == "direct"]
VCAP_LEN = 23.0
for d in LS:
    cx = d["out_x"]
    top = free_vcapsule_top(cx, 319.02, VCAP_LEN)
    line(cx, GLAND_Y, cx, top, L_RUN)
    vcapsule(cx, "C-" + d["tag"], top - VCAP_LEN, top)
    line(cx, top - VCAP_LEN, cx, 15.84, L_RUN)
    room_end(cx)
DIRECT_CABS = []
for d in LS:
    if d["cab"] not in DIRECT_CABS:
        DIRECT_CABS.append(d["cab"])
for k, cab in enumerate(DIRECT_CABS):
    group = [d for d in LS if d["cab"] is cab]
    shelf(161.36 - 20.0 * k, group[0]["out_x"] - 6.14, 394.0, [(d["out_x"], d["length"]) for d in group], cab)

# ---------------------------------------------------------------- полоса "Аппаратная"
AX1 = max(300.0, DEVICES[-1]["x0"] + CW)
spds_table("Аппаратная", HX0, 23.26, [57.39 - HX0, AX1 - 57.39], [18.0], [["Аппаратная, шкаф ШК-1", ""]],
           column_align=["left", "left"], borders=dict(inner=25, outer=25))

# ================================================================ перечень элементов (эталон 5A969E1C)
PX = [404.39, 424.39, 530.39, 548.39, 589.39]
# 28.12.2026: пользователь опустил перечень на 16 мм от прежней отметки 407.26.
P_TOP, P_HDR = 391.26, 374.13
TU_CAB, TU_HOSE, TU_FIT = "ТУ 3581-008-92800518-2016", "ТУ 4833-011-76960731-2008", "ТУ 3449-011-99856433-2011"
# Кабели, рукава и вводы - по маркам: приборные кабели плюс магистраль коробки.
CABLES = [(d["cab"], d["length"]) for d in DEVICES] + ([(CAB_TR, TRUNK_LEN)] if PT else [])
if PT and CAB_TR_DI:
    CABLES.append((CAB_TR_DI, TRUNK_LEN))


def _sum_by(key, value):
    out = {}
    for cab, length in CABLES:
        out[cab[key]] = out.get(cab[key], 0) + value(length)
    return out.items()


ROWS = [("sec", "Кабельная продукция")]
ROWS += [("item", "", ["Кабель монтажный для промышленных сетей", mark], f"{total} м", TU_CAB)
         for mark, total in _sum_by("mark", lambda n: n)]
ROWS += [("sec", "Материалы для защиты и крепления кабеля")]
ROWS += [("item", "", ["Рукав защитный металлический в ПВХ оболочке,", hose], f"{total} м", TU_HOSE)
         for hose, total in _sum_by("hose", lambda n: HOSE_LEN)]
ROWS += [("item", "", ["Резьбовой крепежный элемент с наружной резьбой,", "для присоединения металлорукава, " + fit],
          f"{total} шт.", TU_FIT)
         for fit, total in _sum_by("fit", lambda n: FIT_QTY)]
# Жилы 1,0 мм2. Материалы — учебные марки перечня, не паспорт клемм.
# Счёт: подключенная жила на обоих концах кабеля; бирка и хомут — на оба конца кабеля.
N_CABLES = len(DEVICES) + (1 if PT else 0) + (1 if PT and CAB_TR_DI else 0)
N_CORE_ENDS = 0
for d in DEVICES:
    n_cores = len(d["terms"]) if d["route"] == "local" else len(d["out_marks"])
    N_CORE_ENDS += n_cores * 2
if PT:
    if JB_SPLIT:
        N_CORE_ENDS += 2 * len(JB_DEVS) * 2 * 2
    else:
        N_CORE_ENDS += _core * 2
N_CABLE_ENDS = N_CABLES * 2
ROWS += [("item", "", ["Хомут для стяжки кабелей и проводов Р6.6,", "4,8х200 мм"],
          f"{N_CABLE_ENDS} шт.", "DKC 25215")]
ROWS += [("sec", "Материалы для оконцевания и маркировки")]
ROWS += [
    ("item", "", ["Наконечник кабельный гильзовый с изолирующей втулкой,", "AI 1-8, длина 8 мм, для жилы 1,0 мм2"],
     f"{N_CORE_ENDS} шт.", "Phoenix Contact"),
    ("item", "", ["Держатель маркировки проводника,", "PATG 2/23, диаметр проводника 2,0...4,0 мм"],
     f"{N_CORE_ENDS} шт.", "Phoenix Contact"),
    ("item", "", ["Вставная табличка для держателя маркировки,", "PABA WH/23, поле 4х23 мм, белая"],
     f"{N_CORE_ENDS} шт.", "Phoenix Contact"),
    ("item", "", ["Маркировка для кабелей с крышкой,", "KMK, диаметр кабеля 10...25 мм, 8х29 мм"],
     f"{N_CABLE_ENDS} шт.", "Phoenix Contact"),
    ("item", "", ["Маркировочные полосы для маркировки кабелей,", "ES/LP-BW-GB, поле 29х8 мм"],
     f"{N_CABLE_ENDS} шт.", "Phoenix Contact"),
]
# Заземление: по одному гибкому проводнику на прибор листа и на коробку.
# Полоса: 1 м на точку, пока нет плана трасс. Марки учебные, не паспорт.
N_GND = len(DEVICES) + (1 if PT else 0)
ROWS += [("sec", "Заземление")]
ROWS += [
    ("item", "", ["Заземлитель гибкий 1х6 с двумя медными", "лужёными наконечниками, П-750"],
     f"{N_GND} шт.", "П-750"),
    ("item", "", ["Полоса стальная 25х4 мм, горячеоцинкованная,", "для заземления, 1 м на точку принято"],
     f"{N_GND} м", "DKC NC2254"),
]
if PT:
    ROWS += [
        ("sec", "Коробки соединительные"),
        ("item", JB_TAG, ["Коробка соединительная взрывозащищенная, в комплекте", "с клеммником и кабельными вводами"],
         "1 компл.", "По опросному листу"),
    ]
# Перечень: заголовок по центру над таблицей. McTable при весе границы 0 всё равно рисует
# волосяную рамку, поэтому строка заголовка в таблицу не входит. Рамка начинается с шапки
# «Поз. обозначение». Шапка и вертикали 0.6 мм, строки 0.25 мм.
p_rows, p_cells, p_style = [P_TOP - P_HDR], [], []
p_cells.append(["Поз. обозначение", "Наименование", "Кол.", "Примечание"])
p_style += [dict(row=0, col=c, h="center", textHeight=3.0) for c in range(4)]
for r in ROWS:
    if r[0] == "sec":
        p_rows.append(8.0)
        p_cells.append(["", r[1], "", ""])
        p_style.append(dict(row=len(p_cells) - 1, col=1, h="center"))
    else:
        _, pos, name, qty, note = r
        p_rows.append(9.31)
        p_cells.append([pos, "\n".join(name), qty, note])
spds_table("Перечень элементов", PX[0], P_TOP, [b - a for a, b in zip(PX, PX[1:])], p_rows, p_cells,
           column_align=["center", "left", "center", "left"], cell_style=p_style,
           row_borders=[dict(row=0, side="Top", weight=60), dict(row=0, side="Bottom", weight=60)],
           borders=dict(inner=25, outer=60, vertical=60), text_height=2.5)
mtext((PX[0] + PX[-1]) / 2, P_TOP + 4.0, ["Перечень элементов"], 3.0, PX[-1] - PX[0],
      "middle_center", layer=L_TAB)
P_BOT = P_TOP - sum(p_rows)

NOTES = [
    "1. Длины кабелей приняты: 15 м до коробки, 250 м до аппаратной.",
    "2. PT, LT, TT - 4-20 мА, два провода. AT - три провода: +, S, -.",
    "3. LS - четыре провода: +, -, 3, 4." + (" Контакт - C-" + JB_TAG + "-К." if JB_SPLIT else ""),
    "4. TE - Pt100, три провода, местный кабель 3 м к TT.",
    "5. Экраны - на шину FE в аппаратной" + ("; в коробке транзит FE." if PT else "."),
    "6. Полоса заземления: 1 м на точку, длина не измерена.",
    "7. " + SHEET["title"] + ".",
]
# Над штампом, шаг 5 мм. Больше 8 строк или перенос внутри ширины 183 мм
# опускает последнюю строку на основную надпись. Верх штампа Y = 60, зазор не меньше 5 мм.
NOTE_X, NOTE_W, NOTE_TOP, NOTE_STEP = 405.34, 183.0, 103.75, 5.0
STAMP_TOP, FRAME_RIGHT = 60.0, 589.0
if NOTE_X < FW - 5 - 185 or NOTE_X + NOTE_W > FRAME_RIGHT:
    raise SystemExit("примечания выходят за рамку форматки")
note_lines = 0
for line in NOTES:
    # В ширине 183 мм при высоте 3 мм строка длиннее 70 знаков переносится.
    if len(line) > 70:
        raise SystemExit("строка примечания длиннее поля над штампом: " + line)
    note_lines += 1
note_bottom = NOTE_TOP - (note_lines - 1) * NOTE_STEP
if note_lines > 8 or note_bottom < STAMP_TOP + 5.0:
    raise SystemExit("примечания наезжают на штамп: строк " + str(note_lines))
mtext(NOTE_X, NOTE_TOP + 3.0, NOTES, 3, NOTE_W, "top_left")

# Основная надпись (форма 3, 185 x 55) входит в форматку СПДС; здесь только её габарит для превью.
SX, SY = FW - 5 - 185, 5


# ================================================================ проверка ортогональности
def check_orthogonal():
    bad = []
    for e in E:
        if e[0] == "line" and e[1] in (L_CAB, L_RUN, L_KIP, L_FE, L_JB, L_JB_BUS, L_SHELF):
            (x1, y1), (x2, y2) = e[2], e[3]
            if abs(x1 - x2) > 1e-6 and abs(y1 - y2) > 1e-6 and math.hypot(x2 - x1, y2 - y1) > 4:
                bad.append(e)
        if e[0] == "poly":
            pts = e[2]
            for a, b in zip(pts, pts[1:] + (pts[:1] if e[3] else [])):
                if a[2] == 0 and abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
                    bad.append(e)
    return bad


def _overlap(a, b, gap=0.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def check_collisions():
    """Полка (линия и надписи марки, рукава, ввода) не пересекает и не касается ни одной капсулы."""
    bad = []
    for s in SHELVES:
        for label, box in CAPSULES:
            if _overlap((s["x0"], s["y"], s["x1"], s["y"]), box, CLEAR / 2):
                bad.append(("shelf", s["y"], label))
            for t in s["texts"]:
                if _overlap(t, box, CLEAR / 2):
                    bad.append(("shelf text", s["y"], label))
    return bad


# ================================================================ превью объектов СПДС
def _table_prims(t):
    """Линии и MText таблицы - только для DXF-превью. Толщины повторяют SpdsAuthoring.ApplyBorders."""
    cols, rows = t["columns"], t["rows"]
    nr, nc = len(rows), len(cols)
    xs = [t["x"] + sum(cols[:j]) for j in range(nc + 1)]
    ys = [t["y"] - sum(rows[:i]) for i in range(nr + 1)]
    b = t["borders"]
    inner, outer, vert = b.get("inner", 25), b.get("outer", 50), b.get("vertical", b.get("inner", 25))
    hw = [[outer if i in (0, nr) else inner for _ in range(nc)] for i in range(nr + 1)]
    vw = [[outer if j in (0, nc) else vert for j in range(nc + 1)] for _ in range(nr)]
    for rb in t["rowBorders"]:
        r, side, w = rb["row"], rb["side"], rb.get("weight", outer)
        if side in ("Top", "All"):
            hw[r] = [w] * nc
        if side in ("Bottom", "All"):
            hw[r + 1] = [w] * nc
        if side in ("Left", "Right", "All"):
            vw[r] = [w] * (nc + 1)
    owner = {}
    for top, left, bottom, right in t["merges"]:
        for i in range(top, bottom + 1):
            for j in range(left, right + 1):
                owner[(i, j)] = (top, left, bottom, right)
    out = []
    for i in range(nr + 1):
        for j in range(nc):
            m_up, m_dn = owner.get((i - 1, j)), owner.get((i, j))
            if hw[i][j] and not (m_up and m_up == m_dn):
                out.append(("line", t["layer"], (xs[j], ys[i]), (xs[j + 1], ys[i]), hw[i][j]))
    for i in range(nr):
        for j in range(nc + 1):
            m_l, m_r = owner.get((i, j - 1)), owner.get((i, j))
            if vw[i][j] and not (m_l and m_l == m_r):
                out.append(("line", t["layer"], (xs[j], ys[i]), (xs[j], ys[i + 1]), vw[i][j]))
    style = {(s["row"], s["col"]): s for s in t["cellStyle"]}
    for i in range(nr):
        for j in range(nc):
            text_ = t["cells"][i][j]
            if not text_ or (i, j) in owner and owner[(i, j)][:2] != (i, j):
                continue
            _, _, i2, j2 = owner.get((i, j), (i, j, i, j))
            s = style.get((i, j), {})
            ha = s.get("h", t["columnAlign"][j])
            h = s.get("textHeight", t["textHeight"])
            x0, x1, yc = xs[j], xs[j2 + 1], (ys[i] + ys[i2 + 1]) / 2
            anchor = {"left": (x0 + 1.0, "middle_left"), "right": (x1 - 1.0, "middle_right")}.get(
                ha, ((x0 + x1) / 2, "middle_center"))
            out.append(("mtext", t["layer"], (anchor[0], yc), text_.split("\n"), h, x1 - x0 - 2, anchor[1], 0.0))
    return out


def _format_prims():
    """Рамка и габарит основной надписи - только для DXF-превью форматки СПДС."""
    out = []
    layer = FORMAT["layer"]
    ox, oy = FORMAT.get("x", 0), FORMAT.get("y", 0)
    sx, sy = SX + ox, SY + oy
    for (x1, y1, x2, y2), lw in (((ox, oy, ox + FW, oy + FH), 25), ((ox + 20, oy + 5, ox + FW - 5, oy + FH - 5), 60),
                                 ((sx, sy, sx + 185, sy + 55), 60)):
        out.append(("poly", layer, [(x1, y1, 0.0), (x2, y1, 0.0), (x2, y2, 0.0), (x1, y2, 0.0)], True, lw))
    out.append(("mtext", layer, (sx + 123.5, sy + 47.5), [FORMAT["name"]], 5.0, 121, "middle_center", 0.0))
    out.append(("mtext", layer, (sx + 92.5, sy + 20), ["Форматка СПДС " + FORMAT["format"]], 3.5, 120,
                "middle_center", 0.0))
    return out


def translate(dx, dy=0.0):
    """Сдвиг листа для сборки книги: слева направо, лист к листу."""
    def xy(p):
        return (p[0] + dx, p[1] + dy) if len(p) == 2 else (p[0] + dx, p[1] + dy, p[2])

    for i, e in enumerate(E):
        kind = e[0]
        if kind == "line":
            E[i] = (kind, e[1], xy(e[2]), xy(e[3]))
        elif kind == "poly":
            E[i] = (kind, e[1], [xy(p) for p in e[2]], e[3])
        elif kind in ("circle", "ellipse", "text", "mtext"):
            E[i] = (kind, e[1], xy(e[2])) + e[3:]
    for t in TABLES:
        t["x"] += dx
        t["y"] += dy
    FORMAT["x"] = FORMAT.get("x", 0) + dx
    FORMAT["y"] = FORMAT.get("y", 0) + dy
    for i, (label, box) in enumerate(CAPSULES):
        CAPSULES[i] = (label, (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy))
    for s in SHELVES:
        s["x0"] += dx
        s["x1"] += dx
        s["y"] += dy
        s["texts"] = [(a + dx, b + dy, c + dx, d + dy) for a, b, c, d in s["texts"]]


def preview_entities():
    return E + [p for t in TABLES for p in _table_prims(t)] + _format_prims()


# ================================================================ backends
def _ellipse_pts(c, rx, ry, n=48):
    return [(c[0] + rx * math.cos(2 * math.pi * k / n), c[1] + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def display_props(i):
    """Свойства отображения объекта E[i] для set_properties: масштаб типа линий и цвет роли."""
    e, props = E[i], {}
    scale = LT_SCALE.get((e[1], e[0]))
    if scale:
        props["linetype_scale"] = scale
    role = entity_role(i)
    if role:
        props["color_rgb"] = list(ROLE_RGB[role])
    return props


def to_dxf():
    import ezdxf
    from ezdxf import colors
    from ezdxf.enums import TextEntityAlignment as TA

    doc = ezdxf.new("R2010", setup=True)
    doc.styles.get("Standard").dxf.font = "arial.ttf"
    for name, pattern in LT_PATTERN.items():
        doc.linetypes.add(name, pattern=pattern, description=name)
    for name, p in LAYERS.items():
        lay = doc.layers.add(name, color=p["color"])
        if p.get("rgb"):
            lay.rgb = p["rgb"]
        lay.dxf.lineweight = p["lw"]
        if p.get("linetype"):
            lay.dxf.linetype = p["linetype"]
        if p.get("desc"):
            lay.description = p["desc"]
    doc.header["$LTSCALE"] = 1.0
    msp = doc.modelspace()
    va_map = {"baseline": "", "bottom": "BOTTOM_", "middle": "MIDDLE_", "top": "TOP_"}
    for i, e in enumerate(preview_entities()):
        kind, layer = e[0], e[1]
        a = {"layer": layer}
        props = display_props(i) if i < len(E) else {}
        if "linetype_scale" in props:
            a["ltscale"] = props["linetype_scale"]
        if "color_rgb" in props:
            a["true_color"] = colors.rgb2int(props["color_rgb"])
        if kind == "line":
            if len(e) > 4:
                a["lineweight"] = e[4]
            msp.add_line(e[2], e[3], dxfattribs=a)
        elif kind == "poly":
            if len(e) > 4:
                a["lineweight"] = e[4]
            msp.add_lwpolyline(e[2], format="xyb", close=e[3], dxfattribs=a)
        elif kind == "circle":
            msp.add_circle(e[2], e[3], dxfattribs=a)
        elif kind == "ellipse":
            msp.add_ellipse(e[2], major_axis=(e[3], 0), ratio=e[4] / e[3], dxfattribs=a)
        elif kind == "text":
            _, _, pos, s, h, rot, ha, va = e
            t = msp.add_text(s, height=h, rotation=rot, dxfattribs={**a, "width": WF})
            t.set_placement(pos, align=getattr(TA, va_map[va] + ha.upper()))
        elif kind == "mtext":
            _, _, pos, paras, h, width, attach, rot = e
            msp.add_mtext("\\P".join(paras), dxfattribs={
                **a, "insert": pos, "char_height": h, "width": width, "rotation": rot,
                "attachment_point": ATTACH.index(attach) + 1, "style": MTEXT_STYLE})
    dxf_path = OUT.with_suffix(".dxf")
    doc.saveas(dxf_path)
    print(dxf_path, len(E), "entities")

    try:
        import matplotlib
    except ImportError:
        print("PNG preview skipped: matplotlib is not installed")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy

    for suffix, cfg in (
            ("", Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)),
            ("_dark", Configuration(background_policy=BackgroundPolicy.BLACK, color_policy=ColorPolicy.COLOR))):
        fig = plt.figure(figsize=(FW / 25.4, FH / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp)
        ax.set_xlim(0, FW)
        ax.set_ylim(0, FH)
        fig.savefig(OUT.with_name(OUT.stem + suffix + ".png"), dpi=110)
        plt.close(fig)


def to_mcp_entities():
    out = []
    for e in E:
        kind, layer = e[0], e[1]
        if kind == "line":
            out.append({"type": "Line", "layer": layer, "start": list(e[2]), "end": list(e[3])})
        elif kind == "poly":
            verts = []
            for x, y, b in e[2]:
                v = {"point": [x, y]}
                if b:
                    v["bulge"] = b
                verts.append(v)
            out.append({"type": "Polyline", "layer": layer, "closed": e[3], "vertices": verts})
        elif kind == "circle":
            out.append({"type": "Circle", "layer": layer, "center": list(e[2]), "radius": e[3]})
        elif kind == "ellipse":
            pts = _ellipse_pts(e[2], e[3], e[4], 24)
            out.append({"type": "Polyline", "layer": layer, "closed": True,
                        "vertices": [{"point": [round(x, 4), round(y, 4)]} for x, y in pts]})
        elif kind == "text":
            _, _, pos, s, h, rot, ha, va = e
            fmt = {"width_factor": WF}
            if rot:
                fmt["rotation"] = math.radians(rot)
            if ha != "left":
                fmt["horizontal_mode"] = ha
            if va != "baseline":
                fmt["vertical_mode"] = va
            out.append({"type": "Text", "layer": layer, "text": s, "position": list(pos), "height": h,
                        "format": fmt})
        elif kind == "mtext":
            _, _, pos, paras, h, width, attach, rot = e
            out.append({"type": "MText", "layer": layer, "paragraphs": paras, "position": list(pos),
                        "height": h, "width": width, "text_style": MTEXT_STYLE})
    return out


def mtext_formats():
    """Индекс сущности -> свойства set_mtext_format. Мост создаёт MText с привязкой top_left и без поворота."""
    out, idx = {}, 0
    for e in E:
        if e[0] == "mtext":
            attach, rot = e[6], e[7]
            props = {}
            if attach != "top_left":
                props["attachment"] = attach
            if rot:
                r = math.radians(rot)
                props["direction_wcs"] = [round(math.cos(r), 12), round(math.sin(r), 12), 0]
            if props:
                out[idx] = props
        idx += 1
    return out


def to_mcp(bridge=None, document_id=None, revision=None, batch=80):
    from mcp_client import call

    common = {}
    if bridge:
        common["bridge_instance_id"] = bridge
    if document_id:
        common["document_id"] = document_id
    def fresh_revision():
        docs = call("cad__nanocad.get_documents", bridge_instance_id=bridge)["data"]["documents"]
        return next(x for x in docs if x["document_id"] == document_id)["revision"]

    ents = to_mcp_entities()
    handles = []
    for i in range(0, len(ents), batch):
        chunk = ents[i:i + batch]
        for attempt in range(3):
            revision = fresh_revision()
            try:
                res = call("cad__nanocad.create_entities", operation_id=str(uuid.uuid4()),
                           expected_revision=str(revision), entities=chunk, **common)
                break
            except RuntimeError as e:
                msg = str(e)
                retryable = ('"not_started"' in msg) and ("STALE_DOCUMENT" in msg or "CANCELLED" in msg)
                if not retryable or attempt == 2:
                    raise
        if not res.get("success"):
            raise RuntimeError(json.dumps(res, ensure_ascii=False)[:2000])
        data = res.get("data") or {}
        handles += [o.get("handle") for o in data.get("created", data.get("entities", [])) if isinstance(o, dict)]
        print(f"batch {i // batch + 1}: {len(chunk)} ok, revision={revision}")
    if len(handles) != len(ents):
        raise RuntimeError(f"created {len(handles)} handles for {len(ents)} entities")
    apply_mtext_formats(call, bridge, document_id, handles, fresh_revision)
    apply_display_props(call, bridge, document_id, handles, fresh_revision)
    return fresh_revision(), handles


def apply_display_props(call, bridge, document_id, handles, fresh_revision):
    """Масштаб типа линий и цвет роли: create_entities их не принимает, ставим set_properties."""
    groups = {}
    for i, h in enumerate(handles):
        props = display_props(i)
        if props:
            groups.setdefault(json.dumps(props, sort_keys=True), []).append(h)
    if not groups:
        return
    ops = [{"operation": "set_properties", "handles": hs, "properties": json.loads(k)} for k, hs in groups.items()]
    res = None
    for attempt in range(5):
        try:
            res = call("cad__nanocad.modify_entities", operation_id=str(uuid.uuid4()),
                       expected_revision=str(fresh_revision()), operations=ops,
                       bridge_instance_id=bridge, document_id=document_id)
            break
        except RuntimeError as e:
            if "STALE_DOCUMENT" not in str(e) or attempt == 4:
                raise
    if not res or not res.get("success"):
        raise RuntimeError(json.dumps(res, ensure_ascii=False)[:2000])
    print("display props:", {k: len(hs) for k, hs in groups.items()})


def spds_payloads(document_path):
    """Аргументы drawing.format.create и drawing.table.create для документа document_path."""
    fmt = {"documentPath": str(document_path), **FORMAT}
    tables = []
    for t in TABLES:
        args = {k: v for k, v in t.items() if k != "name"}
        # McTable.Title у перечня не ставим: заголовок — отдельная надпись по центру.
        title = "" if t["name"] == "Перечень элементов" else t["name"]
        args.update(documentPath=str(document_path), title=title,
                    merges=[list(m) for m in t["merges"]])
        tables.append(args)
    return fmt, tables


def to_spds(document_path):
    """Форматка и таблицы СПДС в активном документе document_path через MCP-адаптер spds."""
    from mcp_client import call

    fmt, tables = spds_payloads(document_path)
    res = call("spds__drawing.format.create", confirm=True, **fmt)
    print("format:", json.dumps(res, ensure_ascii=False)[:600])
    handles = []
    for args in tables:
        res = call("spds__drawing.table.create", confirm=True, **args)
        print(args["title"] + ":", json.dumps(res, ensure_ascii=False)[:400])
        handles.append(res)
    return handles


def apply_mtext_formats(call, bridge, document_id, handles, fresh_revision, batch=40):
    fmts = mtext_formats()
    targets = [(handles[i], props) for i, props in fmts.items()]
    common = {"bridge_instance_id": bridge, "document_id": document_id}
    for i in range(0, len(targets), batch):
        chunk = targets[i:i + batch]
        res = None
        for attempt in range(5):
            revision = fresh_revision()
            try:
                info = call("cad__nanocad.inspect_objects", expected_revision=str(revision),
                            handles=[h for h, _ in chunk], **common)["data"]["items"]
                tokens = {it["handle"]: it["entity"]["geometry"]["formatting"]["editing"]["mtext_token"] for it in info}
                ops = [{"operation": "set_mtext_format", "handles": [h], "mtext_token": tokens[h], "properties": p}
                       for h, p in chunk]
                res = call("cad__nanocad.modify_entities", operation_id=str(uuid.uuid4()),
                           expected_revision=str(revision), operations=ops, **common)
                break
            except RuntimeError as e:
                if "STALE_DOCUMENT" not in str(e) or attempt == 4:
                    raise
        if res is None:
            raise RuntimeError("mtext format: нет ответа после повторов STALE_DOCUMENT")
        if not res.get("success"):
            raise RuntimeError(json.dumps(res, ensure_ascii=False)[:2000])
        print(f"mtext format batch {i // batch + 1}: {len(chunk)} ok")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "dxf"
    bad = check_orthogonal()
    print("non-orthogonal:", len(bad), [b[:4] for b in bad][:10])
    hits = check_collisions()
    print("shelf/capsule collisions:", len(hits), hits[:10])
    if hits:
        raise SystemExit("shelf crosses capsule")
    if mode == "dxf":
        to_dxf()
    elif mode == "json":
        print(json.dumps(to_mcp_entities()[:5], ensure_ascii=False, indent=1), len(E))
    elif mode == "spds-json":
        fmt, tables = spds_payloads(sys.argv[2] if len(sys.argv) > 2 else OUT.with_suffix(".dwg"))
        (HERE / "spds_payloads.json").write_text(
            json.dumps({"format": fmt, "tables": tables}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("format +", len(tables), "tables ->", HERE / "spds_payloads.json")
