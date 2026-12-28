"""Inventory every object visible to the SPDS host in the active drawing."""

import argparse
from collections import Counter
import json
from pathlib import Path
from urllib.request import Request, urlopen


def post(base, route, payload):
    request = Request(
        f"{base}/{route}",
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        {"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=120) as response:
        result = json.load(response)
    if result.get("ok") is not True:
        raise RuntimeError(f"{route}: {result.get('error', result)}")
    return result["value"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8734/api")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.api.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("API must be local")
    objects = post(args.api, "findObjects", {})["objects"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    errors = 0
    with args.output.open("w", encoding="utf-8") as stream:
        for item in objects:
            key = (item.get("kind"), item.get("className"))
            counts[key] += 1
            try:
                detail = post(args.api, "getObject", {"id": item["id"]})
                record = {"index": item, "detail": detail}
            except Exception as exc:
                errors += 1
                record = {"index": item, "error": str(exc)}
            stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    summary = {
        "objects": len(objects),
        "errors": errors,
        "types": [
            {"kind": kind, "className": name, "count": count}
            for (kind, name), count in counts.most_common()
        ],
    }
    args.output.with_suffix(".summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"objects": len(objects), "types": len(counts), "errors": errors}))


if __name__ == "__main__":
    main()
