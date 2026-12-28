"""Клиент /api/svpNative (PRPR_APISTART_NC/src/SvpNativeProbe.cs): объекты СПДС из БД элементов на лист.

    python tools/spds_db/svp_native.py --document NAME.dwg STEP [key=value ...] [--out OUT.json]

Шаги: group (mcsuid, x, y, placeFlags), groupparts (mcsuid, x, y, keepGroup; без запроса точки),
groupbin, param, marker, table, trace (mcsuid, points, start, end,
placer), connector (mcsuid, points), connect (trace, connector), inspect (id), describe (type);
таблицы-отчёты: reportdump (id), reportobjects (id, row), reportarea (id, ids, area), reportpreset (id, ids),
reportrebuild (id).
Значение key=value разбирается как JSON, если получается: points=[[0,0],[50,0]] placer=true.
Запись идёт только в документ --document, и только если он активный.
"""
import argparse
import json
import urllib.request
from pathlib import Path


def call(body, url="http://127.0.0.1:8734/api/svpNative"):
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json; charset=utf-8"})
    return json.loads(urllib.request.urlopen(req, timeout=300).read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", required=True)
    ap.add_argument("--out")
    ap.add_argument("step")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    body = {"step": a.step, "document": a.document}
    for kv in a.args:
        k, v = kv.split("=", 1)
        try:
            body[k] = json.loads(v)
        except ValueError:
            body[k] = v
    res = call(body)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
