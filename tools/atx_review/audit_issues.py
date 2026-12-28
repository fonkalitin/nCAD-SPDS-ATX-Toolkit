"""Independently audit Q07/C02/C03 issue evidence against raw marker records."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path


POLICY = json.loads(Path(__file__).with_name("review_policy.json").read_text(encoding="utf-8"))


def field_map(record):
    return {entry["name"]: str(entry.get("value") or "").strip()
            for entry in record["value"]["markerFields"]}


def expected_observations(records):
    expected = {}
    grouped = defaultdict(lambda: {"instrument": [], "cable": []})
    for record in records:
        obj_id = record["index"]["id"]
        values = field_map(record)
        for slot in range(1, 6):
            code = values.get(f"codeMat{slot}")
            prefix = values.get(f"MaterialPos{slot}Prefix")
            number = values.get(f"MaterialPos{slot}")
            display = values.get(f"MatPos{slot}")
            if code and prefix and number and display and display != prefix + "." + number:
                expected[f"Q07-{obj_id}-{slot}"] = {
                    "object_ids": [obj_id],
                    "source_position": prefix + "." + number,
                    "display_position": display,
                    "material_code": code,
                }
        cable = values.get("cableFullName")
        length = values.get("cabL")
        wire = values.get("wire1")
        kind = "instrument" if values.get("KIPpos") else "cable" if values.get("CabName") else None
        if cable and length and kind:
            grouped[cable][kind].append((obj_id, length, wire))

    ambiguous = set(POLICY["identity"]["ambiguous_cable_marks_excluded_from_one_cable_length_rule"])
    for cable, roles in grouped.items():
        instruments, cable_markers = roles["instrument"], roles["cable"]
        if not instruments or not cable_markers:
            continue
        lengths = {row[1] for row in instruments + cable_markers}
        if len(lengths) > 1 and cable not in ambiguous:
            expected["C02-" + cable] = {
                "object_ids": sorted(row[0] for row in instruments + cable_markers),
                "instrument_markers": sorted((row[0], row[1]) for row in instruments),
                "cable_markers": sorted((row[0], row[1]) for row in cable_markers),
            }
        left = sorted((row[0], row[2]) for row in instruments if row[2])
        right = sorted((row[0], row[2]) for row in cable_markers if row[2])
        if left and right and {row[1] for row in left}.isdisjoint(row[1] for row in right):
            expected["C03-" + cable] = {
                "object_ids": sorted({row[0] for row in left + right}),
                "instrument_wire1": left,
                "cable_wire1": right,
            }
    return expected


def issue_facts(issue):
    evidence = issue.get("evidence") or {}
    result = {"object_ids": sorted(issue.get("object_ids", []))}
    if issue["rule_id"] == "Q07":
        for key in ("source_position", "display_position", "material_code"):
            result[key] = evidence.get(key)
    elif issue["rule_id"] == "C02":
        for key in ("instrument_markers", "cable_markers"):
            result[key] = sorted(tuple(row) for row in evidence.get(key, []))
    elif issue["rule_id"] == "C03":
        for key in ("instrument_wire1", "cable_wire1"):
            result[key] = sorted(tuple(row) for row in evidence.get(key, []))
    return result


def audit(records, reported, snapshot_sha256=None, indexed_markers=None):
    expected = expected_observations(records)
    supported = {"Q07", "C02", "C03"}
    confirmed, mismatch, absent, unsupported = [], [], [], []
    seen = set()
    for issue in reported["issues"]:
        if issue["rule_id"] not in supported:
            unsupported.append(issue["id"])
            continue
        seen.add(issue["id"])
        if issue["id"] not in expected:
            absent.append(issue["id"])
        elif issue_facts(issue) == expected[issue["id"]]:
            confirmed.append(issue["id"])
        else:
            mismatch.append(issue["id"])
    source_hash = (reported.get("snapshot") or {}).get("sha256")
    return {
        "coverage": {"read_markers": len(records), "indexed_markers": indexed_markers,
                     "complete": indexed_markers is not None and len(records) == indexed_markers,
                     "snapshot_matches_report": source_hash == snapshot_sha256 if source_hash and snapshot_sha256 else None},
        "confirmed": sorted(confirmed), "evidence_mismatch": sorted(mismatch),
        "not_reproduced": sorted(absent), "missing_issues": sorted(set(expected) - seen),
        "unsupported_rules": sorted(unsupported),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("marker_jsonl", type=Path)
    parser.add_argument("issues_json", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    records = [json.loads(line) for line in args.marker_jsonl.open(encoding="utf-8")]
    report = json.loads(args.issues_json.read_text(encoding="utf-8"))
    digest = hashlib.sha256(args.marker_jsonl.read_bytes()).hexdigest()
    indexed = None
    if args.index:
        indexed = sum(row.get("kind") == "marker" for row in json.loads(args.index.read_text(encoding="utf-8")))
    result = audit(records, report, digest, indexed)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)
    if result["evidence_mismatch"] or result["not_reproduced"] or result["missing_issues"] or result["coverage"]["snapshot_matches_report"] is False:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
