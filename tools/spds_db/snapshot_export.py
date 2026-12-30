#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Экспорт элементов БД СПДС (PostgreSQL nanoCAD) в lossless JSON-снимки.

Формат снимка: spds-db-element-snapshot-v1 — запись Elements + документы Documents
(бинарные Data: base64 в DataBase64 либо hex в DataHex) + ресурсы Resources.
Только чтение (SELECT). Обратная операция — snapshot_restore.py.

    python tools/spds_db/snapshot_export.py 5577592112116068051 --output table.json
    python tools/spds_db/snapshot_export.py --index index.json --out-dir objects/
    python tools/spds_db/snapshot_export.py 5867240038996249724 --data-encoding hex --output mark.json

Параметры БД: --database nspds240 --host localhost --port 5432 --user mclogin
(пароль из PGPASSWORD или --password, по умолчанию mclogin — умолчание установки nanoCAD).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PSQL_CANDIDATES = (
    r"C:\Program Files\Nanosoft\nanoCAD x64 26.0\PGSQL\psql.exe",
    r"C:\Program Files\Nanosoft\nanoCAD x64 24.0\PGSQL\psql.exe",
)

SNAPSHOT_SQL = """SELECT json_build_object(
  'format', 'spds-db-element-snapshot-v1',
  'source', 'pgsql:{host}:{database}',
  'exportedAt', to_char(now(), 'YYYY-MM-DD"T"HH24:MI:SSOF'),
  'element', (SELECT to_jsonb(e) FROM "Elements" e WHERE e."MCSUID"={mcsuid}),
  'documents', COALESCE((SELECT json_agg(
    (to_jsonb(d) - 'Data') || jsonb_build_object(
      'DataBase64', CASE WHEN d."Data" IS NULL THEN NULL ELSE to_jsonb(encode(d."Data", 'base64')) END
    ) ORDER BY d."SystemName")
    FROM "Documents" d JOIN "Elements" e ON e."Counter"=d."Element"
    WHERE e."MCSUID"={mcsuid}), '[]'::json),
  'resources', COALESCE((SELECT json_agg(to_jsonb(r) ORDER BY r."ElementRID")
    FROM "Resources" r JOIN "Elements" e ON e."Counter"=r."Element"
    WHERE e."MCSUID"={mcsuid}), '[]'::json),
  'tables', COALESCE((SELECT json_agg(json_build_object(
      'table', (to_jsonb(t) - 'Element'),
      'columns', COALESCE((SELECT json_agg(to_jsonb(c) - 'TableID' ORDER BY c."Counter")
        FROM "TableColumns" c WHERE c."TableID"=t."Counter"), '[]'::json),
      'rows', COALESCE((SELECT json_agg(to_jsonb(rw) - 'TableID' ORDER BY rw."Counter")
        FROM "TableRows" rw WHERE rw."TableID"=t."Counter"), '[]'::json),
      'values', COALESCE((SELECT json_agg(to_jsonb(v) ORDER BY v."Counter")
        FROM "TableValues" v JOIN "TableColumns" c ON c."Counter"=v."ColumnID"
        WHERE c."TableID"=t."Counter"), '[]'::json)
    ) ORDER BY t."Counter")
    FROM "Tables" t JOIN "Elements" e ON e."Counter"=t."Element"
    WHERE e."MCSUID"={mcsuid}), '[]'::json)
);"""


def find_psql(explicit: str | None = None) -> str:
    for cand in (explicit, os.environ.get("PSQL")):
        if cand and Path(cand).exists():
            return cand
    for cand in PSQL_CANDIDATES:
        if Path(cand).exists():
            return cand
    found = shutil.which("psql")
    if found:
        return found
    raise SystemExit("psql не найден: укажите --psql или переменную окружения PSQL")


def psql_env(args: argparse.Namespace) -> dict:
    env = dict(os.environ)
    env["PGPASSWORD"] = args.password or os.environ.get("PGPASSWORD") or "mclogin"
    env["PGCLIENTENCODING"] = "UTF8"
    return env


def normalize_data_encoding(snapshot: dict, encoding: str) -> dict:
    """По умолчанию документы несут DataBase64; для hex-варианта — DataHex.

    DataHex записывается побайтово с пробелами ("0a 0b 0c"): читаемо и не даёт ложных
    срабатываний текстовых фильтров гигиены на случайных последовательностях hex-цифр.
    """
    if encoding != "hex":
        return snapshot
    for doc in snapshot.get("documents") or []:
        b64 = doc.pop("DataBase64", None)
        if b64 is None:
            doc["DataHex"] = None
        else:
            raw = base64.b64decode(b64)
            doc["DataHex"] = " ".join(f"{b:02x}" for b in raw)
    return snapshot


def export_snapshot(psql: str, args: argparse.Namespace, mcsuid: int, encoding: str) -> dict:
    sql = SNAPSHOT_SQL.format(host=args.host, database=args.database, mcsuid=int(mcsuid))
    proc = subprocess.run(
        [psql, "-h", args.host, "-p", str(args.port), "-U", args.user, "-d", args.database,
         "-v", "ON_ERROR_STOP=1", "-t", "-A", "-c", sql],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=psql_env(args),
    )
    if proc.returncode:
        raise SystemExit(proc.stderr or proc.stdout)
    text = proc.stdout.strip()
    if not text:
        raise SystemExit(f"MCSUID {mcsuid} не найден в {args.database}")
    snapshot = json.loads(text)
    if not snapshot.get("element"):
        raise SystemExit(f"MCSUID {mcsuid} не найден в {args.database}")
    tables = snapshot.get("tables") or []
    snapshot["counts"] = {
        "documents": len(snapshot.get("documents") or []),
        "resources": len(snapshot.get("resources") or []),
        "tables": len(tables),
        "tableColumns": sum(len(t.get("columns") or []) for t in tables),
        "tableRows": sum(len(t.get("rows") or []) for t in tables),
        "tableValues": sum(len(t.get("values") or []) for t in tables),
    }
    return normalize_data_encoding(snapshot, encoding)


def write_snapshot(snapshot: dict, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    el = snapshot.get("element") or {}
    print(json.dumps({
        "output": str(output), "mcsuid": el.get("MCSUID"), "counter": el.get("Counter"),
        **snapshot.get("counts", {}), "bytes": output.stat().st_size,
    }, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Экспорт элементов БД СПДС в JSON-снимки (только чтение).")
    ap.add_argument("mcsuid", nargs="*", type=int, help="MCSUID элементов (или используйте --index)")
    ap.add_argument("--index", type=Path, help="index.json: экспортировать все объекты из карты")
    ap.add_argument("--output", type=Path, help="файл снимка (для одного MCSUID)")
    ap.add_argument("--out-dir", type=Path, help="каталог снимков (для --index или нескольких MCSUID)")
    ap.add_argument("--data-encoding", choices=("base64", "hex"), default="base64",
                    help="как хранить Documents.Data: DataBase64 (по умолчанию) или DataHex")
    ap.add_argument("--database", default="nspds240")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--user", default="mclogin")
    ap.add_argument("--password", default="")
    ap.add_argument("--psql", default="", help="путь к psql.exe")
    args = ap.parse_args(argv)
    if not args.database.replace("_", "").isalnum():
        ap.error("invalid database name")
    psql = find_psql(args.psql)

    if args.index:
        if not args.out_dir:
            ap.error("--index требует --out-dir")
        index = json.loads(args.index.read_text(encoding="utf-8"))
        for obj in index.get("objects") or []:
            mcsuid = int(obj["mcsuid"])
            slug = obj.get("slug") or str(mcsuid)
            snap = export_snapshot(psql, args, mcsuid, args.data_encoding)
            write_snapshot(snap, args.out_dir / f"{slug}__{mcsuid}.database.json")
        return 0
    if not args.mcsuid:
        ap.error("укажите MCSUID или --index")
    if len(args.mcsuid) == 1 and args.output:
        snap = export_snapshot(psql, args, args.mcsuid[0], args.data_encoding)
        write_snapshot(snap, args.output)
        return 0
    if not args.out_dir:
        ap.error("для нескольких MCSUID (без --output) нужен --out-dir")
    for mcsuid in args.mcsuid:
        snap = export_snapshot(psql, args, mcsuid, args.data_encoding)
        write_snapshot(snap, args.out_dir / f"{mcsuid}.database.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
