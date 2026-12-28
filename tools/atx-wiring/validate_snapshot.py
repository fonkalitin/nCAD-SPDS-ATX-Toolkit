"""Validate the orthogonal wiring and unchanged format geometry in an MCP snapshot."""
import argparse
import collections
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def point(p):
    return tuple(round(float(v), 4) for v in p[:2])


def segments(entity):
    g = entity["geometry"]
    if entity["type"] == "Line":
        return [(point(g["start"]), point(g["end"]))]
    if entity["type"] == "Polyline":
        vertices = g["vertices"]
        if any(abs(v.get("bulge", 0)) > 1e-8 for v in vertices):
            return []
        pts = [point(v["point_wcs"]) for v in vertices]
        if g.get("closed") and pts:
            pts.append(pts[0])
        return list(zip(pts, pts[1:]))
    return []


def format_geometry(entities):
    result = []
    for e in entities:
        if e["layer"]["name"] != "СПДС_ФОРМАТЫ" or e["type"] not in ("Line", "Polyline"):
            continue
        segs = segments(e)
        if not segs:
            raise ValueError("Unsupported curved format geometry")
        weight = e["properties"]["lineweight"]["native_value"]
        result.extend((min(a, b), max(a, b), weight) for a, b in segs)
    return sorted(result)


def validate(entities, reference):
    errors = []
    for e in entities:
        if e["layer"]["name"] != "ATX_CIRCUIT":
            continue
        # Closed and sampled polylines describe symbols, not cable routes.
        if e["type"] == "Polyline" and (e["geometry"].get("closed") or len(e["geometry"]["vertices"]) > 4):
            continue
        for a, b in segments(e):
            if a[0] != b[0] and a[1] != b[1]:
                errors.append(f"Diagonal circuit: {e.get('handle', e.get('ref', {}).get('handle', '?'))}")
    actual = json.loads(json.dumps(format_geometry(entities)))
    if actual != reference:
        errors.append("Format or title-block geometry/lineweights differ from the approved reference")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot")
    parser.add_argument("--format-reference", required=True)
    args = parser.parse_args()
    entities = load(args.snapshot)
    errors = validate(entities, load(args.format_reference))
    print(json.dumps({"objects": len(entities), "errors": errors}, ensure_ascii=False))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
