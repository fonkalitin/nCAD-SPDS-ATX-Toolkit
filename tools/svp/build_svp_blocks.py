"""Схема СВП из блоков (метод 2): r2 -> новая копия r3_blocks.

Блоки с видимыми/скрытыми атрибутами и связанными полями ACAD:
  SVP_DEVICE_2/3/5, SVP_CABLE_TAG_H/V, SVP_SHELF_TICK, SVP_SHELF_INFO, SVP_CABLE_INPUT.
Рабочий r2 не изменяется. Запуск из корня репозитория:
  runtime\\nc2-venv\\Scripts\\python.exe tools\\svp\\build_svp_blocks.py
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scheme_common as sc  # noqa: E402

ROOT = sc.ROOT
WORK = sc.WORK
SRC = WORK / "SVP_2FT_LT_TT_r2.dwg"
DST = WORK / "SVP_2FT_LT_TT_r3_blocks.dwg"

spec = importlib.util.spec_from_file_location("gen_svp", ROOT / "knowledge/atx/etalon/svp_2ft_lt_tt/gen_svp_2FT_LT_TT.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

L_KIP, L_WIRE, L_CAB, L_SHELF, L_RUN = G.L_KIP, G.L_WIRE, G.L_CAB, G.L_SHELF, G.L_RUN
COL_TAG, COL_QTY, COL_PRODUCT, COL_INPUT = 4, 30, 6, 2
B_TOP = 368.44
B_BOT = 332.89
GLAND_Y = 329.90


def hidden(tag, default=""):
    return dict(tag=tag, default=str(default), x=0.0, y=0.0, height=1.0,
                invisible=True, preset=True, layer="0")


def visible(tag, default, field, x, y, height=3.0, rotation=0.0, halign="left", valign="base",
            layer=L_SHELF, color=None, width_factor=0.8):
    d = dict(tag=tag, default=str(default), field=field, x=x, y=y, height=height, rotation=rotation,
             halign=halign, valign=valign, widthFactor=width_factor, layer=layer)
    if color is not None:
        d["color"] = color
    return d


def prim_line(x1, y1, x2, y2, layer, color=None):
    d = dict(type="line", layer=layer, x1=x1, y1=y1, x2=x2, y2=y2)
    if color is not None:
        d["color"] = color
    return d


def prim_poly(points, closed, layer, color=None):
    d = dict(type="polyline", layer=layer, closed=closed, points=[list(p) for p in points])
    if color is not None:
        d["color"] = color
    return d


def prim_circle(cx, cy, r, layer, color=None):
    d = dict(type="circle", layer=layer, cx=cx, cy=cy, r=r)
    if color is not None:
        d["color"] = color
    return d


def prim_text(x, y, text, height=2.5, rotation=0.0, halign="left", valign="base", layer=L_KIP, color=None):
    d = dict(type="text", layer=layer, text=text, x=x, y=y, height=height, rotation=rotation,
             halign=halign, valign=valign, style="Standard")
    if color is not None:
        d["color"] = color
    return d


def device_def(n, terms, sample, sample_marks):
    hb = 2.5 * n + 7.5
    bl, br = -hb, hb
    yb = B_BOT - B_TOP          # -35.55
    gy = GLAND_Y - B_TOP        # -38.54
    prims = [
        prim_poly([(br - 1, yb), (br, yb), (br, 0), (bl, 0), (bl, yb), (br - 3, yb)], False, L_KIP),
        prim_circle(br - 2.0, yb, 1.0, L_KIP),
        prim_line(br - 2.0, yb - 1.0, br - 2.0, 328.25 - B_TOP, L_KIP),
        prim_line(br - 5.145, 328.25 - B_TOP, br + 1.145, 328.25 - B_TOP, L_KIP),
        prim_line(br - 4.295, 327.40 - B_TOP, br + 0.295, 327.40 - B_TOP, L_KIP),
        prim_line(br - 3.325, 326.55 - B_TOP, br - 0.675, 326.55 - B_TOP, L_KIP),
    ]
    xs = [5.0 * (k - (n - 1) / 2) for k in range(n)]
    for x, t in zip(xs, terms):
        prims.append(prim_circle(x, 361.56 - B_TOP, 1.03, L_KIP))
        prims.append(prim_text(x, 365.09 - B_TOP, t, 2.5, halign="center", valign="middle", layer=L_KIP))
        prims.append(prim_line(x, 360.53 - B_TOP, x, 335.53 - B_TOP, L_KIP))
    groups = [(0, 2), (3, 4)] if n == 5 else [(0, n - 1)]
    for a, b in groups:
        gx = (xs[a] + xs[b]) / 2.0
        prims.append(prim_line(xs[a], 335.53 - B_TOP, xs[b], 335.53 - B_TOP, L_RUN))
        prims.append(prim_line(gx, 335.53 - B_TOP, gx, gy, L_RUN))
        prims.append(prim_poly([(gx - 3, gy), (gx + 3, gy), (gx + 3, yb), (gx - 3, yb)], True, L_KIP))
    attrs = [hidden("POSITION", sample["tag"]), hidden("PARAM", sample["param"]),
             hidden("PLACE", sample["place"]), hidden("SUBSYSTEM", G.SUBSYS),
             hidden("ROUTE", sample["route"]), hidden("CABLE", "C-" + sample["tag"]),
             hidden("LENGTH_M", sample["length"])]
    if n == 5:
        for i in range(1, 6):
            attrs.append(hidden(f"MARK{i}", sample_marks[i - 1]))
    for k, x in enumerate(xs):
        if n == 5:
            field = "{MARK%d}" % (k + 1)
            default = sample_marks[k]
        else:
            field = "{POSITION}-%d" % (k + 1) if terms[k] not in "+-" else "{POSITION}" + terms[k]
            default = sample["tag"] + (terms[k] if terms[k] in "+-" else "-" + terms[k])
        attrs.append(visible("W%d" % (k + 1), default, field, x - 2.36, 336.33 - B_TOP, height=3.0,
                             rotation=90.0, halign="left", valign="middle", layer=L_WIRE, color=None))
    return dict(primitives=prims, attributes=attrs)


def cable_data(d):
    cab = d["cab"]
    return dict(POSITION=d["tag"], MATERIAL=cab["mark"], LENGTH_M=str(d["length"]),
                HOSE_TYPE=cab["hose"], HOSE_LEN=str(G.HOSE_LEN), FIT_TYPE=cab["fit"],
                FIT_QTY=str(G.FIT_QTY), RKN=cab["fit"], SUBSYSTEM=G.SUBSYS,
                CATEGORY="cable", QTY="1")


TRUNK = dict(POSITION=G.JB_TAG, MATERIAL=G.CAB_TR["mark"], LENGTH_M=str(G.TRUNK_LEN),
             HOSE_TYPE=G.CAB_TR["hose"], HOSE_LEN=str(G.HOSE_LEN), FIT_TYPE=G.CAB_TR["fit"],
             FIT_QTY=str(G.FIT_QTY), RKN=G.CAB_TR["fit"], SUBSYSTEM=G.SUBSYS,
             CATEGORY="cable", QTY="1")
CABLE_BY_TAG = {d["tag"]: cable_data(d) for d in G.DEVICES}
CABLE_BY_TAG[G.JB_TAG] = TRUNK
TAG_TEXT = {"POSITION": "FT101"}


def main():
    bridge = sc.pick_bridge()
    emap = json.loads((HERE / "r2_entity_map.json").read_text(encoding="utf-8"))
    handles = list(emap["red"]) + list(emap["yellow"])
    for v in emap["devices"].values():
        handles += v["handles"]
    if len(handles) != len(set(handles)):
        raise SystemExit("дубликаты handles в карте удаления")
    print("bridge", bridge, "| к удалению", len(handles), "объектов r2")
    doc = sc.open_copy(bridge, SRC, DST)
    print("открыт", doc.path, "id", doc.id)

    # 1. удалить красные/жёлтые размеченные объекты и примитивы приборов
    sc.check(doc.erase(handles), "erase markup+devices")
    print("удалено", len(handles))

    # 2. определения блоков
    # --- капсулы марки кабеля
    tag_hidden = [hidden(k, TAG_TEXT.get(k, "")) for k in
                  ("POSITION", "MATERIAL", "LENGTH_M", "HOSE_TYPE", "HOSE_LEN", "FIT_TYPE",
                   "FIT_QTY", "RKN", "SUBSYSTEM", "CATEGORY", "QTY")]
    tag_hidden[0]["default"] = "FT101"
    tag_hidden[1]["default"] = G.CAB_PT["mark"]
    tag_hidden[2]["default"] = "15"
    tag_hidden[3]["default"] = G.CAB_PT["hose"]
    tag_hidden[4]["default"] = "3"
    tag_hidden[5]["default"] = G.CAB_PT["fit"]
    tag_hidden[6]["default"] = "2"
    tag_hidden[7]["default"] = G.CAB_PT["fit"]
    tag_hidden[8]["default"] = G.SUBSYS
    tag_hidden[9]["default"] = "cable"
    tag_hidden[10]["default"] = "1"

    cap_h = dict(name="SVP_CABLE_TAG_H", baseX=0, baseY=0, textStyle="Standard", createLayers=True,
                 primitives=[prim_poly([(-9.44, -2.5, 0), (9.44, -2.5, 1), (9.44, 2.5, 0), (-9.44, 2.5, 1)],
                                       True, L_CAB, color=COL_TAG)],
                 attributes=[visible("CAB_TAG", "C-FT101", "C-{POSITION}", 0, 0, height=2.5,
                                     halign="center", valign="middle", layer=L_CAB, color=COL_TAG)] + tag_hidden)
    v = sc.blocks_create(doc, cap_h)
    print("block", cap_h["name"], v.get("handle"), v.get("fields"))

    cap_v = dict(cap_h)
    cap_v["name"] = "SVP_CABLE_TAG_V"
    cap_v["primitives"] = [prim_poly([(2.5, -6.5, 0), (2.5, 6.5, 1), (-2.5, 6.5, 0), (-2.5, -6.5, 1)],
                                     True, L_CAB, color=COL_TAG)]
    cap_v["attributes"] = [visible("CAB_TAG", "C-TT101", "C-{POSITION}", 0, 0, height=2.5, rotation=90.0,
                                   halign="center", valign="middle", layer=L_CAB, color=COL_TAG)] + tag_hidden
    v = sc.blocks_create(doc, cap_v)
    print("block", cap_v["name"], v.get("handle"), v.get("fields"))

    # --- засечка + количества (15 м / 3 м / 2 шт.)
    qty_attrs = [
        visible("LEN", "15 м", "{LENGTH_M} м", 2.04, 2.64, height=3.0, halign="left", valign="middle",
                layer=L_SHELF, color=COL_QTY),
        visible("HOSE", "3 м", "{HOSE_LEN} м", 2.04, -2.66, height=3.0, halign="left", valign="middle",
                layer=L_SHELF, color=COL_QTY),
        visible("FITQ", "2 шт.", "{FIT_QTY} шт.", 2.04, -7.67, height=3.0, halign="left", valign="middle",
                layer=L_SHELF, color=COL_QTY),
    ] + tag_hidden
    qty_def = dict(name="SVP_SHELF_TICK", baseX=0, baseY=0, textStyle="Standard", createLayers=True,
                   primitives=[prim_line(1.15, -1.14, -1.14, 1.14, L_SHELF, color=COL_QTY)],
                   attributes=qty_attrs)
    v = sc.blocks_create(doc, qty_def)
    print("block", qty_def["name"], v.get("handle"), v.get("fields"))

    # --- марка кабеля / рукав / ввод справа на полке
    info_attrs = [
        visible("MARK", G.CAB_PT["mark"], "{MATERIAL}", 0, 1.34, height=3.0, halign="right", valign="bottom",
                layer=L_SHELF, color=COL_PRODUCT),
        visible("HOSE", G.CAB_PT["hose"], "{HOSE_TYPE}", 0, -5.57, height=3.0, halign="right", valign="bottom",
                layer=L_SHELF, color=COL_PRODUCT),
        visible("FIT", G.CAB_PT["fit"], "{FIT_TYPE}", 0, -10.58, height=3.0, halign="right", valign="bottom",
                layer=L_SHELF, color=COL_PRODUCT),
        hidden("MATERIAL", G.CAB_PT["mark"]),
        hidden("HOSE_TYPE", G.CAB_PT["hose"]),
        hidden("FIT_TYPE", G.CAB_PT["fit"]),
        hidden("HOSE_LEN", "3"),
        hidden("FIT_QTY", "2"),
        hidden("SUBSYSTEM", G.SUBSYS),
        hidden("CATEGORY", "shelf"),
        hidden("TU_CAB", G.TU_CAB),
        hidden("TU_HOSE", G.TU_HOSE),
        hidden("TU_FIT", G.TU_FIT),
    ]
    info_def = dict(name="SVP_SHELF_INFO", baseX=0, baseY=0, textStyle="Standard", createLayers=True,
                    primitives=[], attributes=info_attrs)
    v = sc.blocks_create(doc, info_def)
    print("block", info_def["name"], v.get("handle"), v.get("fields"))

    # --- кабельный ввод коробки (жёлтые прямоугольники r2)
    input_def = dict(
        name="SVP_CABLE_INPUT", baseX=0, baseY=0, textStyle="Standard", createLayers=True,
        primitives=[prim_poly([(-3, -1.495), (3, -1.495), (3, 1.495), (-3, 1.495)], True, L_KIP, color=COL_INPUT)],
        attributes=[hidden("BOX", G.JB_TAG), hidden("IN_NO", "1"), hidden("TYPE", "ввод"),
                    hidden("CABLE", "C-FT101"), hidden("SIDE", "top")])
    v = sc.blocks_create(doc, input_def)
    print("block", input_def["name"], v.get("handle"), v.get("fields"))

    # --- приборы
    dev_handles = {}
    for tag, n, terms in (("FT101", 2, ["+", "-"]), ("FT102", 2, ["+", "-"]),
                          ("TE101", 3, ["1", "2", "3"]), ("TT101", 5, ["1", "2", "3", "+", "-"]),
                          ("LT201", 2, ["+", "-"])):
        d = next(x for x in G.DEVICES if x["tag"] == tag)
        block_name = f"SVP_DEVICE_{n}"
        if block_name not in dev_handles:
            bd = device_def(n, terms, d, d["marks"])
            bd["name"] = block_name
            bd["baseX"], bd["baseY"] = 0, 0
            bd["textStyle"] = "Standard"
            bd["createLayers"] = True
            v = sc.blocks_create(doc, bd)
            dev_handles[block_name] = v["handle"]
            print("block", block_name, v.get("handle"), v.get("fields"))

    # 3. вставки блоков
    insert_handles = {}
    for d in G.DEVICES:
        n = len(d["terms"])
        vals = {k: (str(v) if not isinstance(v, str) else v) for k, v in
                dict(POSITION=d["tag"], PARAM=d["param"], PLACE=d["place"], SUBSYSTEM=G.SUBSYS,
                     ROUTE=d["route"], CABLE="C-" + d["tag"], LENGTH_M=d["length"]).items()}
        if n == 5:
            for i, m in enumerate(d["marks"], 1):
                vals[f"MARK{i}"] = m
        v = sc.blocks_insert(doc, dict(name=f"SVP_DEVICE_{n}", x=d["cx"], y=B_TOP, layer=L_KIP, values=vals))
        insert_handles[d["tag"]] = v["handle"]
        print("insert", d["tag"], f"SVP_DEVICE_{n}", v["handle"])

    # капсулы
    for d in G.DEVICES:
        vals = CABLE_BY_TAG[d["tag"]]
        if d["tag"] in ("FT101", "FT102", "TE101"):
            v = sc.blocks_insert(doc, dict(name="SVP_CABLE_TAG_H", x=d["cx"], y=316.52, layer=L_CAB, values=vals))
        else:
            v = sc.blocks_insert(doc, dict(name="SVP_CABLE_TAG_V", x=d["out_x"], y=278.5, layer=L_CAB, values=vals))
        insert_handles["cap_" + d["tag"]] = v["handle"]
        print("insert cap", d["tag"], v["handle"])
    v = sc.blocks_insert(doc, dict(name="SVP_CABLE_TAG_V", x=G.T1, y=59.96, layer=L_CAB, values=CABLE_BY_TAG[G.JB_TAG]))
    insert_handles["cap_" + G.JB_TAG] = v["handle"]
    print("insert cap", G.JB_TAG, v["handle"])

    # полки: засечки с количествами
    tick_pos = {"FT101": (84.36, 292.0), "FT102": (128.36, 292.0), "TE101": (172.36, 309.0),
                "TT101": (223.86, 161.36), "LT201": (260.36, 161.36), "JBAI101": (84.36, 37.92)}
    for tag, (x, y) in tick_pos.items():
        v = sc.blocks_insert(doc, dict(name="SVP_SHELF_TICK", x=x, y=y, layer=L_SHELF, values=CABLE_BY_TAG[tag]))
        insert_handles["tick_" + tag] = v["handle"]
        print("insert tick", tag, v["handle"])

    # полки: марка/рукав/ввод справа
    for y, x1, cab, tag in ((292.0, 394.0, G.CAB_PT, "PT292"), (309.0, 394.0, G.CAB_PT, "PT309"),
                            (161.36, 394.0, G.CAB_PT, "PT161"), (37.92, 214.29, G.CAB_TR, "TR37")):
        vals = dict(MATERIAL=cab["mark"], HOSE_TYPE=cab["hose"], FIT_TYPE=cab["fit"], HOSE_LEN=str(G.HOSE_LEN),
                    FIT_QTY=str(G.FIT_QTY), SUBSYSTEM=G.SUBSYS, CATEGORY="shelf",
                    TU_CAB=G.TU_CAB, TU_HOSE=G.TU_HOSE, TU_FIT=G.TU_FIT)
        v = sc.blocks_insert(doc, dict(name="SVP_SHELF_INFO", x=x1 - 1.04, y=y, layer=L_SHELF, values=vals))
        insert_handles["info_" + tag] = v["handle"]
        print("insert info", tag, v["handle"])

    # кабельные вводы коробки (3 жёлтых прямоугольника r2)
    inputs = [
        ((84.36, 274.575), dict(BOX=G.JB_TAG, IN_NO="1", TYPE="ввод", CABLE="C-FT101", SIDE="top")),
        ((94.36, 274.575), dict(BOX=G.JB_TAG, IN_NO="2", TYPE="ввод", CABLE="C-FT102", SIDE="top")),
        ((84.36, 205.145), dict(BOX=G.JB_TAG, IN_NO="3", TYPE="вывод", CABLE="C-JBAI101", SIDE="bottom")),
    ]
    for i, ((x, y), vals) in enumerate(inputs, 1):
        v = sc.blocks_insert(doc, dict(name="SVP_CABLE_INPUT", x=x, y=y, layer=L_KIP, values=vals))
        insert_handles[f"input_{i}"] = v["handle"]
        print("insert input", i, v["handle"])

    # 4. проверка полей нескольких вставок
    for key in ("FT101", "TT101", "cap_FT101", "tick_FT101", "info_PT292", "input_3"):
        info = sc.blocks_inspect(doc, id=int(insert_handles[key]))
        attrs = {a["tag"]: a.get("value", a.get("text")) for a in info.get("attributes", [])}
        print("inspect", key, insert_handles[key], json.dumps(attrs, ensure_ascii=False)[:600])

    # 5. сохранить и проверить размер файла
    doc.save(DST, overwrite=True)
    print("saved", DST, DST.stat().st_size, "bytes", "inserts", len(insert_handles))
    sc.note_coord(f"00:55 OpenCode: собрана схема из блоков {DST.name} (метод 2): 8 определений блоков, "
                  f"{len(insert_handles)} вставок с полями ACAD; r2 не изменялся.")
    (WORK / "r3_blocks_result.json").write_text(json.dumps(
        dict(document_id=doc.id, path=str(DST), inserts=insert_handles, device_blocks=dev_handles),
        ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
