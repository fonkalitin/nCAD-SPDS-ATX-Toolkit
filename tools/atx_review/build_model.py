"""Map a partial SPDS marker snapshot to observations of the ATX v7.3 model."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from analyze_snapshot import fields


def number(value):
    try:
        return float(Decimal(value.replace(",", ".")))
    except (InvalidOperation, AttributeError):
        return None


def tag_value(value):
    value = (value or "").strip()
    if value.startswith("{\\rtf"):
        tags = re.findall(r"\b[A-Z]{2,4}[-]?\d+(?:-\d+)?\b", value)
        return tags[0] if len(set(tags)) == 1 else None
    return value or None


def build(records, document_name, indexed_markers=None, sheets=None, format_ids=None):
    positions = defaultdict(list)
    boxes = defaultdict(list)
    cables = defaultdict(list)
    relations = set()
    representations = []
    bounds_by_id = {}
    for record in records:
        ident = record["index"]["id"]
        bounds_by_id[ident] = record["value"].get("bounds")
        data = fields(record)
        ref = {"document": document_name, "spds_object_id": ident,
               "class": record["index"].get("className")}
        marker_type = data.get("MarkerType", "")
        tag, mark = tag_value(data.get("KIPpos")), data.get("cableFullName")
        role = None
        schema_ref = "KipPosition"
        if marker_type == "КИПиА на схеме внешних":
            role = "external_wiring_device"
        elif marker_type.startswith("Провода КИПиА на схеме внешних"):
            role = "external_wiring_wire"
        elif marker_type == "Выноска КИПиА на плане":
            role, tag = "plan_callout", tag_value(data.get("pos"))
        elif marker_type == "Выноска КИПиА на плане для коробок":
            role, tag, schema_ref = "plan_junction_box", tag_value(data.get("pos")), "JunctionBox"
        elif marker_type == "КИП-ОЛ-JB":
            role, tag, schema_ref = "inquiry_sheet_junction_box", tag_value(data.get("pos")), "JunctionBox"
        elif marker_type.startswith("КИП-ОЛ-") and marker_type != "КИП-ОЛ-CS":
            role, tag = "inquiry_sheet_form", tag_value(data.get("pos"))
        if role and tag:
            representations.append({"schema_ref": schema_ref, "candidate_key": f"{schema_ref}:{tag}",
                                    "role": role, "source": ref, "sheet_id": None,
                                    "mentioned_cables": [data[f"cabName{n}"] for n in range(1, 11) if data.get(f"cabName{n}")]})
        if tag:
            target = boxes if schema_ref == "JunctionBox" else positions
            target[tag].append({"source": ref, "role": role, "raw": {
                key: data.get(key) for key in ("KIPpos", "pos", "KIPparam", "KIPasu", "signalType", "cableFullName", "cabL")
                if data.get(key)}})
        if mark:
            cables[mark].append({"source": ref, "role": "instrument" if tag else "cable" if data.get("CabName") else "other",
                                 "length_m": number(data.get("cabL")), "raw": {
                                     key: data.get(key) for key in ("CabName", "cableFullName", "cabL", "wire1", "wire2")
                                     if data.get(key)}})
        if tag and mark and schema_ref == "KipPosition":
            relations.add((tag, mark, ident))

    entities = []
    for tag, observations in sorted(positions.items()):
        entities.append({"schema_ref": "KipPosition", "candidate_key": f"KipPosition:{tag}",
                         "identity_status": "candidate_group_by_tag", "properties": {"tag": tag},
                         "observations": observations})
    for tag, observations in sorted(boxes.items()):
        entities.append({"schema_ref": "JunctionBox", "candidate_key": f"JunctionBox:{tag}",
                         "identity_status": "candidate_group_by_tag", "properties": {"tag": tag},
                         "observations": observations})
    for mark, observations in sorted(cables.items()):
        lengths = sorted({o["length_m"] for o in observations if o["length_m"] is not None})
        props = {"mark": mark}
        if len(lengths) == 1:
            props["length"] = lengths[0]
        entities.append({"schema_ref": "Cable", "candidate_key": f"Cable:{mark}",
                         "identity_status": "candidate_group_by_mark", "properties": props,
                         "observed_length_values_m": lengths, "observations": observations})
    position_tags = set(positions)
    te_tt_candidates = [{"primary": f"KipPosition:{tag}",
                         "expected_secondary": f"KipPosition:TT{tag[2:]}",
                         "secondary_observed": "TT" + tag[2:] in position_tags,
                         "status": "candidate_only" if "TT" + tag[2:] in position_tags else "needs_review"}
                        for tag in sorted(position_tags) if tag.startswith("TE")]
    sheet_counts = {"catalog_count": 0, "assigned_representations": 0,
                    "unassigned_representations": len(representations), "ambiguous_representations": 0}
    if sheets is not None:
        if format_ids is None or any(sheet["id"] not in format_ids for sheet in sheets):
            raise ValueError("sheet catalog IDs must be verified against the format index")
        sheet_counts["catalog_count"] = len(sheets)
        sheet_counts["unassigned_representations"] = 0
        for sheet in sheets:
            if "АТХ" in sheet.get("des", ""):
                entities.append({"schema_ref": "Document", "candidate_key": f"Document:{sheet['id']}",
                                 "identity_status": "source_format_id", "designation": sheet["des"],
                                 "properties": {"id": str(sheet["id"]), "mark": "АТХ",
                                                "sheet_number": sheet.get("sheet", ""),
                                                "sheet_name": sheet.get("title", ""),
                                                "format": sheet.get("fmt", ""), "file_path": document_name},
                                 "source_format_id": sheet["id"]})
        for representation in representations:
            bounds = bounds_by_id.get(representation["source"]["spds_object_id"])
            if not bounds:
                sheet_counts["unassigned_representations"] += 1
                continue
            x, y = bounds["cx"], bounds["cy"]
            matches = [sheet for sheet in sheets if sheet["box"][0] <= x <= sheet["box"][2]
                       and sheet["box"][1] <= y <= sheet["box"][3]]
            if len(matches) == 1:
                sheet = matches[0]
                representation["sheet_id"] = sheet["id"]
                representation["sheet_number"] = sheet.get("sheet")
                representation["sheet_designation"] = sheet.get("des")
                if "АТХ" in sheet.get("des", ""):
                    representation["document_key"] = f"Document:{sheet['id']}"
                sheet_counts["assigned_representations"] += 1
            else:
                sheet_counts["unassigned_representations"] += 1
                if len(matches) > 1:
                    sheet_counts["ambiguous_representations"] += 1
    return {
        "model_family": "ATX_FullObjectModel", "model_version": "7.3.0",
        "model_source": "PRPR_ATX/docs/atx_ontology/ATX_FullObjectModel_ver7.3.0.json",
        "source_artifact": {"document_name": document_name, "read_marker_count": len(records),
                            "indexed_marker_count": indexed_markers,
                            "complete": indexed_markers is not None and len(records) == indexed_markers},
        "semantics": {"entity_identity": "candidate only; tag collisions require review",
                      "spds_object_id": "source reference, not stable entity UID",
                      "missing_attribute": "not observed; not evidence of absence"},
        "entities": entities,
        "representations": representations,
        "representation_coverage": {"status": "not_evaluated", "reason":
                                    "All marker records and complete sheet coverage are required for M03/M04",
                                    **sheet_counts},
        "pairing_diagnostics": {"rule_id": "I02", "status": "not_evaluated",
                                "reason": "Tag suffix match is a candidate, not a confirmed native relation",
                                "te_tt_candidates": te_tt_candidates},
        "relations": [{"type": "connected_via_cable", "from": f"KipPosition:{tag}",
                       "to": f"Cable:{mark}", "source_spds_object_id": ident}
                      for tag, mark, ident in sorted(relations)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("marker_jsonl", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--tables-inventory", type=Path, help="metadata only; no specification rows")
    parser.add_argument("--sheets", type=Path, help="format bounds and titles, verified by --index")
    parser.add_argument("--document-name", default="example_atx.dwg")
    args = parser.parse_args()
    records = [json.loads(line) for line in args.marker_jsonl.open(encoding="utf-8")]
    expected = None
    format_ids = None
    if args.index:
        index = json.loads(args.index.read_text(encoding="utf-8"))
        expected = sum(item.get("kind") == "marker" for item in index)
        format_ids = {item["id"] for item in index if item.get("kind") == "format"}
    sheets = json.loads(args.sheets.read_text(encoding="utf-8")) if args.sheets else None
    result = build(records, args.document_name, expected, sheets, format_ids)
    digest = hashlib.sha256()
    with args.marker_jsonl.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    result["source_artifact"]["sha256"] = digest.hexdigest()
    if args.sheets:
        result["source_artifact"]["sheet_catalog_sha256"] = hashlib.sha256(args.sheets.read_bytes()).hexdigest()
    if args.tables_inventory:
        inventory = json.loads(args.tables_inventory.read_text(encoding="utf-8"))
        result["table_catalog"] = {
            "source": str(args.tables_inventory),
            "sha256": hashlib.sha256(args.tables_inventory.read_bytes()).hexdigest(),
            "same_revision_as_marker_snapshot": "unverified",
            "content_status": "metadata_only",
            "table_count": len(inventory["tables"]),
            "row_count_total": sum(row.get("rowCount", 0) for row in inventory["tables"]),
            "tables": [{"spds_object_id": row["id"], "row_count": row["rowCount"],
                        "sections": row.get("sections", {})} for row in inventory["tables"]],
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"entities": len(result["entities"]), "representations": len(result["representations"]),
                      "relations": len(result["relations"]), "tables_metadata": result.get("table_catalog", {}).get("table_count", 0),
                      "complete": result["source_artifact"]["complete"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
