"""Read-only snapshot of SPDS markers and tables in the active probe DWG."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8734/api"
EXPECTED = "example_atx.dwg"
OUT = Path(__file__).resolve().parents[1] / "runtime" / "validation-probe"


def call(route, payload=None):
    req = Request(
        f"{BASE}/{route}",
        data=json.dumps(payload or {}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=30) as response:
        result = json.load(response)
    if not result.get("ok"):
        raise RuntimeError(f"{route}: {result.get('error')}")
    return result["value"]


def check_document():
    path = call("debug")["activeDoc"]
    if Path(path).name != EXPECTED:
        raise RuntimeError(f"Active document changed: {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", default=EXPECTED)
    args = parser.parse_args()
    global EXPECTED
    EXPECTED = args.expected
    path = check_document()
    objects = call("findObjects")["objects"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(objects, ensure_ascii=False), encoding="utf-8")
    counts = {}
    for kind in ("marker", "table", "group", "trace", "note", "format"):
        subset = [obj for obj in objects if obj["kind"] == kind]
        errors = 0
        with (OUT / f"{kind}.jsonl").open("w", encoding="utf-8") as stream:
            for number, item in enumerate(subset):
                if number % 20 == 0:
                    check_document()
                try:
                    route = "getTable" if kind == "table" else "getObject"
                    value = call(route, {"id": item["id"]})
                    record = {"index": item, "value": value}
                except Exception as exc:
                    errors += 1
                    record = {"index": item, "error": str(exc)}
                stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        counts[kind] = {"count": len(subset), "errors": errors}
    check_document()
    (OUT / "summary.json").write_text(
        json.dumps({"document": path, "counts": counts}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
