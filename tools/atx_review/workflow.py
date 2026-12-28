"""Issue-driven ATX review overlay; dry-run unless --apply is passed."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

POLICY = json.loads(Path(__file__).with_name("review_policy.json").read_text(encoding="utf-8"))
if POLICY["visualization"]["mode"] != "transient_overlay" or POLICY["visualization"]["write_entity_color_to_dwg"]:
    raise RuntimeError("review visualization policy must remain non-persistent")
OPEN_STATUSES = set(POLICY["visualization"]["statuses_shown"])


def load_issues(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data.get("document_name"), str) or not isinstance(data.get("issues"), list):
        raise ValueError("document_name and issues are required")
    ids = set()
    for issue in data["issues"]:
        if issue["id"] in ids:
            raise ValueError(f"duplicate issue id: {issue['id']}")
        ids.add(issue["id"])
        if issue["status"] not in OPEN_STATUSES | {"resolved", "dismissed"}:
            raise ValueError(f"unknown status: {issue['status']}")
        if not isinstance(issue.get("object_ids"), list) or not all(isinstance(i, int) and i > 0 for i in issue["object_ids"]):
            raise ValueError(f"invalid object_ids: {issue['id']}")
    return data


def unresolved_ids(data):
    return sorted({obj for issue in data["issues"] if issue["status"] in OPEN_STATUSES for obj in issue["object_ids"]})


class SpdsApi:
    def __init__(self, base="http://127.0.0.1:8734/api"):
        self.base = base.rstrip("/")

    def call(self, route, payload=None):
        req = Request(self.base + "/" + route, data=json.dumps(payload or {}).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=20) as response:
            body = json.load(response)
        if not body.get("ok"):
            raise RuntimeError(body.get("error", "SPDS API error"))
        return body["value"]

    def require_document(self, expected):
        actual = Path(self.call("debug")["activeDoc"]).name
        if actual.lower() != expected.lower():
            raise RuntimeError(f"active document is {actual}; expected {expected}")


def sync(data, api):
    api.require_document(data["document_name"])
    ids = unresolved_ids(data)
    return api.call("reviewOverlaySync", {"ids": ids, "document": data["document_name"]})


def focus(data, issue_id, api):
    issue = next((i for i in data["issues"] if i["id"] == issue_id), None)
    if issue is None:
        raise ValueError(f"issue not found: {issue_id}")
    api.require_document(data["document_name"])
    return api.call("reviewOverlayFocus", {"ids": issue["object_ids"], "document": data["document_name"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issues", type=Path)
    parser.add_argument("--apply", action="store_true", help="sync red review overlay in nanoCAD")
    parser.add_argument("--focus", metavar="ISSUE_ID", help="zoom to one issue (requires --apply)")
    parser.add_argument("--clear", action="store_true", help="clear overlay (requires --apply)")
    args = parser.parse_args()
    data = load_issues(args.issues)
    ids = unresolved_ids(data)
    if not args.apply:
        print(json.dumps({"mode": "dry_run", "document": data["document_name"],
                          "unresolved_issues": sum(i["status"] in OPEN_STATUSES for i in data["issues"]),
                          "object_ids": ids}, ensure_ascii=False))
        return
    api = SpdsApi()
    if args.clear:
        api.require_document(data["document_name"])
        result = api.call("reviewOverlayClear")
    else:
        result = sync(data, api)
        if args.focus:
            result = {"sync": result, "focus": focus(data, args.focus, api)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
