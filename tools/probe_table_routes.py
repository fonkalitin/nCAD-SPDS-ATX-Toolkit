"""Live probe of the McTable routes of the SPDS host on a DWG copy.

Every write is followed by Undo through the CAD bridge and a check that the
table signature returned to its initial value.
"""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen


def call(url, payload=None, method="POST"):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data, {"Content-Type": "application/json"}, method=method)
    with urlopen(request, timeout=180) as response:
        return json.load(response)


class Host:
    def __init__(self, api, cad):
        for base in (api, cad):
            if not base.startswith(("http://127.0.0.1:", "http://localhost:")):
                raise SystemExit("API must be local")
        self.api = api.rstrip("/")
        self.cad = cad.rstrip("/")
        self.path = None

    def guard(self):
        path = self.document()["path"]
        if self.path is None:
            if "test-dwg" not in path.replace("/", "\\").lower():
                raise SystemExit(f"refusing to probe a non-copy document: {path!r}")
            self.path = path
        elif path != self.path:
            raise SystemExit(f"active document changed from {self.path!r} to {path!r}")

    def raw(self, route, payload=None):
        return call(f"{self.api}/{route}", payload or {})

    def get(self, route, payload=None):
        result = self.raw(route, payload)
        if result.get("ok") is not True:
            raise RuntimeError(f"{route}: {result.get('error', result)}")
        return result["value"]

    def document(self):
        return call(f"{self.cad}/document", method="GET")

    def undo(self):
        return call(f"{self.cad}/document/undo", {})

    def table(self, handle):
        self.guard()
        table = self.get("getTable", {"id": handle})
        cells = table.get("cells") or table.get("rows") or table
        digest = hashlib.sha256(json.dumps(cells, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        heights = self.get("rowHeights", {"id": handle, "max": 400})
        return {
            "rowCount": heights["rowCount"],
            "sections": [row.get("section") for row in heights["rows"]],
            "heights": [row.get("h") for row in heights["rows"]],
            "sig": digest,
        }


def inventory(host):
    tables = host.get("findObjects", {"kind": "table"})["objects"]
    result = []
    for item in tables:
        handle = item["id"]
        entry = {"id": handle, "className": item.get("className")}
        try:
            state = host.table(handle)
            entry.update(rowCount=state["rowCount"], sig=state["sig"])
            sections = {}
            for section in state["sections"]:
                sections[section] = sections.get(section, 0) + 1
            entry["sections"] = sections
            entry["reportSources"] = []
            for row, section in enumerate(state["sections"]):
                if section == "ReportSource":
                    found = host.get("filterObjects", {"id": handle, "row": row, "max": 1})
                    entry["reportSources"].append({"row": row, "objects": found["doc"]["count"]})
        except Exception as exc:
            entry["error"] = str(exc)
        result.append(entry)
    return result


REPORT_TABLE = 1519802112
PLAIN_TABLE = 1519820589
LINE = 1520085676


def data_rows(host, handle):
    table = host.get("getTable", {"id": handle})
    return [row[0].get("text") for row in table["cells"] if row and row[0].get("sectionType") == "ReportData"]


def marker_samples(host, count=2):
    found = {}
    for item in host.get("findObjects", {"kind": "marker"})["objects"]:
        props = {p["name"]: p.get("value") for p in host.get("getProperties", {"id": item["id"]})["props"]}
        cab = props.get("cabType")
        if cab and cab not in found.values():
            found[item["id"]] = cab
            if len(found) == count:
                break
    return found


def reversible(host, handle, action, observe=None, max_undo=4):
    """Run one write, observe it, then Undo until the table signature is restored."""
    before = host.table(handle)
    seen_before = observe() if observe else None
    record = {"result": action()}
    record["after"] = host.table(handle)
    if observe:
        record["observedBefore"] = seen_before
        record["observedAfter"] = observe()
    record["changed"] = record["after"] != before or (observe and record["observedAfter"] != seen_before)
    steps = 0
    while steps < max_undo:
        host.undo()
        steps += 1
        restored = host.table(handle)
        if restored == before and (not observe or observe() == seen_before):
            break
    record["undoSteps"] = steps
    record["restored"] = host.table(handle) == before and (not observe or observe() == seen_before)
    if observe:
        record["observedRestored"] = observe()
    record["before"] = {"rowCount": before["rowCount"], "sig": before["sig"]}
    record["after"] = {"rowCount": record["after"]["rowCount"], "sig": record["after"]["sig"]}
    return record


def writes(host):
    report = {}
    markers = marker_samples(host)
    report["markers"] = {str(k): v for k, v in markers.items()}
    ids = list(markers)
    rows = lambda: data_rows(host, REPORT_TABLE)
    report["reportBaseline"] = rows()

    report["reportPreset"] = reversible(host, REPORT_TABLE, lambda: host.raw("reportPreset", {"id": REPORT_TABLE, "ids": ids}), rows)
    report["reportPresetEmpty"] = reversible(host, REPORT_TABLE, lambda: host.raw("reportPreset", {"id": REPORT_TABLE, "ids": []}), rows)
    report["reportPresetRows"] = reversible(host, REPORT_TABLE, lambda: host.raw("reportPresetRows", {"id": REPORT_TABLE, "rows": [0], "ids": ids[:1]}), rows)
    report["reportTypeFilter"] = reversible(host, REPORT_TABLE, lambda: host.raw("reportTypeFilter", {"id": REPORT_TABLE, "ids": ids[:1], "area": "Document"}), rows)

    heights = lambda: host.table(PLAIN_TABLE)["heights"]
    original = heights()[0]
    report["rowHeightSet"] = reversible(host, PLAIN_TABLE, lambda: host.raw("rowHeightSet", {"id": PLAIN_TABLE, "row": 0, "h": float(original) + 2.5}), heights)
    report["rowDelete"] = reversible(host, PLAIN_TABLE, lambda: host.raw("rowDelete", {"id": PLAIN_TABLE, "count": 1, "start": 2}))
    report["cellBorder"] = reversible(host, PLAIN_TABLE, lambda: host.raw("cellBorder", {"id": PLAIN_TABLE, "row": 0, "col": 0, "side": "Bottom", "weight": 50}))
    report["rowBorder"] = reversible(host, PLAIN_TABLE, lambda: host.raw("rowBorder", {"id": PLAIN_TABLE, "row": 0, "side": "Bottom", "weight": 50}))

    palette = lambda: host.get("cellPalette", {"id": REPORT_TABLE})["textColorValue"]
    report["cellColor"] = reversible(host, REPORT_TABLE, lambda: host.raw("cellColor", {"id": REPORT_TABLE, "row": 2, "col": 0, "mode": "rgb:255,0,0"}), palette)
    report["cellBorderColor"] = reversible(host, REPORT_TABLE, lambda: host.raw("cellColor", {"id": REPORT_TABLE, "row": 2, "col": 0, "mode": "rgb:0,0,255", "kind": "border:Bottom"}))

    line_color = lambda: next(p["value"] for p in host.get("getProperties", {"id": LINE})["props"] if p["name"] == "Color")
    report["entityColor"] = reversible(host, REPORT_TABLE, lambda: host.raw("entityColor", {"id": LINE, "mode": "rgb:0,128,255"}), line_color)

    report["invokeRect"] = reversible(host, REPORT_TABLE, lambda: host.raw("invokeRect", {"id": REPORT_TABLE, "method": "Regroup", "row": 1, "col": 0}), rows)
    report["regen"] = reversible(host, REPORT_TABLE, lambda: host.raw("regen", {"id": REPORT_TABLE}), rows)

    clone = call(f"{host.cad}/entity/{LINE:X}/copy", {})
    clone_id = int(clone["handle"], 16)
    # Для отсутствующего handle getObject отвечает ok с className "?".
    exists = lambda: host.raw("getObject", {"id": clone_id, "props": False}).get("value", {}).get("className") not in (None, "?")
    erase = {"clone": clone, "existsBefore": exists(), "result": host.raw("objectErase", {"id": clone_id})}
    erase["existsAfter"] = exists()
    if erase["existsAfter"]:
        erase["cleanup"] = call(f"{host.cad}/entity/{clone['handle']}", method="DELETE")
    report["objectErase"] = erase
    return report


UNKNOWN_DXF = ["POLYLINE", "SOLID", "TRACE", "LEADER", "OLE2FRAME", "VIEWPORT"]


def kinds(host, per_type=3):
    """Read-only: entityKind for entities the CAD bridge reports as type=Unknown."""
    samples = {}
    for dxf in UNKNOWN_DXF:
        found = call(f"{host.cad}/selection/select", {"entity_type": dxf, "max_count": 200})
        handles = [int(item["handle"], 16) for item in found.get("entities", [])]
        read = []
        for handle in handles:
            result = host.raw("entityKind", {"id": handle, "maxVertices": 50})
            if dxf == "POLYLINE" and result.get("value", {}).get("kind") != "PolyFaceMesh":
                continue
            read.append(result)
            if len(read) == per_type:
                break
        samples[dxf] = {"selected": len(handles), "read": read}
    markers = host.get("findObjects", {"kind": "marker"})["objects"][:per_type]
    samples["IMPCURVE"] = {"read": [host.raw("entityKind", {"id": item["id"]}) for item in markers]}
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["inventory", "writes", "kinds"])
    parser.add_argument("--api", default="http://127.0.0.1:8734/api")
    parser.add_argument("--cad", default="http://localhost:5080/api")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    host = Host(args.api, args.cad)
    host.guard()
    report = {"document": host.path, "step": args.step}
    if args.step == "inventory":
        report["tables"] = inventory(host)
    elif args.step == "kinds":
        report["kinds"] = kinds(host)
    else:
        report.update(writes(host))
        host.guard()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"step": args.step, "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
