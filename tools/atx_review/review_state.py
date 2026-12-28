"""Keep expert decisions across repeated ATX validation snapshots."""

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from workflow import OPEN_STATUSES, load_issues


def now():
    return datetime.now(timezone.utc).isoformat()


def signature(issue):
    evidence = {"object_ids": issue["object_ids"], "evidence": issue.get("evidence")}
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def merge(fresh, previous):
    if fresh["document_name"].casefold() != previous["document_name"].casefold():
        raise ValueError("cannot merge reviews for different documents")
    old = {issue["id"]: issue for issue in previous["issues"]}
    result = {key: value for key, value in fresh.items() if key != "issues"}
    result["issues"] = []
    result["archived_issues"] = list(previous.get("archived_issues", []))
    for issue in fresh["issues"]:
        item = dict(issue)
        item["evidence_sha256"] = signature(item)
        prior = old.pop(item["id"], None)
        if prior:
            item["history"] = list(prior.get("history", []))
            if prior.get("evidence_sha256", signature(prior)) == item["evidence_sha256"]:
                item["status"] = prior["status"]
                if prior.get("decision"):
                    item["decision"] = prior["decision"]
            else:
                item["status"] = "needs_review"
                item["history"].append({"at": now(), "event": "evidence_changed",
                                        "previous_evidence_sha256": prior.get("evidence_sha256", signature(prior))})
        result["issues"].append(item)
    for issue in old.values():
        archived = dict(issue)
        archived["archive_reason"] = "not_reproduced_in_new_snapshot"
        archived["archived_at"] = now()
        result["archived_issues"].append(archived)
    return result


def decide(data, issue_id, status, actor, reason):
    if status not in OPEN_STATUSES | {"resolved", "dismissed"}:
        raise ValueError("invalid status")
    issue = next((item for item in data["issues"] if item["id"] == issue_id), None)
    if issue is None:
        raise ValueError("unknown issue id")
    if not actor.strip() or not reason.strip():
        raise ValueError("actor and reason required")
    event = {"at": now(), "actor": actor.strip(), "from": issue["status"],
             "to": status, "reason": reason.strip(), "evidence_sha256": signature(issue)}
    issue.setdefault("history", []).append(event)
    issue["status"] = status
    issue["evidence_sha256"] = signature(issue)
    issue["decision"] = event
    return data


def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    merge_cmd = sub.add_parser("merge")
    merge_cmd.add_argument("fresh", type=Path)
    merge_cmd.add_argument("previous", type=Path)
    merge_cmd.add_argument("output", type=Path)
    decision_cmd = sub.add_parser("decide")
    decision_cmd.add_argument("issues", type=Path)
    decision_cmd.add_argument("issue_id")
    decision_cmd.add_argument("status", choices=sorted(OPEN_STATUSES | {"resolved", "dismissed"}))
    decision_cmd.add_argument("--actor", required=True)
    decision_cmd.add_argument("--reason", required=True)
    args = parser.parse_args()
    if args.command == "merge":
        result = merge(load_issues(args.fresh), load_issues(args.previous))
        write_atomic(args.output, result)
    else:
        result = decide(load_issues(args.issues), args.issue_id, args.status, args.actor, args.reason)
        write_atomic(args.issues, result)
    print(json.dumps({"issues": len(result["issues"]), "unresolved":
                      sum(i["status"] in OPEN_STATUSES for i in result["issues"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
