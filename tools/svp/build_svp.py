"""Схема соединений внешних проводок из генератора в новый DWG одной командой.

    runtime\\nc2-venv\\Scripts\\python.exe tools\\svp\\build_svp.py GENERATOR.py --out runtime\\svp\\NAME_r1.dwg
    ... --dxf-only    только DXF рядом с --out, nanoCAD не нужен

Генератор - модуль вида knowledge/atx/etalon/svp_*/gen_svp*.py (LAYERS, E, TABLES, FORMAT, to_mcp,
spds_payloads). Порядок: новый документ -> сохранить как --out -> слои -> примитивы схемы через
CAD-мост -> форматка и таблицы СПДС -> сохранить с overwrite. Существующий --out не перезаписывается.
"""
import argparse
import importlib.util
import json
import sys
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "knowledge" / "atx" / "etalon" / "svp_3pt_2ls"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import call  # noqa: E402
from stamp_place import place_stamp  # noqa: E402

COORDINATION = ROOT / "runtime" / "COORDINATION.md"


def load_generator(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def op():
    return str(uuid.uuid4())


def pick_bridge():
    """Писать можно только через последний по created_at_utc экземпляр CAD-моста."""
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
    print("слои:", len(ops), "создано")


def save(bridge, doc_id, path, overwrite):
    args = dict(bridge_instance_id=bridge, operation_id=op(), action="save", document_id=doc_id,
                expected_revision=revision(bridge, doc_id), path=str(path))
    if overwrite:
        args["overwrite"] = True
    check(call("cad__nanocad.manage_document", **args), "save")


def note(text):
    if COORDINATION.exists():
        with COORDINATION.open("a", encoding="utf-8") as f:
            f.write(f"\n- {datetime.now():%H:%M} build_svp: {text}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("generator")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dxf-only", action="store_true")
    args = ap.parse_args()

    gen = load_generator(Path(args.generator).resolve())
    out = Path(args.out).resolve()
    bad = gen.check_orthogonal()
    print("объектов схемы:", len(gen.E), "| наклонных линий:", len(bad), "| таблиц СПДС:", len(gen.TABLES))
    if bad:
        raise SystemExit("в схеме есть наклонные линии: " + str([b[:4] for b in bad][:5]))
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.dxf_only:
        gen.OUT = out.with_suffix("")
        gen.to_dxf()
        return
    if out.exists():
        raise SystemExit(f"{out} уже существует: возьмите следующий номер ревизии")

    bridge = pick_bridge()
    before = {d["document_id"] for d in documents(bridge)["documents"]}
    check(call("cad__nanocad.manage_document", bridge_instance_id=bridge, operation_id=op(), action="new"), "new")
    data = documents(bridge)
    doc_id = next(d["document_id"] for d in data["documents"] if d["document_id"] not in before)
    if data["active_document_id"] != doc_id:
        raise RuntimeError("новый документ не стал активным")
    save(bridge, doc_id, out, overwrite=False)
    note(f"создаю {out.name} из {Path(args.generator).name}, документ активен до конца прогона")

    create_layers(bridge, doc_id, gen.LAYERS)
    _, handles = gen.to_mcp(bridge=bridge, document_id=doc_id, revision=revision(bridge, doc_id), batch=60)
    fmt, tables = gen.spds_payloads(out)
    donor_src = ROOT / "knowledge" / "atx" / "etalon" / "svp_2ft_lt_tt" / "SVP_2FT_LT_TT_r3_blocks.dwg"
    donor = ROOT / "runtime" / "svp" / "_stamp_donor.dwg"
    donor.parent.mkdir(parents=True, exist_ok=True)
    if not donor.exists():
        donor.write_bytes(donor_src.read_bytes())
    handle = place_stamp(str(out), str(donor), float(fmt.get("x") or 0), float(fmt.get("y") or 0))
    results = [call("spds__drawing.format.fields.set", confirm=True, documentPath=str(out),
                    id=handle, x=fmt.get("x") or 0, y=fmt.get("y") or 0, name=fmt.get("name"),
                    sheet=fmt.get("sheet"), sheetCount=fmt.get("sheetCount"),
                    layer=fmt.get("layer"), first=True, fields=fmt.get("fields") or {})]
    results += [call("spds__drawing.table.create", confirm=True, **t) for t in tables]
    values = [r.get("apiResult", {}).get("value", {}) for r in results]
    failed = [v for v in values if not v.get("ok") or v.get("unknownFields")]
    save(bridge, doc_id, out, overwrite=True)
    print("примитивов:", len(handles), "| форматка и таблицы:", [v.get("handle") for v in values])
    if failed:
        raise SystemExit("ошибки СПДС: " + json.dumps(failed, ensure_ascii=False)[:1500])
    note(f"{out.name} сохранён: {len(handles)} примитивов, форматка и {len(tables)} таблицы СПДС")
    print("сохранено:", out)


if __name__ == "__main__":
    main()
