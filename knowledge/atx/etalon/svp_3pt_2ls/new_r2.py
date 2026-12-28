"""Новый документ SVP_3PT_2LS_r2.dwg: создать и сохранить под именем (без схемы)."""
import json
import sys
import uuid
from pathlib import Path

from mcp_client import call

BRIDGE = "24759c84-a9a9-4626-bd62-2a6e6c60ca6a"
DST = Path(__file__).with_name(sys.argv[1] if len(sys.argv) > 1 else "SVP_3PT_2LS_r2.dwg")


def documents():
    return call("cad__nanocad.get_documents", bridge_instance_id=BRIDGE)["data"]


if DST.exists():
    raise SystemExit(f"{DST} already exists")
before = {d["document_id"] for d in documents()["documents"]}
res = call("cad__nanocad.manage_document", bridge_instance_id=BRIDGE, operation_id=str(uuid.uuid4()), action="new")
print("new:", res.get("success"), json.dumps(res.get("data"), ensure_ascii=False)[:400])
data = documents()
new = [d for d in data["documents"] if d["document_id"] not in before]
assert len(new) == 1, new
doc = new[0]
assert data["active_document_id"] == doc["document_id"], data["active_document_id"]
res = call("cad__nanocad.manage_document", bridge_instance_id=BRIDGE, operation_id=str(uuid.uuid4()),
           action="save", document_id=doc["document_id"], expected_revision=doc["revision"], path=str(DST))
print("save:", res.get("success"))
print("DOC", doc["document_id"])
