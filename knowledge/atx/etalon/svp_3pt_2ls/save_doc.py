"""Сохранить активный документ document_id на место: save_doc.py <document_id>."""
import sys
import uuid

from mcp_client import call

BRIDGE = "24759c84-a9a9-4626-bd62-2a6e6c60ca6a"
DOC = sys.argv[1]

data = call("cad__nanocad.get_documents", bridge_instance_id=BRIDGE)["data"]
doc = next(d for d in data["documents"] if d["document_id"] == DOC)
assert data["active_document_id"] == DOC, data["active_document_id"]
res = call("cad__nanocad.manage_document", bridge_instance_id=BRIDGE, operation_id=str(uuid.uuid4()),
           action="save", document_id=DOC, expected_revision=doc["revision"], overwrite=True)
print(doc["path"], "save:", res.get("success"), (res.get("data") or {}).get("written_bytes"))
