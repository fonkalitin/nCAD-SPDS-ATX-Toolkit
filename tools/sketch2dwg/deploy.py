"""Эскиз -> DWG в nanoCAD по спецификации плана.

    python deploy.py SPEC.py --out runtime/plan/Name.dwg [--mode dxf|native] [--preview-only]

SPEC.py определяет build() -> plan_kit.Plan и, для сверки с эскизом, SKETCH (путь к картинке)
и CALIB (путь к grid.json из sketch_grid.py или словарь) с ключом cell_mm.

Режим dxf (по умолчанию): план пишется в DXF, открывается через CAD-мост и сохраняется в DWG.
Режим native: новый документ и запись через create_entities с ассоциативными штриховками;
с --into-active пишет в активный документ без создания нового.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import importlib.util
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_kit import Plan  # noqa: E402

URL = os.environ.get("NANOCAD_COMBINE_URL", "http://127.0.0.1:8765/mcp")
BRIDGE_LOG = Path(os.path.expandvars(r"%LOCALAPPDATA%\NanoCADMcp\logs\bridge-slot0.jsonl"))


def call(name, retries: int = 6, **args):
    """Вызов инструмента шлюза. Повторяемые ошибки повторяются, если операция точно не стартовала."""
    for attempt in range(retries):
        try:
            return _call(name, **args)
        except RuntimeError as e:
            text = str(e)
            safe = "operation_id" not in args or '"not_started"' in text
            if '"retryable":true' not in text or not safe or attempt == retries - 1:
                raise
            time.sleep(2 + attempt * 2)


def _call(name, **args):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": args}}).encode("utf-8")
    req = urllib.request.Request(URL, data=body, headers={
        "Content-Type": "application/json; charset=utf-8", "Accept": "application/json, text/event-stream"})
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read().decode("utf-8")
    if not raw.startswith("{"):
        raw = "\n".join(line[5:] for line in raw.splitlines() if line.startswith("data:"))
    res = json.loads(raw)
    if "error" in res:
        raise RuntimeError(f"{name}: {res['error']}")
    text = "".join(c.get("text", "") for c in res["result"].get("content", []))
    if res["result"].get("isError"):
        raise RuntimeError(f"{name}: {text}")
    try:
        return json.loads(text)
    except ValueError:
        return text


def pick_bridge() -> str:
    """Экземпляр CAD-моста, который владеет командой записи.

    Если мост инициализирован в процессе nanoCAD дважды, нативная команда достаётся
    последнему инициализированному экземпляру; записи через другой отменяются (CANCELLED).
    """
    instances = [i for i in call("cad__nanocad.get_status")["data"]["instances"] if i.get("reachable")]
    if not instances:
        raise RuntimeError("CAD-мост недоступен: nanoCAD не запущен или шлюз не видит мост")
    newest = max(instances, key=lambda i: i["descriptor"]["created_at_utc"])
    if len(instances) > 1:
        print(f"мостов в процессе: {len(instances)}, пишу через последний "
              f"{newest['descriptor']['bridge_instance_id']}")
    return newest["descriptor"]["bridge_instance_id"]


def wait_quiet(seconds: float, limit: float = 900):
    """Пауза в журнале моста, чтобы не вклиниться в прогон другой сессии."""
    if seconds <= 0 or not BRIDGE_LOG.exists():
        return
    start = time.time()
    while time.time() - start < limit:
        with BRIDGE_LOG.open(encoding="utf-8") as f:
            last = json.loads(f.readlines()[-1])["utc"][:26]
        now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        if (now - datetime.datetime.fromisoformat(last)).total_seconds() >= seconds:
            return
        time.sleep(3)
    raise RuntimeError("мост так и не освободился")


class Doc:
    def __init__(self, bridge: str, document_id: str):
        self.bridge, self.id = bridge, document_id

    def state(self) -> dict:
        docs = call("cad__nanocad.get_documents", bridge_instance_id=self.bridge)["data"]["documents"]
        return next(d for d in docs if d["document_id"] == self.id)

    def activate(self) -> dict:
        d = self.state()
        if not d["is_active"]:
            call("cad__nanocad.manage_document", bridge_instance_id=self.bridge, operation_id=str(uuid.uuid4()),
                 action="activate", document_id=self.id, expected_revision=d["revision"])
            d = self.state()
        return d

    def read(self, tool, **args):
        try:
            return call(tool, bridge_instance_id=self.bridge, document_id=self.id, **args)
        except RuntimeError as e:
            if "DOCUMENT_NOT_ACTIVE" not in str(e):
                raise
            d = self.activate()
            if "expected_revision" in args:
                args["expected_revision"] = d["revision"]
            return call(tool, bridge_instance_id=self.bridge, document_id=self.id, **args)

    def write(self, tool, **args):
        for attempt in range(4):
            d = self.activate()
            try:
                res = self.read(tool, operation_id=str(uuid.uuid4()), expected_revision=str(d["revision"]), **args)
            except RuntimeError as e:
                if "STALE_DOCUMENT" in str(e) and '"not_started"' in str(e) and attempt < 3:
                    continue
                raise
            if not res.get("success"):
                raise RuntimeError(json.dumps(res, ensure_ascii=False)[:2000])
            return res
        raise RuntimeError("ревизия документа всё время меняется")

    def save(self, path: Path):
        try:
            self.write("cad__nanocad.manage_document", action="save", path=str(path), overwrite=True)
        except RuntimeError as e:
            print("сохранение через мост не удалось, пробую API СПДС:", str(e)[:200])
            call("spds__drawing.save", path=str(path), confirm=True)

    def zoom_extents(self):
        self.activate()
        try:
            call("spds__drawing.view.zoom_extents", retries=1)
        except RuntimeError as e:
            print("зум не выполнен (нужен хост с /api/zoomExtents), вид остался прежним:", str(e)[:160])

    def counts(self) -> collections.Counter:
        items = self.read("cad__nanocad.query_objects", expected_revision=self.state()["revision"])["data"]["items"]
        return collections.Counter(i["type"] for i in items)


def open_document(bridge: str, action: str, path: Path | None = None) -> Doc:
    args = {"path": str(path)} if path else {}
    res = call("cad__nanocad.manage_document", bridge_instance_id=bridge, operation_id=str(uuid.uuid4()),
               action=action, return_state=True, **args)
    return Doc(bridge, res["data"]["document"]["document_id"])


def expected_counts(plan: Plan) -> collections.Counter:
    kinds = {"circle": "Circle", "line": "Line", "poly": "Polyline"}
    out = collections.Counter(kinds[e.kind] for e in plan.entities)
    out["Hatch"] += len(plan.hatches)
    return out


def write_native(doc: Doc, plan: Plan, batch: int = 80):
    doc.activate()
    data = doc.read("cad__nanocad.get_structure", section="layers")["data"]
    have = {i.get("name") for i in data.get("items") or []}
    data = doc.read("cad__nanocad.get_structure", section="linetypes")["data"]
    linetypes = {i.get("name") for i in data.get("items") or []}
    ops = []
    for name, p in plan.layers.items():
        if name in have:
            continue
        props = {k: v for k, v in p.items() if v is not None and (k != "linetype" or v in linetypes)}
        ops.append({"operation": "create_layer", "name": name, "properties": props})
    if ops:
        doc.write("cad__nanocad.modify_structure", operations=ops)
    ents, handles = plan.bridge_entities(), []
    for i in range(0, len(ents), batch):
        res = doc.write("cad__nanocad.create_entities", entities=ents[i:i + batch])
        handles += [o["handle"] for o in res["data"]["created"]]
    hatches = plan.bridge_hatches(handles)
    for i in range(0, len(hatches), batch):
        doc.write("cad__nanocad.create_entities", entities=hatches[i:i + batch])


def load_spec(path: Path):
    spec = importlib.util.spec_from_file_location("sketch_spec", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out", required=True, help="путь к итоговому DWG")
    ap.add_argument("--mode", choices=("dxf", "native"), default="dxf")
    ap.add_argument("--into-active", action="store_true", help="native: писать в активный документ")
    ap.add_argument("--document-id", help="native: писать в этот открытый документ (id из get_documents)")
    ap.add_argument("--preview-only", action="store_true")
    ap.add_argument("--quiet-seconds", type=float, default=0, help="ждать паузы в журнале моста")
    args = ap.parse_args()

    spec_path = Path(args.spec).resolve()
    module = load_spec(spec_path)
    plan: Plan = module.build()
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    plan.preview(str(out.with_suffix(".preview.png")))
    sketch = getattr(module, "SKETCH", None)
    calib = getattr(module, "CALIB", None)
    if sketch and calib:
        if not isinstance(calib, dict):
            calib = json.loads((spec_path.parent / calib).read_text(encoding="utf-8"))
        calib = {"cell_mm": getattr(module, "CELL_MM", 1000), **calib}
        plan.preview(str(out.with_suffix(".overlay.png")), sketch=str(spec_path.parent / sketch), calib=calib)
    expected = expected_counts(plan)
    print("превью:", out.with_suffix(".preview.png"), "| ожидается:", dict(expected))
    if args.preview_only:
        return

    wait_quiet(args.quiet_seconds)
    bridge = pick_bridge()
    was_active = call("cad__nanocad.get_documents", bridge_instance_id=bridge)["data"].get("active_document_id")
    try:
        deploy(args, plan, bridge, out, expected)
    finally:
        if was_active:
            try:
                Doc(bridge, was_active).activate()
            except RuntimeError as e:
                print("не удалось вернуть прежний активный документ:", str(e)[:160])


def deploy(args, plan: Plan, bridge: str, out: Path, expected: collections.Counter):
    if args.mode == "dxf":
        dxf = out.with_suffix(".dxf")
        plan.to_dxf(str(dxf))
        doc = open_document(bridge, "open", dxf)
    elif args.into_active or args.document_id:
        target = args.document_id or call("cad__nanocad.get_documents",
                                          bridge_instance_id=bridge)["data"]["active_document_id"]
        doc = Doc(bridge, target)
        write_native(doc, plan)
    else:
        doc = open_document(bridge, "new")
        write_native(doc, plan)
    if args.mode == "native":
        doc.zoom_extents()
    doc.save(out)
    got = doc.counts()
    missing = {k: v - got.get(k, 0) for k, v in expected.items() if got.get(k, 0) < v}
    print("сохранено:", out, "| в чертеже:", dict(got))
    if missing:
        raise SystemExit(f"не хватает объектов: {missing}")


if __name__ == "__main__":
    main()
