"""Export a portable wiring snapshot from the active drawing through CAD MCP."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler


FIELDS = {
    "Line": ("start", "end"),
    "Polyline": ("vertices", "closed"),
    "Text": ("text", "position", "alignment_point", "height", "width_factor", "rotation",
             "horizontal_mode", "vertical_mode", "text_style"),
    "MText": ("plain_text", "location", "attachment", "text_height", "width", "text_style"),
    "Circle": ("center", "radius"),
    "Ellipse": ("center", "major_axis", "minor_axis", "start_parameter", "end_parameter"),
    "Hatch": (),
}


def normalize(entity):
    kind = entity["type"]
    if kind not in FIELDS:
        raise ValueError(f"Unsupported entity type {kind}; extend the exporter before proceeding")
    g = entity["geometry"]
    geometry = {key: g[key] for key in FIELDS[kind] if key in g}
    if "vertices" in geometry:
        geometry["vertices"] = [{"point_wcs": v["point_wcs"], "bulge": v.get("bulge", 0)}
                                for v in geometry["vertices"]]
    return {"handle": entity["ref"]["handle"], "type": kind, "layer": {"name": entity["layer"]["name"]},
            "geometry": geometry, "properties": {
                "lineweight": {"native_value": entity["properties"]["lineweight"]["native_value"]},
                "color": entity["properties"]["color"]}}


def export(url, bridge, document):
    opener = build_opener(ProxyHandler({}))

    def call(name, args):
        data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": "cad__nanocad." + name, "arguments": args}}).encode()
        request = Request(url, data, {"Content-Type": "application/json",
                                     "Accept": "application/json, text/event-stream"})
        with opener.open(request, timeout=180) as response:
            result = json.load(response)["result"]
        if result.get("isError"):
            raise RuntimeError(result["content"][0]["text"])
        result = json.loads(result["content"][0]["text"])
        if not result.get("success"):
            raise RuntimeError(result.get("error"))
        return result

    base = {"bridge_instance_id": bridge, "document_id": document}

    def revision():
        ctx = call("get_document", {"bridge_instance_id": bridge})["context"]
        if ctx["document_id"] != document:
            raise RuntimeError("The requested drawing is not active")
        return ctx["revision"]

    start = revision()
    args = {**base, "expected_revision": start, "page_size": 10000}
    handles = []
    while True:
        page = call("query_objects", args)["data"]
        handles.extend(item["ref"]["handle"] for item in page["items"])
        if page["complete"]:
            break
        args["cursor"] = page["next_cursor"]
    result = []
    for i in range(0, len(handles), 50):
        page = call("inspect_objects", {**base, "handles": handles[i:i+50], "sections": ["geometry"]})["data"]
        for item in page["items"]:
            if not item["success"]:
                raise RuntimeError(item)
            result.append(normalize(item["entity"]))
    if revision() != start or len(result) != len(handles):
        raise RuntimeError("Drawing changed during export; retry after edits finish")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bridge", required=True)
    parser.add_argument("--document", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8765/mcp")
    args = parser.parse_args()
    from urllib.parse import urlparse
    endpoint = urlparse(args.url)
    if endpoint.scheme != "http" or endpoint.hostname not in ("127.0.0.1", "localhost", "::1"):
        parser.error("Use a local HTTP MCP endpoint")
    result = export(args.url, args.bridge, args.document)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Exported {len(result)} objects")


if __name__ == "__main__":
    main()
