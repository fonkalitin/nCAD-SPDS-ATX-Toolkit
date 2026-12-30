"""Additional read-only SPDS workflows over the existing host contract."""
import importlib.util
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blocks_markers
import spds_mcdi
import spds_snapshots

path = Path(__file__).resolve().parents[1] / "nanocad-mcp" / "server.py"
spec = importlib.util.spec_from_file_location("spds_host_bridge", path)
bridge_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge_module)

EXTRA = [
    {"name": "spds.capabilities", "description": "Describe local bridge capabilities and host ping.",
     "inputSchema": bridge_module.obj_schema()},
    {"name": "spds.object.inspect", "description": "Read object and public parameters by host ID.",
     "inputSchema": bridge_module.obj_schema({"id": {"type": "integer"}}, ["id"])},
    {"name": "spds.marker.find", "description": "Find McUMarker objects by class name in active drawing.",
     "inputSchema": bridge_module.obj_schema()},
    {"name": "spds.format.find", "description": "Find McFormat objects by class name in active drawing.",
     "inputSchema": bridge_module.obj_schema()},
    {"name": "spds.table.inspect", "description": "Read table, native filters and row heights.",
     "inputSchema": bridge_module.obj_schema({"id": {"type": "integer"}}, ["id"])},
]

# Read-only routes implemented by PRPR_APISTART_NC.
ROUTES = {
    "spds.marker.logic": ("getMarkerLogic", "Read marker formulas, fields and feedback links."),
    "spds.object.group": ("getGroup", "Read native group membership."),
    "spds.object.geometry": ("getGeometry", "Read native geometry cache."),
    "spds.marker.explain": ("explainRawFormulas", "Inspect raw and evaluated marker formulas."),
}
for name, (_, description) in ROUTES.items():
    EXTRA.append({"name": name, "description": description,
                  "inputSchema": bridge_module.obj_schema({"id": {"type": "integer"}}, ["id"])})
EXTRA.append({"name": "spds.marker.formula.parse", "description": "Parse a marker formula without editing the drawing.",
              "inputSchema": bridge_module.obj_schema({"formula": {"type": "string"}, "attr": {"type": "string"}}, ["formula"])})
for name, description in (
    ("spds.review.overlay.sync", "Mark all unresolved review object IDs red without editing DWG."),
    ("spds.review.overlay.focus", "Zoom to review object IDs while retaining red overlay."),
):
    EXTRA.append({"name": name, "description": description,
                  "inputSchema": bridge_module.obj_schema({"document": {"type": "string"},
                                                           "ids": {"type": "array", "items": {"type": "integer"}}},
                                                        ["document", "ids"])})
EXTRA.append({"name": "spds.review.overlay.clear", "description": "Clear red review overlay without editing DWG.",
              "inputSchema": bridge_module.obj_schema()})
EXTRA.extend(blocks_markers.TOOLS)
EXTRA.extend(spds_snapshots.TOOLS)
EXTRA.extend(spds_mcdi.TOOLS)


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    bridge = bridge_module.NanoCadBridge()
    for line in sys.stdin:
        msg = {}
        try:
            msg = json.loads(line)
            method = msg.get("method")
            if method == "tools/list":
                response = {"jsonrpc": "2.0", "id": msg.get("id"),
                            "result": {"tools": bridge_module.TOOLS + EXTRA}}
            elif method == "tools/call" and (msg.get("params") or {}).get("name") in {x["name"] for x in EXTRA}:
                params = msg["params"]
                name, args = params["name"], params.get("arguments") or {}
                try:
                    if name in blocks_markers.TOOL_NAMES:
                        result, wrote = blocks_markers.call_tool(name, args, bridge.post)
                        output = bridge_module.tool_result(result, wrote)
                        response = {"jsonrpc": "2.0", "id": msg.get("id"), "result": output}
                        print(json.dumps(response, ensure_ascii=False), flush=True)
                        continue
                    if name in spds_snapshots.TOOL_NAMES:
                        result, wrote = spds_snapshots.call_tool(name, args)
                        output = bridge_module.tool_result(result, wrote)
                        response = {"jsonrpc": "2.0", "id": msg.get("id"), "result": output}
                        print(json.dumps(response, ensure_ascii=False), flush=True)
                        continue
                    if name in spds_mcdi.TOOL_NAMES:
                        result, wrote = spds_mcdi.call_tool(name, args, bridge.post)
                        output = bridge_module.tool_result(result, wrote)
                        response = {"jsonrpc": "2.0", "id": msg.get("id"), "result": output}
                        print(json.dumps(response, ensure_ascii=False), flush=True)
                        continue
                    if name in ROUTES:
                        result = bridge.post(ROUTES[name][0], {"id": args["id"]})
                    elif name == "spds.marker.formula.parse":
                        result = bridge.post("parseFormula", args)
                    elif name.startswith("spds.review.overlay."):
                        route = {"spds.review.overlay.sync": "reviewOverlaySync",
                                 "spds.review.overlay.focus": "reviewOverlayFocus",
                                 "spds.review.overlay.clear": "reviewOverlayClear"}[name]
                        result = bridge.post(route, args)
                    elif name == "spds.capabilities":
                        result = {"host": bridge.post("ping", {}), "bridge": "0.1.0",
                                  "scope": "Existing host endpoints; native support depends on host."}
                    elif name == "spds.object.inspect":
                        ident = args["id"]
                        result = {"object": bridge.post("getObject", {"id": ident}),
                                  "parameters": bridge.post("getParams", {"id": ident})}
                    elif name in ("spds.marker.find", "spds.format.find"):
                        cls = "McUMarker" if name == "spds.marker.find" else "McFormat"
                        result = bridge.post("findObjects", {"classNameContains": cls})
                    else:
                        ident = args["id"]
                        result = {"table": bridge.post("getTable", {"id": ident}),
                                  "filters": bridge.post("filterDump", {"id": ident}),
                                  "heights": bridge.post("rowHeights", {"id": ident})}
                    output = bridge_module.tool_result(result, False)
                except Exception as exc:
                    output = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
                response = {"jsonrpc": "2.0", "id": msg.get("id"), "result": output}
            else:
                response = bridge_module.dispatch(msg, bridge)
            if response is not None and "id" in msg:
                print(json.dumps(response, ensure_ascii=False), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": msg.get("id"),
                              "error": {"code": -32603, "message": str(exc)}}), flush=True)


if __name__ == "__main__":
    main()
