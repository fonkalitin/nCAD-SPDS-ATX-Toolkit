"""Generate evidence-backed ATX issues from a read-only marker snapshot."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from workflow import POLICY

REVIEW_STATUS = POLICY["cross_document_conflict"]["default_status"]


def fields(record):
    return {f["name"]: str(f.get("value") or "").strip()
            for f in record["value"]["markerFields"]}


def analyze(records, document_name):
    issues = []
    cables = defaultdict(list)
    for record in records:
        obj_id = record["index"]["id"]
        data = fields(record)
        for slot in range(1, 6):
            if not data.get(f"codeMat{slot}"):
                continue
            prefix = data.get(f"MaterialPos{slot}Prefix")
            position = data.get(f"MaterialPos{slot}")
            shown = data.get(f"MatPos{slot}")
            if prefix and position and shown and shown != f"{prefix}.{position}":
                issues.append({
                    "id": f"Q07-{obj_id}-{slot}", "rule_id": "Q07", "status": "open",
                    "title": f"Позиция {prefix}.{position} показана как {shown}",
                    "object_ids": [obj_id],
                    "evidence": {"slot": slot, "material_code": data[f"codeMat{slot}"],
                                 "source_position": f"{prefix}.{position}", "display_position": shown,
                                 "display_line": data.get(f"MaterialPos{slot}AndSep")},
                })
        name = data.get("cableFullName")
        length = data.get("cabL")
        if name and length:
            role = "instrument" if data.get("KIPpos") else "cable" if data.get("CabName") else None
            if role:
                cables[name].append({"id": obj_id, "length": length, "role": role,
                                     "wire1": data.get("wire1")})

    for name, entries in sorted(cables.items()):
        instruments = [(e["id"], e["length"]) for e in entries if e["role"] == "instrument"]
        cable_markers = [(e["id"], e["length"]) for e in entries if e["role"] == "cable"]
        if not instruments or not cable_markers:
            continue
        lengths = {l for _, l in instruments + cable_markers}
        # Generic cable labels can intentionally be reused across several circuits.
        if len(lengths) > 1 and name not in set(POLICY["identity"]["ambiguous_cable_marks_excluded_from_one_cable_length_rule"]):
            issues.append({
                "id": "C02-" + name, "rule_id": "C02", "status": REVIEW_STATUS,
                "title": f"Противоречащие длины кабеля {name}: {', '.join(sorted(lengths))} м",
                "object_ids": sorted(e["id"] for e in entries),
                "evidence": {"unit": "m", "instrument_markers": instruments,
                             "cable_markers": cable_markers, "reason_for_review":
                             "Сверить участки трассы, запас и кабельный журнал"},
            })
        instrument_wires = [(e["id"], e["wire1"]) for e in entries if e["role"] == "instrument" and e["wire1"]]
        cable_wires = [(e["id"], e["wire1"]) for e in entries if e["role"] == "cable" and e["wire1"]]
        if instrument_wires and cable_wires and {w for _, w in instrument_wires}.isdisjoint(w for _, w in cable_wires):
            issues.append({
                "id": "C03-" + name, "rule_id": "C03", "status": REVIEW_STATUS,
                "title": f"Разные обозначения первой жилы кабеля {name}",
                "object_ids": sorted({i for i, _ in instrument_wires + cable_wires}),
                "evidence": {"instrument_wire1": instrument_wires, "cable_wire1": cable_wires,
                             "reason_for_review": "Проверить, является ли номер TE1 локальным именем клеммы"},
            })
    return {"document_name": document_name, "source": "marker.jsonl (частичный снимок)",
            "issues": sorted(issues, key=lambda x: x["id"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("marker_jsonl", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--document-name", default="example_atx.dwg")
    parser.add_argument("--index", type=Path, help="findObjects index for marker coverage")
    args = parser.parse_args()
    records = [json.loads(line) for line in args.marker_jsonl.open(encoding="utf-8")]
    result = analyze(records, args.document_name)
    digest = hashlib.sha256()
    with args.marker_jsonl.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    expected = None
    if args.index:
        expected = sum(item.get("kind") == "marker" for item in json.loads(args.index.read_text(encoding="utf-8")))
    result["snapshot"] = {"file": str(args.marker_jsonl), "sha256": digest.hexdigest(),
                          "read_markers": len(records), "indexed_markers": expected,
                          "complete": expected is not None and len(records) == expected}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"issues": len(result["issues"]), "rules": {
        key: sum(i["rule_id"] == key for i in result["issues"]) for key in ("Q07", "C02", "C03")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
