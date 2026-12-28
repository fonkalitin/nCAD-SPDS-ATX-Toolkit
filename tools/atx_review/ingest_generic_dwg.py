"""Normalize inspected ordinary DWG entities into cautious ATX observations."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


TAG = re.compile(r"(?:[A-Z]{2,4}|JBAI|JBD|JBI)[-]?\d{2,5}(?:-\d+)?", re.I)
CABLE = re.compile(r"C-[A-Z0-9-]+", re.I)


def candidate(text):
    text = (text or "").strip().upper()
    if CABLE.fullmatch(text):
        return "Cable", text
    if TAG.fullmatch(text):
        return "JunctionBox" if text.startswith(("JBAI", "JBD", "JBI")) else "KipPosition", text
    return None


def ingest(snapshot):
    document = snapshot["document_name"]
    records = snapshot["inspected_entities"]
    observations, unresolved = [], []
    seen = set()
    for entity in records:
        ref = entity.get("ref") or {}
        handle = ref.get("handle")
        if not handle or handle in seen:
            raise ValueError("each inspected entity needs a unique handle")
        seen.add(handle)
        kind = entity.get("type", "Unknown")
        geometry = entity.get("geometry") or {}
        layer = (entity.get("layer") or {}).get("name")
        source = {"document": document, "handle": handle, "type": kind, "layer": layer,
                  "bridge_document_id": ref.get("document_id")}
        if kind in ("Text", "MText"):
            text = geometry.get("text") if kind == "Text" else geometry.get("plain_text")
            result = candidate(text)
            if result:
                schema_ref, value = result
                observations.append({"schema_ref": schema_ref, "candidate_key": f"{schema_ref}:{value}",
                                     "identity_status": "unconfirmed_text_label", "source": source,
                                     "observed_text": text, "evidence_strength": "text_pattern_only",
                                     "method": "exact_text_pattern"})
            else:
                unresolved.append({"source": source, "reason": "text_not_entity_tag", "text": text})
        elif kind == "BlockReference":
            attrs = entity.get("inspected_attributes")
            if not isinstance(attrs, dict):
                unresolved.append({"source": source, "reason": "block_attributes_not_inspected"})
                continue
            matched = False
            for key in ("POS", "POSITION", "TAG", "CABLE", "CABLE_TAG"):
                if key not in attrs:
                    continue
                result = candidate(str(attrs[key]))
                if result:
                    schema_ref, value = result
                    observations.append({"schema_ref": schema_ref, "candidate_key": f"{schema_ref}:{value}",
                                         "identity_status": "unconfirmed_block_attribute", "source": source,
                                         "attribute": key, "observed_text": attrs[key],
                                         "evidence_strength": "explicit_attribute",
                                         "method": "explicit_block_attribute"})
                    matched = True
            if not matched:
                unresolved.append({"source": source, "reason": "no_recognized_block_attribute"})
        else:
            unresolved.append({"source": source, "reason": "no_semantic_adapter_for_type"})
    total = snapshot.get("total_query_count")
    complete = snapshot.get("query_complete") is True and total == len(records)
    return {
        "model_family": "ATX_FullObjectModel", "model_version": "7.3.0",
        "source_artifact": {"document_name": document, "channel": "ordinary_dwg", "query_complete": snapshot.get("query_complete"),
                            "total_query_count": total, "inspected_count": len(records), "complete": complete},
        "semantics": {"candidate_only": True, "missing_attribute": "not observed; not evidence of absence",
                      "comparison_with_spds": "same schema_ref, weaker extraction evidence",
                      "numeric_confidence_calibrated": False},
        "observations": observations,
        "unresolved": unresolved,
        "coverage": {"recognized_observations": len(observations), "unresolved_entities": len(unresolved),
                     "uninspected_entities": max(0, total - len(records)) if isinstance(total, int) else None,
                     "by_type": dict(Counter(entity.get("type", "Unknown") for entity in records))},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="JSON with document_name, query_complete, total_query_count, inspected_entities")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = json.loads(args.snapshot.read_text(encoding="utf-8"))
    result = ingest(source)
    result["source_artifact"]["sha256"] = hashlib.sha256(args.snapshot.read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["coverage"], ensure_ascii=False))


if __name__ == "__main__":
    main()
