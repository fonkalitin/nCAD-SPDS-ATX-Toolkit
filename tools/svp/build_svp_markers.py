"""Схема СВП из маркеров СПДС (метод 3): r2 -> новая копия r4_markers.

McUMarker из БД СПДС: ядра КИПиА, кабельные маркеры, «Длина кабеля»,
«Кабель и способ прокладки», нативные feedback-связи SetFeedBackAtribute.
Вводы коробки — блок SVP_CABLE_INPUT (hidden-атрибуты). Рабочий r2 не изменяется.
  runtime\\nc2-venv\\Scripts\\python.exe tools\\svp\\build_svp_markers.py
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
DST = WORK / "SVP_2FT_LT_TT_r4_markers.dwg"

spec = importlib.util.spec_from_file_location("gen_svp", ROOT / "knowledge/atx/etalon/svp_2ft_lt_tt/gen_svp_2FT_LT_TT.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

T_CORE = "КИПиА на схеме внешних"
T_CABLE = "Кабельный маркер"
T_BOXCABLE = "Кабельный маркер коробки"
T_LEN = "Длина кабеля"
T_WAY = "Кабель и способ прокладки"
MC_CORE = {2: "В корпусе - 2 клеммы", 3: "В корпусе - 3 клеммы", 5: "В корпусе - 5 клемм"}
B_TOP = 368.44
CORE_TOP_OFFSET = 4.4716  # верх корпуса маркера = Y вставки - 4.4716

CAB_PT, CAB_TR = G.CAB_PT, G.CAB_TR
TICK_POS = {"FT101": (84.36, 292.0), "FT102": (128.36, 292.0), "TE101": (172.36, 309.0),
            "TT101": (223.86, 161.36), "LT201": (260.36, 161.36), "JBAI101": (84.36, 37.92)}
CAPSULE_POS = {
    "FT101": ("H", 84.36, 319.02), "FT102": ("H", 128.36, 319.02), "TE101": ("H", 172.36, 319.02),
    "TT101": ("V", 223.86, 287.5), "LT201": ("V", 260.36, 287.5), "JBAI101": ("V", 84.36, 68.96),
}
WAY_POS = [
    ("PT292", 323.6, 292.0, CAB_PT),
    ("PT309", 323.6, 309.0, CAB_PT),
    ("PT161", 323.6, 161.36, CAB_PT),
    ("TR37", 143.89, 37.92, CAB_TR),
]


def cable_info(tag):
    if tag == G.JB_TAG:
        return dict(tag=tag, cab=CAB_TR, length=G.TRUNK_LEN, marks=["FT101+", "FT101-", "FT102+", "FT102-"])
    d = next(x for x in G.DEVICES if x["tag"] == tag)
    return dict(tag=tag, cab=d["cab"], length=d["length"], marks=d["marks"], dev=d)


def main():
    bridge = sc.pick_bridge()
    emap = json.loads((HERE / "r2_entity_map.json").read_text(encoding="utf-8"))
    handles = list(emap["red"]) + list(emap["yellow"])
    for v in emap["devices"].values():
        handles += v["handles"]
    print("bridge", bridge, "| к удалению", len(handles))
    doc = sc.open_copy(bridge, SRC, DST)
    print("открыт", doc.path, "id", doc.id)
    sc.check(doc.erase(handles), "erase markup+devices")
    print("удалено", len(handles))

    # 1. блок кабельного ввода коробки (3 жёлтых прямоугольника r2)
    def hidden(tag, default=""):
        return dict(tag=tag, default=str(default), x=0.0, y=0.0, height=1.0,
                    invisible=True, preset=True, layer="0")

    sc.blocks_create(doc, dict(
        name="SVP_CABLE_INPUT", baseX=0, baseY=0, textStyle="Standard", createLayers=True,
        primitives=[dict(type="polyline", layer=G.L_KIP, color=2, closed=True,
                         points=[[-3, -1.495], [3, -1.495], [3, 1.495], [-3, 1.495]])],
        attributes=[hidden("BOX", G.JB_TAG), hidden("IN_NO", "1"), hidden("TYPE", "ввод"),
                    hidden("CABLE", "C-FT101"), hidden("SIDE", "top")]))
    for i, ((x, y), vals) in enumerate([
        ((84.36, 274.575), dict(BOX=G.JB_TAG, IN_NO="1", TYPE="ввод", CABLE="C-FT101", SIDE="top")),
        ((94.36, 274.575), dict(BOX=G.JB_TAG, IN_NO="2", TYPE="ввод", CABLE="C-FT102", SIDE="top")),
        ((84.36, 205.145), dict(BOX=G.JB_TAG, IN_NO="3", TYPE="вывод", CABLE="C-JBAI101", SIDE="bottom")),
    ], 1):
        v = sc.blocks_insert(doc, dict(name="SVP_CABLE_INPUT", x=x, y=y, layer=G.L_KIP, values=vals))
        print("insert input", i, v["handle"])

    # 2. ядра КИПиА (5 маркеров)
    core_ids = {}
    for d in G.DEVICES:
        tag, n = d["tag"], len(d["terms"])
        params = {
            "KIPpos": tag, "KIPparam": d["param"], "KIPplace": d["place"], "KIPasu": G.SUBSYS,
            "ConnectToJB": G.JB_TAG if d["route"] == "jb" else "",
            "cabL": str(d["length"]), "mcImplementation": MC_CORE[n],
            "cablePrefix": "C-", "cableSuffix": "", "wireDelim": "-", "handMarkWires": "0",
        }
        if n == 2:
            params.update({"j1": "+", "j2": "-", "separator1": "0", "separator2": "0"})
        elif n == 3:
            params.update({"j1": "1", "j2": "2", "j3": "3",
                           "separator1": "1", "separator2": "1", "separator3": "1"})
        else:
            params.update({"j1": "1", "j2": "2", "j3": "3", "j4": "+", "j5": "-",
                           "separator1": "1", "separator2": "1", "separator3": "1",
                           "separator4": "0", "separator5": "0"})
        r = sc.marker_create(doc, dict(template=T_CORE, x=d["cx"], y=B_TOP + CORE_TOP_OFFSET, params=params))
        core_ids[tag] = r["id"]
        print("core", tag, r["id"], "missing", r.get("paramsMissing"), "errors", r.get("paramsErrors"))
    # 3. кабельные маркеры (6 капсул)
    cable_ids = {}
    for tag in ("FT101", "FT102", "TE101", "TT101", "LT201", "JBAI101"):
        ci = cable_info(tag)
        orient, x, y = CAPSULE_POS[tag]
        tpl = T_BOXCABLE if tag == G.JB_TAG else T_CABLE
        params = {
            "PosKIP": tag, "Pos": tag, "CabName": "C-" + tag, "cableFullName": "C-" + tag,
            "cablePrefix": "C-", "cableSuffix": "", "cabL": str(ci["length"]),
            "mcImplementation": "Горизонтальный стандартный" if orient == "H" else "Вертикальный стандартный",
        }
        for k in range(1, 7):
            val = ci["marks"][k - 1] if k <= len(ci["marks"]) else ""
            params[f"w{k}"] = val
            if k == 1:
                params["wire1"] = val
            elif k == 2:
                params["wire2"] = val
            elif k == 3 and len(ci["marks"]) >= 3:
                params["wire3"] = val
        r = sc.marker_create(doc, dict(template=tpl, x=x, y=y, params=params))
        cable_ids[tag] = r["id"]
        print("cable", tag, r["id"], "set", len(r.get("paramsSet") or []), "missing", r.get("paramsMissing"))

    # 4. маркеры «Длина кабеля» (6 засечек с количествами)
    len_ids = {}
    for tag, (x, y) in TICK_POS.items():
        ci = cable_info(tag)
        cab = ci["cab"]
        params = {
            "cabL": str(ci["length"]), "cabLandUnit": f"{ci['length']} м",
            "cabType": cab["mark"], "cableColor": "(Синий)",
            "cableFullName": cab["mark"].replace(" (Синий)", ""),
            "matType1": cab["hose"], "matType2": cab["fit"],
            "Material1Type": cab["hose"], "Material2Type": cab["fit"],
            "matType1LandUnit": f"{G.HOSE_LEN} м", "matType2LandUnit": f"{G.FIT_QTY} шт.",
            "unit1": "м", "matType1L": str(G.HOSE_LEN), "unit2": "м", "matType2L": str(G.FIT_QTY),
            "unit3": "шт.",
            "CableGroup": "Кабель монтажный для промышленных сетей", "CableSubGroup1": G.TU_CAB,
            "Material1Group": "Рукав защитный металлический в ПВХ оболочке",
            "Material1SubGroup": G.TU_HOSE,
            "Material2Group": "Резьбовой крепежный элемент с наружной резьбой, для присоединения металлорукава",
            "Material2SubGroup": G.TU_FIT,
            "mcImplementation": "С засечкой - кабель + мат.№1 + №2",
        }
        r = sc.marker_create(doc, dict(template=T_LEN, x=x, y=y, params=params))
        len_ids[tag] = r["id"]
        print("len", tag, r["id"], "missing", r.get("paramsMissing"), "errors", r.get("paramsErrors"))

    # 5. маркеры «Кабель и способ прокладки» (4 полки)
    info_ids = {}
    for tag, x, y, cab in WAY_POS:
        params = {
            "CableGroup": "Кабель монтажный для промышленных сетей", "CableSubGroup1": G.TU_CAB,
            "Material1Group": "Рукав защитный металлический в ПВХ оболочке",
            "Material1SubGroup": G.TU_HOSE,
            "Material2Group": "Резьбовой крепежный элемент с наружной резьбой, для присоединения металлорукава",
            "Material2SubGroup": G.TU_FIT,
            "Material1Type": cab["hose"], "Material2Type": cab["fit"],
            "matType1": cab["hose"], "matType2": cab["fit"],
            "cabType": cab["mark"], "cableColor": "(Синий)", "cabL": "3",
        }
        r = sc.marker_create(doc, dict(template=T_WAY, x=x, y=y, params=params))
        info_ids[tag] = r["id"]
        print("way", tag, r["id"], "missing", r.get("paramsMissing"), "errors", r.get("paramsErrors"))

    # 6. соединительные линии к вводу/выводу TT101 (маркер имеет один сальник по центру)
    lines = [
        dict(type="Line", layer=G.L_RUN, start=[211.36, 329.9], end=[213.36, 329.9]),
        dict(type="Line", layer=G.L_RUN, start=[219.36, 329.9], end=[223.86, 329.9]),
    ]
    hs = doc.create_entities(lines)
    print("connector lines", hs)

    # 7. нативные feedback-связи SetFeedBackAtribute
    links = []
    for tag in ("FT101", "FT102", "TE101", "TT101", "LT201"):
        cid, kid, lid = cable_ids[tag], core_ids[tag], len_ids[tag]
        for ctag, csrc in (("PosKIP", "KIPpos"), ("cableFullName", "cableFullName")):
            v = sc.marker_link(doc, cid, ctag, kid, sourceProp=csrc, feedType=1)
            links.append((tag, ctag, "core", v.get("nativeResult"), len(v.get("connected") or [])))
        for ltag, lsrc in (("cableFullName", "cableFullName"), ("cabL", "cabL")):
            v = sc.marker_link(doc, lid, ltag, cid, sourceProp=lsrc, feedType=2)
            links.append((tag, ltag, "cable", v.get("nativeResult"), len(v.get("connected") or [])))
    print("links", len(links), links[:6])

    # 8. проверка маркеров и связей
    for tag in ("FT101", "TT101"):
        v = sc.marker_inspect(core_ids[tag])
        ml = v["apiResult"]["markerLogic"]["value"]
        f = {x["name"]: x["value"] for x in ml["fields"]}
        print("core inspect", tag, {k: f.get(k) for k in ("KIPpos", "mcImplementation", "wire1", "wire2", "wire3", "wire4", "wire5")})
    for tag in ("FT101", "TT101", "JBAI101"):
        v = sc.marker_inspect(cable_ids[tag])
        ml = v["apiResult"]["markerLogic"]["value"]
        f = {x["name"]: x["value"] for x in ml["fields"]}
        print("cable inspect", tag, {k: f.get(k) for k in ("PosKIP", "cableFullName", "cabL", "mcImplementation")},
              "links", [(x.get("dest"), x.get("sourceProp")) for x in ml.get("feedbackLinks", [])])
    for tag in ("FT101", "JBAI101"):
        v = sc.marker_inspect(len_ids[tag])
        ml = v["apiResult"]["markerLogic"]["value"]
        f = {x["name"]: x["value"] for x in ml["fields"]}
        print("len inspect", tag, {k: f.get(k) for k in ("cabLandUnit", "matType1LandUnit", "matType2LandUnit", "mcImplementation", "matType1", "matType2")},
              "links", [(x.get("dest"), x.get("sourceProp")) for x in ml.get("feedbackLinks", [])])

    # 9. сохранить через COM (UI-мост не всегда успевает за 5 c)
    size = sc.save_com(DST)
    print("saved", DST, size, "bytes")
    sc.note_coord(f"01:05 OpenCode: собрана схема из маркеров {DST.name} (метод 3): "
                  "5 ядер КИПиА + 6 кабельных маркеров + 6 «Длина кабеля» + 4 «Кабель и способ прокладки» + "
                  "3 блока вводов, 22 нативные feedback-связи; r2 не изменялся.")
    (WORK / "r4_markers_result.json").write_text(json.dumps(
        dict(document_id=doc.id, path=str(DST), core=core_ids, cables=cable_ids, length=len_ids,
             way=info_ids, links=len(links)), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
