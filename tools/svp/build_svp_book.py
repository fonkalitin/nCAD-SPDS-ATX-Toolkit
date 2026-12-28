"""Сборка учебной книги схем внешних в один DWG: слева направо, лист к листу.

    runtime\\nc2-venv\\Scripts\\python.exe tools\\svp\\build_svp_book.py --out runtime\\svp\\SVP_BOOK_r1.dwg
    ... --dxf-only    проверка генератора без nanoCAD

Генератор: knowledge/atx/etalon/svp_book/gen_svp.py, лист — SVP_SHEET.
Каждый лист A2 шириной 594 мм ставится в origin x = i * 594. Существующий --out не перезаписывается.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "knowledge" / "atx" / "etalon" / "svp_book" / "gen_svp.py"
sys.path.insert(0, str(ROOT / "knowledge" / "atx" / "etalon" / "svp_3pt_2ls"))
sys.path.insert(0, str(GEN.parent))
from mcp_client import call  # noqa: E402
from sheets import SHEETS  # noqa: E402
from stamp_place import activate_doc, place_stamp  # noqa: E402

COORDINATION = ROOT / "runtime" / "COORDINATION.md"
SHEET_W = 594.0
DONOR_SRC = ROOT / "knowledge" / "atx" / "etalon" / "svp_2ft_lt_tt" / "SVP_2FT_LT_TT_r3_blocks.dwg"
DONOR = ROOT / "runtime" / "svp" / "_stamp_donor.dwg"


def load_sheet(sheet_id: str):
    os.environ["SVP_SHEET"] = sheet_id
    name = "svp_book_" + sheet_id
    spec = importlib.util.spec_from_file_location(name, GEN)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def op():
    return str(uuid.uuid4())


def pick_bridge():
    inst = call("cad__nanocad.get_status")["data"]["instances"]
    return max(inst, key=lambda i: i["descriptor"]["created_at_utc"])["descriptor"]["bridge_instance_id"]


def documents(bridge):
    return call("cad__nanocad.get_documents", bridge_instance_id=bridge)["data"]


def revision(bridge, doc_id):
    return next(d for d in documents(bridge)["documents"] if d["document_id"] == doc_id)["revision"]


def check(res, what):
    if not res.get("success"):
        raise RuntimeError(what + ": " + json.dumps(res, ensure_ascii=False)[:2000])
    return res


def create_layers(bridge, doc_id, layers):
    def names(section):
        data = call("cad__nanocad.get_structure", bridge_instance_id=bridge, document_id=doc_id,
                    section=section).get("data") or {}
        items = data.get("items") or data.get("records") or data.get(section) or []
        return {str(i.get("name")) for i in items if isinstance(i, dict)}

    have, linetypes = names("layers"), {n.upper() for n in names("linetypes")}
    ops = []
    for name, p in layers.items():
        if name in have:
            continue
        props = {"color_rgb": list(p["rgb"])} if p.get("rgb") else {"color_aci": p["color"]}
        props["lineweight_hundredth_mm"] = p["lw"]
        if p.get("desc"):
            props["description"] = p["desc"]
        if p.get("linetype"):
            lt = next((c for c in (p["linetype"], "ГОСТ 2.303 4") if c.upper() in linetypes), None)
            if lt:
                props["linetype"] = lt
        ops.append({"operation": "create_layer", "name": name, "properties": props})
    if ops:
        check(call("cad__nanocad.modify_structure", bridge_instance_id=bridge, document_id=doc_id,
                   operation_id=op(), expected_revision=revision(bridge, doc_id), operations=ops), "layers")


def save(bridge, doc_id, path, overwrite):
    args = dict(bridge_instance_id=bridge, operation_id=op(), action="save", document_id=doc_id,
                expected_revision=revision(bridge, doc_id), path=str(path))
    if overwrite:
        args["overwrite"] = True
    check(call("cad__nanocad.manage_document", **args), "save")


def note(text):
    if COORDINATION.exists():
        with COORDINATION.open("a", encoding="utf-8") as f:
            f.write(f"\n- {datetime.now():%H:%M} build_svp_book: {text}\n")


def inspect_sheet(gen):
    bad = gen.check_orthogonal()
    hits = gen.check_collisions()
    return {
        "id": gen.SHEET["id"],
        "entities": len(gen.E),
        "tables": len(gen.TABLES),
        "skew": len(bad),
        "collisions": hits,
    }


def dxf_only(out: Path, sheet_id: str | None = None):
    reports = []
    selected = [s for s in SHEETS if sheet_id in (None, s["id"])]
    if sheet_id and not selected:
        raise SystemExit("неизвестный лист: " + sheet_id)
    for sheet in selected:
        gen = load_sheet(sheet["id"])
        info = inspect_sheet(gen)
        reports.append(info)
        if info["skew"] or info["collisions"]:
            raise SystemExit(json.dumps(info, ensure_ascii=False))
        gen.OUT = out.with_name(out.stem + "_" + sheet["id"])
        gen.to_dxf()
    print(json.dumps({"sheets": len(reports), "reports": reports}, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dxf-only", action="store_true")
    ap.add_argument("--sheet")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.dxf_only:
        dxf_only(out, args.sheet)
        return
    if out.exists():
        raise SystemExit(f"{out} уже существует: возьмите следующий номер ревизии")

    bridge = pick_bridge()
    before = {d["document_id"] for d in documents(bridge)["documents"]}
    check(call("cad__nanocad.manage_document", bridge_instance_id=bridge, operation_id=op(), action="new"), "new")
    data = documents(bridge)
    doc_id = next(d["document_id"] for d in data["documents"] if d["document_id"] not in before)
    for _ in range(8):
        if documents(bridge)["active_document_id"] == doc_id:
            break
        time.sleep(0.4)
    else:
        raise RuntimeError("новый документ не стал активным")
    save(bridge, doc_id, out, overwrite=False)
    note(f"создаю книгу {out.name}, {len(SHEETS)} листов слева направо, документ активен до конца прогона")

    first = load_sheet(SHEETS[0]["id"])
    create_layers(bridge, doc_id, first.LAYERS)
    for i, sheet in enumerate(SHEETS):
        gen = load_sheet(sheet["id"])
        info = inspect_sheet(gen)
        if info["skew"] or info["collisions"]:
            raise SystemExit(json.dumps(info, ensure_ascii=False))
        if i:
            gen.translate(i * SHEET_W, 0.0)
        activate_doc(str(out))
        gen.to_mcp(bridge=bridge, document_id=doc_id, revision=revision(bridge, doc_id), batch=60)
        fmt, tables = gen.spds_payloads(out)
        DONOR.parent.mkdir(parents=True, exist_ok=True)
        if not DONOR_SRC.exists() and not DONOR.exists():
            raise SystemExit("нет донора штампа: положите учебный DWG в runtime/svp/_stamp_donor.dwg")
        if DONOR_SRC.exists() and (not DONOR.exists() or DONOR.stat().st_size != DONOR_SRC.stat().st_size):
            DONOR.write_bytes(DONOR_SRC.read_bytes())
        handle = place_stamp(str(out), str(DONOR), float(fmt.get("x") or 0), float(fmt.get("y") or 0))
        results = [call("spds__drawing.format.fields.set", confirm=True, documentPath=str(out),
                        id=handle, x=fmt.get("x") or 0, y=fmt.get("y") or 0, name=fmt.get("name"),
                        sheet=fmt.get("sheet"), sheetCount=fmt.get("sheetCount"),
                        layer=fmt.get("layer"), first=True, fields=fmt.get("fields") or {})]
        results += [call("spds__drawing.table.create", confirm=True, **t) for t in tables]
        values = [r.get("apiResult", {}).get("value", {}) for r in results]
        failed = [v for v in values if not v.get("ok") or v.get("unknownFields")]
        if failed:
            raise SystemExit("ошибки СПДС на листе " + sheet["id"] + ": " + json.dumps(failed, ensure_ascii=False)[:1500])
        print(f"{i + 1}/{len(SHEETS)} {sheet['id']}: {info['entities']} примитивов, форматка {values[0].get('handle')}")
    save(bridge, doc_id, out, overwrite=True)
    note(f"{out.name} сохранён: {len(SHEETS)} листов")
    print("сохранено:", out)


if __name__ == "__main__":
    main()
