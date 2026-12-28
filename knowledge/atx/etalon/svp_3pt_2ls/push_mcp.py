import json
import sys
import uuid

from mcp_client import call
import gen_svp

BRIDGE = sys.argv[1]
DOC = sys.argv[2]
STEP = sys.argv[3] if len(sys.argv) > 3 else "all"


def op():
    return str(uuid.uuid4())


def doc_revision():
    docs = call("cad__nanocad.get_documents", bridge_instance_id=BRIDGE)["data"]
    d = next(x for x in docs["documents"] if x["document_id"] == DOC)
    return d, docs["active_document_id"]


def check(res, what):
    if not res.get("success"):
        raise RuntimeError(what + ": " + json.dumps(res, ensure_ascii=False)[:3000])
    return res


d, active = doc_revision()
print("doc", d["name"], "rev", d["revision"], "active" if active == DOC else "inactive")

if active != DOC:
    r = check(call("cad__nanocad.manage_document", bridge_instance_id=BRIDGE, operation_id=op(),
                   action="activate", document_id=DOC, expected_revision=d["revision"]), "activate")
    d, active = doc_revision()
    print("activated, rev", d["revision"])

rev = d["revision"]

if STEP in ("all", "layers"):
    def names(section):
        data = call("cad__nanocad.get_structure", bridge_instance_id=BRIDGE, document_id=DOC,
                    section=section).get("data") or {}
        items = data.get("items") or data.get("records") or data.get(section) or []
        if not items:
            print(section, "raw:", json.dumps(data, ensure_ascii=False)[:800])
        return {str(i.get("name")) for i in items if isinstance(i, dict)}

    have_layers = names("layers")
    lts = {n.upper() for n in names("linetypes")}
    print("linetypes:", sorted(lts)[:20])
    ops = []
    for name, p in gen_svp.LAYERS.items():
        if name in have_layers:
            continue
        props = {"color_rgb": list(p["rgb"])} if p.get("rgb") else {"color_aci": p["color"]}
        props["lineweight_hundredth_mm"] = p["lw"]
        if p.get("desc"):
            props["description"] = p["desc"]
        if p.get("linetype"):
            lt = next((c for c in (p["linetype"], "ГОСТ 2.303 4") if c.upper() in lts), None)
            if lt:
                props["linetype"] = lt
        ops.append({"operation": "create_layer", "name": name, "properties": props})
    if ops:
        rev = doc_revision()[0]["revision"]
        r = check(call("cad__nanocad.modify_structure", bridge_instance_id=BRIDGE, document_id=DOC,
                       operation_id=op(), expected_revision=rev, operations=ops), "layers")
        rev = (r.get("context") or {}).get("write_revision") or doc_revision()[0]["revision"]
        print("layers created, rev", rev)

if STEP in ("all", "entities"):
    rev, handles = gen_svp.to_mcp(bridge=BRIDGE, document_id=DOC, revision=rev, batch=60)
    print("entities done, rev", rev, "handles", len(handles))
