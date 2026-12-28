#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prpr_nc_graph.py — снятие графа объектов СПДС через плагин PRPR_APISTART_NC.

Клиент под API ЭТОГО плагина (порт 8732): getObject отдаёт bounds + properties +
connected одним вызовом; connected[*] = {Source, Target, ClassID, to}.
(Для API ПромПроектора 8731 — отдельный prpr_api_dump.py в migration/tools.)

Предусловие: чертёж открыт в nanoCAD, NETLOAD плагина, выполнена PRPR_APISTART_NC.

Использование:
  python prpr_nc_graph.py [--port 8732] [--out dwg_graph]
         [--classes marker,note,table,group,trace,connector,block]
         [--all]            # включить и графические примитивы (line/text/...)

Выход: graph.json (узлы+рёбра+атрибуты), graph.mmd (mermaid связей), graph.md (сводка).
"""
import argparse, json, os, sys, urllib.request, urllib.error
from collections import Counter

# какие className считаем смысловыми (подстроки)
SEMANTIC = {
    "marker": "McUMarker", "note": "McNote", "table": "McTable", "group": "McGroup",
    "trace": "McTraceObj2", "connector": "McConnectorObj2", "break": "McConnectionBreak",
    "block": "McBlockRef", "section": "McSectionVS", "dim": "McLinearDimension",
}

def call(base, path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base+path, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"ok": False, "error": str(e)}

def val(r): return r.get("value") if isinstance(r, dict) and r.get("ok") else None

def short_label(n):
    cls = (n.get("className") or "").split(".")[-1]
    props = n.get("props") or {}
    # ключевые подписи по типу
    for k in ("TAGID", "TagId", "pos", "Поз", "KIPpos", "Позиция", "TemplateCmd",
              "ConnectType", "Name", "Марка", "Обозначение", "DisplayName"):
        if k in props and props[k] not in (None, "", "Null"):
            return f"{cls}: {props[k]}"[:48]
    # любое короткое ненулевое текстовое свойство (не геометрическое)
    skip = {"Layer", "Color", "Linetype", "LineWeight", "Handle", "ObjectId",
            "Length", "Width", "Height", "Scale", "Rotation", "Angle"}
    for k, v in props.items():
        if k in skip or v in (None, "", "Null"): continue
        if isinstance(v, str) and 0 < len(v) <= 40 and not v.replace(".","").replace("-","").isdigit():
            return f"{cls}: {v}"[:48]
    if "Length" in props and props["Length"] not in (None, "", "Null"):
        return f"{cls} L={props['Length']}"[:48]
    return cls

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8732)
    ap.add_argument("--out", default="dwg_graph")
    ap.add_argument("--classes", default=",".join(SEMANTIC.keys()))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--class-id", default="",
                    help="оставить только рёбра с этим ClassID (пусто = все)")
    ap.add_argument("--markers-only-edges", action="store_true",
                    help="рёбра, где хотя бы один конец — McUMarker")
    args = ap.parse_args(argv)
    base = f"http://{args.host}:{args.port}"

    if not val(call(base, "/api/ping")):
        print("API недоступен. Открой чертёж, NETLOAD плагина, PRPR_APISTART_NC.", file=sys.stderr); return 2
    state = val(call(base, "/api/debug")) or {}
    print("Документ:", state.get("activeDoc"), "| объектов:", state.get("currentSheetCount"))

    fo = val(call(base, "/api/findObjects", {})) or {}
    objs = fo.get("objects", [])
    wanted = [SEMANTIC[c.strip()] for c in args.classes.split(",") if c.strip() in SEMANTIC]
    def is_wanted(cls):
        return args.all or any(w in (cls or "") for w in wanted)
    targets = [o for o in objs if is_wanted(o.get("className"))]
    print(f"Всего объектов: {len(objs)}; снимаю смысловых: {len(targets)}")

    os.makedirs(args.out, exist_ok=True)
    nodes, edges, seen_e = [], [], set()
    raw_refs = 0
    for i, o in enumerate(targets, 1):
        go = val(call(base, "/api/getObject", {"id": o["id"], "props": True})) or {}
        b = go.get("bounds") or {}
        props = {}
        for p in (go.get("properties") or []):
            if p.get("name"):
                props[p["name"]] = p.get("value")
        node = {"id": o["id"], "className": go.get("className") or o.get("className"),
                "kind": go.get("kind") or o.get("kind"),
                "cx": b.get("cx"), "cy": b.get("cy"),
                "w": b.get("width"), "h": b.get("height"), "props": props}
        node["label"] = short_label(node)
        nodes.append(node)
        for c in (go.get("connected") or []):
            to = c.get("to")
            if not to or to == o["id"]:
                continue
            raw_refs += 1
            cid = c.get("ClassID") or ""
            if args.class_id and cid.lower() != args.class_id.lower():
                continue
            # McUMarker FeedBack даёт много одинаковых McReferenceItem (по атрибуту);
            # для графа достаточно уникальной тройки from→to+ClassID.
            key = (o["id"], to, cid)
            if key in seen_e:
                continue
            seen_e.add(key)
            edges.append({"from": o["id"], "to": to,
                          "source": c.get("Source"), "target": c.get("Target"),
                          "classId": cid})
        if i % 50 == 0: print(f"  …{i}/{len(targets)}")

    if args.markers_only_edges:
        marker_ids = {n["id"] for n in nodes if "McUMarker" in (n.get("className") or "")}
        edges = [e for e in edges if e["from"] in marker_ids or e["to"] in marker_ids]

    graph = {"doc": state.get("activeDoc"), "nodeCount": len(nodes),
             "edgeCount": len(edges), "rawRefCount": raw_refs,
             "filterClassId": args.class_id or None,
             "nodes": nodes, "edges": edges}
    json.dump(graph, open(os.path.join(args.out, "graph.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # mermaid
    seen = {n["id"] for n in nodes}
    mm = ["graph LR"]
    for n in nodes:
        mm.append(f'  n{n["id"]}["{n["label"].replace(chr(34),chr(39))}\\n#{n["id"]}"]')
    extra = set()
    for e in edges:
        if e["to"] not in seen and e["to"] not in extra:
            extra.add(e["to"]); mm.append(f'  n{e["to"]}["#{e["to"]} (вне выборки)"]')
        mm.append(f'  n{e["from"]} --> n{e["to"]}')
    open(os.path.join(args.out, "graph.mmd"), "w", encoding="utf-8").write("\n".join(mm))

    # сводка
    cls = Counter(n["className"].split(".")[-1] for n in nodes)
    md = ["# Граф объектов СПДС (PRPR_APISTART_NC)\n",
          f"- Документ: `{state.get('activeDoc')}`",
          f"- Смысловых узлов: **{len(nodes)}**, связей: **{len(edges)}**\n",
          "## По классам\n", "| Класс | шт. |", "|---|---|"]
    for c, k in cls.most_common(): md.append(f"| {c} | {k} |")
    md.append("\n## Узлы (id · класс · центр · ключевое)\n| id | класс | X | Y | подпись |")
    md.append("|---|---|---|---|---|")
    for n in nodes:
        md.append(f"| {n['id']} | {n['className'].split('.')[-1]} | "
                  f"{round(n['cx'],1) if n['cx'] else ''} | {round(n['cy'],1) if n['cy'] else ''} | {n['label']} |")
    md.append("\n## Связи\n| from | → to | ClassID |")
    md.append("|---|---|---|")
    for e in edges: md.append(f"| {e['from']} | {e['to']} | {e.get('classId','')} |")
    open(os.path.join(args.out, "graph.md"), "w", encoding="utf-8").write("\n".join(md))

    print(f"Готово: {args.out}\\graph.json · graph.mmd · graph.md")
    print(f"Узлов {len(nodes)}, рёбер {len(edges)} (сырых ref {raw_refs}), классов {len(cls)}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
