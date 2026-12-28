"""Общие функции для сборки схем СВП (блоки/маркеры) через шлюз MCP."""
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIENT_DIR = ROOT / "knowledge" / "atx" / "etalon" / "svp_3pt_2ls"
if str(CLIENT_DIR) not in sys.path:
    sys.path.insert(0, str(CLIENT_DIR))
from mcp_client import call  # noqa: E402

WORK = ROOT / "runtime" / "svp"


def op():
    return str(uuid.uuid4())


def pick_bridge():
    inst = call("cad__nanocad.get_status")["data"]["instances"]
    return max(inst, key=lambda i: i["descriptor"]["created_at_utc"])["descriptor"]["bridge_instance_id"]


def docs(bridge):
    return call("cad__nanocad.get_documents", bridge_instance_id=bridge)["data"]


def check(res, what):
    if not res.get("success"):
        raise RuntimeError(what + ": " + json.dumps(res, ensure_ascii=False)[:2500])
    return res


class Doc:
    def __init__(self, bridge, doc_id):
        self.bridge = bridge
        self.id = doc_id

    def state(self):
        return next(d for d in docs(self.bridge)["documents"] if d["document_id"] == self.id)

    @property
    def path(self):
        return self.state()["path"]

    def activate(self):
        d = self.state()
        if not d["is_active"]:
            call("cad__nanocad.manage_document", bridge_instance_id=self.bridge, operation_id=op(),
                 action="activate", document_id=self.id, expected_revision=d["revision"])
            d = self.state()
        return d

    def save(self, path=None, overwrite=True):
        d = self.activate()
        args = dict(bridge_instance_id=self.bridge, operation_id=op(), action="save",
                    document_id=self.id, expected_revision=d["revision"], overwrite=overwrite)
        if path:
            args["path"] = str(path)
        return check(call("cad__nanocad.manage_document", **args), "save")

    def reload(self):
        self.activate()
        return self.state()

    def erase(self, handles):
        hs = [str(h).strip().upper() for h in handles if str(h).strip()]
        if not hs:
            return None
        # объединённая оценка допуска erase на весь набор
        d = self.reload()
        call("cad__nanocad.inspect_objects", bridge_instance_id=self.bridge, document_id=self.id,
             expected_revision=d["revision"], handles=hs, erase_assessment=True, sections=[])
        for attempt in range(4):
            d = self.reload()
            try:
                r = call("cad__nanocad.modify_entities", bridge_instance_id=self.bridge, document_id=self.id,
                         operation_id=op(), expected_revision=d["revision"],
                         operations=[{"operation": "erase", "handles": hs}])
            except RuntimeError as e:
                if "STALE_DOCUMENT" in str(e) and attempt < 3:
                    continue
                raise
            check(r, "erase")
            return r
        raise RuntimeError("erase: ревизия всё время меняется")

    def create_entities(self, entities, batch=60):
        hs = []
        for i in range(0, len(entities), batch):
            chunk = entities[i:i + batch]
            for attempt in range(4):
                d = self.reload()
                try:
                    r = call("cad__nanocad.create_entities", bridge_instance_id=self.bridge, document_id=self.id,
                             operation_id=op(), expected_revision=d["revision"], entities=chunk)
                except RuntimeError as e:
                    if "STALE_DOCUMENT" in str(e) and attempt < 3:
                        continue
                    raise
                check(r, "create_entities")
                data = r.get("data") or {}
                hs += [o.get("handle") for o in data.get("created", data.get("entities", [])) if isinstance(o, dict)]
                break
        return hs


def open_doc(bridge, path):
    path = Path(path).resolve()
    r = call("cad__nanocad.manage_document", bridge_instance_id=bridge, operation_id=op(),
             action="open", path=str(path), return_state=True)
    check(r, "open " + str(path))
    doc_id = r["data"]["document"]["document_id"]
    return Doc(bridge, doc_id)


def open_copy(bridge, src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if dst.exists():
        raise SystemExit(f"{dst} уже существует — выберите следующее имя/ревизию")
    dst.write_bytes(src.read_bytes())
    return open_doc(bridge, dst)


def spds_value(res, what="spds"):
    if isinstance(res, dict) and "apiResult" in res:
        api = res["apiResult"]
        if isinstance(api, dict) and "value" in api:
            return api["value"]
    return res


def blocks_create(doc, payload):
    doc.activate()
    r = call("spds__blocks.create", documentPath=str(doc.path), confirm=True, **payload)
    v = spds_value(r)
    if not (isinstance(v, dict) and v.get("ok")):
        raise RuntimeError("blocks.create failed: " + json.dumps(r, ensure_ascii=False)[:2500])
    return v


def blocks_insert(doc, payload):
    doc.activate()
    r = call("spds__blocks.insert", documentPath=str(doc.path), confirm=True, **payload)
    v = spds_value(r)
    if not (isinstance(v, dict) and v.get("ok")):
        raise RuntimeError("blocks.insert failed: " + json.dumps(r, ensure_ascii=False)[:2500])
    return v


def blocks_inspect(doc, **payload):
    doc.activate()
    r = call("spds__blocks.inspect", **payload)
    return spds_value(r)


def marker_create(doc, payload):
    doc.activate()
    r = call("spds__markers.create", documentPath=str(doc.path), confirm=True, **payload)
    v = spds_value(r)
    if not isinstance(v, dict) or not v.get("loaded") or not v.get("id"):
        raise RuntimeError("markers.create failed: " + json.dumps(r, ensure_ascii=False)[:2500])
    return v


def marker_update(doc, id, params):
    doc.activate()
    r = call("spds__markers.update", documentPath=str(doc.path), id=int(id), params=params, confirm=True)
    v = spds_value(r)
    if not isinstance(v, dict) or not v.get("ok"):
        raise RuntimeError("markers.update failed: " + json.dumps(r, ensure_ascii=False)[:2000])
    return v


def marker_link(doc, id, tag, target, sourceProp=None, feedType=1, propertyType="Object"):
    doc.activate()
    args = dict(documentPath=str(doc.path), id=int(id), tag=tag, target=int(target),
                propertyType=propertyType, feedType=feedType, confirm=True)
    if sourceProp:
        args["sourceProp"] = sourceProp
    r = call("spds__markers.link", **args)
    v = spds_value(r)
    if not isinstance(v, dict) or not v.get("nativeResult"):
        raise RuntimeError("markers.link failed: " + json.dumps(r, ensure_ascii=False)[:2000])
    return v


def marker_reference(doc, id, tag, target, sourceProp=None, propertyType="Object", sourceValue=None):
    doc.activate()
    args = dict(documentPath=str(doc.path), id=int(id), tag=tag, target=int(target),
                propertyType=propertyType, confirm=True)
    if sourceProp:
        args["sourceProp"] = sourceProp
    if sourceValue is not None:
        args["sourceValue"] = sourceValue
    r = call("spds__markers.reference", **args)
    v = spds_value(r)
    if not isinstance(v, dict) or not v.get("ok"):
        raise RuntimeError("markers.reference failed: " + json.dumps(r, ensure_ascii=False)[:2000])
    return v


def marker_inspect(id):
    r = call("spds__markers.inspect", id=int(id))
    return spds_value(r)


def get_object_raw(id):
    import urllib.request
    body = json.dumps({"id": int(id), "props": False}).encode()
    req = urllib.request.Request("http://127.0.0.1:8734/api/getObject", data=body,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode()).get("value")


def save_com(path):
    """Сохранить открытый одноимённый документ через COM (обходит таймаут UI-моста)."""
    import time
    import win32com.client
    name = Path(path).name
    app = win32com.client.GetActiveObject("nanoCADx64.Application.26.0")
    d = next(x for x in app.Documents if x.Name == name)
    d.Save()
    for _ in range(20):
        if Path(path).exists() and d.Saved:
            break
        time.sleep(0.25)
    return Path(path).stat().st_size


def note_coord(text):
    p = ROOT / "runtime" / "COORDINATION.md"
    p.open("a", encoding="utf-8").write("\n- " + text + "\n")
