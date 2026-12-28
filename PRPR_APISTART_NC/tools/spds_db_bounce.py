# -*- coding: utf-8 -*-
"""POST /api/spdsDbBounce — сброс кэша БД элементов СПДС (без командной строки NC).

Usage:
  python spds_db_bounce.py
  python spds_db_bounce.py --reselect
  python spds_db_bounce.py --db pgsql:localhost:nspds240 --alt pgsql:localhost:nspds99
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:8734"


def call(base: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    p = argparse.ArgumentParser(description="SPDS DB bounce/reselect via PRPR_APISTART_NC API")
    p.add_argument("--base", default=DEFAULT_BASE)
    p.add_argument("--db", default=None, help="target DB string (default nspds240 / env)")
    p.add_argument("--alt", default=None, help="bounce alt DB (default nspds230 / env)")
    p.add_argument("--reselect", action="store_true", help="only SetParam(target), no bounce")
    args = p.parse_args()

    path = "/api/spdsDbReselect" if args.reselect else "/api/spdsDbBounce"
    body: dict = {}
    if args.db:
        body["db"] = args.db
    if args.alt and not args.reselect:
        body["alt"] = args.alt

    try:
        out = call(args.base, path, body)
    except urllib.error.URLError as ex:
        print(json.dumps({"ok": False, "error": str(ex), "hint": "nanoCAD+API must be up on " + args.base}, ensure_ascii=False))
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
