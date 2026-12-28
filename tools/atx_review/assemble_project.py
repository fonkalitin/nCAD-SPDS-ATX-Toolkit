"""Assemble structured SPDS and ordinary DWG observations without resolving identity."""

import argparse
import json
from collections import defaultdict
from pathlib import Path


def assemble(project_id, spds_models=(), generic_models=()):
    if not project_id.strip():
        raise ValueError("project_id is required")
    grouped = defaultdict(lambda: {"schema_ref": None, "properties": {}, "observations": [], "channels": set()})
    sources = []
    relations = []
    for model in spds_models:
        if model.get("model_version") != "7.3.0":
            raise ValueError("unsupported SPDS model version")
        source = model["source_artifact"]
        sources.append({"channel": "spds_structured", **source})
        relations.extend(model.get("relations", []))
        for entity in model["entities"]:
            key = entity["candidate_key"]
            target = grouped[key]
            if target["schema_ref"] and target["schema_ref"] != entity["schema_ref"]:
                raise ValueError(f"schema collision for {key}")
            target["schema_ref"] = entity["schema_ref"]
            target["channels"].add("spds_structured")
            target["properties"].update(entity.get("properties", {}))
            target["observations"].extend({"channel": "spds_structured", **row}
                                          for row in entity.get("observations", []))
    generic_unresolved = []
    for model in generic_models:
        if model.get("model_version") != "7.3.0":
            raise ValueError("unsupported ordinary DWG model version")
        sources.append({"channel": "ordinary_dwg", **model["source_artifact"],
                        "coverage": model.get("coverage")})
        generic_unresolved.extend(model.get("unresolved", []))
        for row in model.get("observations", []):
            key = row["candidate_key"]
            target = grouped[key]
            if target["schema_ref"] and target["schema_ref"] != row["schema_ref"]:
                raise ValueError(f"schema collision for {key}")
            target["schema_ref"] = row["schema_ref"]
            target["channels"].add("ordinary_dwg")
            target["observations"].append({"channel": "ordinary_dwg", **row})
    entities = []
    for key, value in sorted(grouped.items()):
        entities.append({"candidate_key": key, "schema_ref": value["schema_ref"],
                         "identity_status": "unconfirmed_cross_channel_candidate",
                         "properties": value["properties"], "channels": sorted(value["channels"]),
                         "observations": value["observations"]})
    return {
        "project_id": project_id, "model_family": "ATX_FullObjectModel", "model_version": "7.3.0",
        "identity_policy": "same candidate key groups observations; it does not prove one physical entity",
        "sources": sources, "entities": entities, "relations": relations,
        "unresolved_generic_entities": generic_unresolved,
        "coverage": {"source_count": len(sources), "candidate_entity_count": len(entities),
                     "cross_channel_candidates": sum(len(entity["channels"]) > 1 for entity in entities),
                     "incomplete_sources": sum(source.get("complete") is not True for source in sources),
                     "generic_unresolved_count": len(generic_unresolved),
                     "generic_uninspected_count": sum((source.get("coverage") or {}).get("uninspected_entities") or 0
                                                      for source in sources if source["channel"] == "ordinary_dwg")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--spds", type=Path, action="append", default=[])
    parser.add_argument("--generic", type=Path, action="append", default=[])
    args = parser.parse_args()
    if not args.spds and not args.generic:
        parser.error("at least one --spds or --generic source is required")
    read = lambda paths: [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    result = assemble(args.project_id, read(args.spds), read(args.generic))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["coverage"], ensure_ascii=False))


if __name__ == "__main__":
    main()
