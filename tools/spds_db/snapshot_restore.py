#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Восстановление элементов БД СПДС (PostgreSQL nanoCAD) из JSON-снимков.

Вход: снимки формата spds-db-element-snapshot-v1 (Elements + Documents с DataBase64
или DataHex + Resources + Tables/TableColumns/TableRows/TableValues), например из
examples/svp/svp_length_autospec/spds_db_templates/.
Восстанавливает элемент в целевой БД: Elements → Documents → Resources → Tables +
TableColumns/TableRows/TableValues (новые Counter из штатных последовательностей,
MCSUID сохраняется, ссылки TableID/ColumnID/RowID переназначаются), при необходимости
создаёт папку по нейтрализованному пути folder_path из index.json (--index) или кладёт
в --folder. Снимки без секции tables (старый экспорт) восстанавливаются без таблиц.

    python tools/spds_db/snapshot_restore.py objects/*.database.json --index index.json --database nspds240
    python tools/spds_db/snapshot_restore.py obj.database.json --folder 1063 --dry-run

Параметры БД: --database nspds240 --host localhost --port 5432 --user mclogin
(пароль из PGPASSWORD или --password, по умолчанию mclogin — умолчание установки nanoCAD).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

PSQL_CANDIDATES = (
    r"C:\Program Files\Nanosoft\nanoCAD x64 26.0\PGSQL\psql.exe",
    r"C:\Program Files\Nanosoft\nanoCAD x64 24.0\PGSQL\psql.exe",
)
ROOT_FOLDER_PARENT = -1
DEFAULT_TIME = "1970-01-01T00:00:00+00:00"


# ---------------------------------------------------------------- SQL helpers (pure, testable)
def sql_str(value) -> str:
    if value is None:
        return "NULL"
    s = str(value)
    if any(ch in s for ch in ("\\", "\r", "\n", "\t")) or any(ord(ch) < 0x20 for ch in s):
        # E-строка: CR/LF/табуляция и обратные слэши экранируются, чтобы psql на Windows
        # (текстовый stdin) не превращал CRLF в LF и не портил RTF/многострочные тексты.
        out = []
        for ch in s:
            if ch == "\\":
                out.append("\\\\")
            elif ch == "'":
                out.append("''")
            elif ch == "\r":
                out.append("\\r")
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\t":
                out.append("\\t")
            elif ord(ch) < 0x20:
                out.append("\\x%02x" % ord(ch))
            else:
                out.append(ch)
        return "E'" + "".join(out) + "'"
    return "'" + s.replace("'", "''") + "'"


def _hex_body(value) -> str | None:
    """bytea из to_jsonb приходит строкой '\\x...' (hex). Возвращает hex без префикса или None."""
    if value is None:
        return None
    s = str(value)
    if s.startswith("\\x"):
        s = s[2:]
    elif s.startswith("0x"):
        s = s[2:]
    if s == "":
        return ""
    if len(s) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in s):
        return s.lower()
    raise ValueError("не hex-строка bytea: " + s[:32])


def sql_bytea_hex(value) -> str:
    h = _hex_body(value)
    if h is None:
        return "NULL::bytea"
    if h == "":
        return "''::bytea"
    return "decode('" + h + "', 'hex')"


def sql_double(value) -> str:
    """Литерал double precision: NULL → 0.0 (колонка NOT NULL), NaN/Inf запрещены."""
    if value is None or value == "":
        return "0.0"
    f = float(value)
    if not math.isfinite(f):
        raise ValueError(f"недопустимое значение Double: {value!r}")
    return repr(f)


def sql_data_literal(doc: dict) -> str:
    if "DataHex" in doc:
        v = doc.get("DataHex")
        if v is None:
            return "NULL::bytea"
        h = "".join(str(v).split()).lower()
        return "''::bytea" if h == "" else "decode('" + h + "', 'hex')"
    v = doc.get("DataBase64")
    if v is None:
        return "NULL::bytea"
    if v == "":
        return "''::bytea"
    return "decode('" + str(v) + "', 'base64')"


def count_snapshot(snapshot: dict) -> dict:
    tables = snapshot.get("tables") or []
    return {
        "documents": len(snapshot.get("documents") or []),
        "resources": len(snapshot.get("resources") or []),
        "tables": len(tables),
        "tableColumns": sum(len(t.get("columns") or []) for t in tables),
        "tableRows": sum(len(t.get("rows") or []) for t in tables),
        "tableValues": sum(len(t.get("values") or []) for t in tables),
    }


def _pick_dollar_tag(*texts: str) -> str:
    for tag in ("$snap$", "$snap1$", "$snap2$", "$snap3$"):
        if not any(tag in t for t in texts if t):
            return tag
    raise ValueError("не удалось подобрать dollar-quote тег")


def build_restore_sql(snapshot: dict, folder_counter: int, new_mcsuid: int | None = None) -> str:
    """SQL-транзакция восстановления одного элемента (DO-блок с RETURNING счётчиков).

    Восстанавливаются Elements, Documents, Resources и таблицы данных элемента
    (Tables → TableColumns/TableRows → TableValues) с переназначением Counter и
    связей TableID/ColumnID/RowID.
    """
    el = snapshot.get("element") or {}
    if "MCSUID" not in el:
        raise ValueError("в снимке нет element.MCSUID")
    mcsuid = int(new_mcsuid if new_mcsuid is not None else el["MCSUID"])
    docs = snapshot.get("documents") or []
    resources = snapshot.get("resources") or []
    tables = snapshot.get("tables") or []
    elem_vals = (
        f"{int(folder_counter)}, {mcsuid}, {int(el.get('PartType') or 0)}, {int(el.get('ObjectClass') or 0)}, "
        f"{int(el.get('UserID') or 0)}, {sql_str(el.get('Time') or DEFAULT_TIME)}::timestamptz, "
        f"{sql_bytea_hex(el.get('Preview'))}, {int(el.get('TargetElement') or 0)}"
    )
    doc_rows = []
    for d in docs:
        cols = ("Element", "NameRID", "Type", "ViewType", "ModelID", "SystemName", "GUID", "Time", "Text", "Data", "Preview")
        guid = d.get("GUID")
        guid_sql = "NULL::uuid" if guid is None else sql_str(guid) + "::uuid"
        vals = (
            f"v_elem, {int(d.get('NameRID') or 0)}, {int(d.get('Type') or 0)}, {int(d.get('ViewType') or 0)}, "
            f"{int(d.get('ModelID') or 0)}, {sql_str(d.get('SystemName'))}, {guid_sql}, "
            f"{sql_str(d.get('Time') or DEFAULT_TIME)}::timestamptz, {sql_str(d.get('Text'))}, "
            f"{sql_data_literal(d)}, {sql_bytea_hex(d.get('Preview'))}"
        )
        doc_rows.append((cols, vals))
    res_cols = ("Element", "ElementRID", "Identificator", "Russian", "English", "German", "Polish", "Czech",
                "French", "Chinese", "Spanish", "Korean")
    res_rows = []
    for r in resources:
        rid = r.get("ElementRID")
        rid_sql = "NULL" if rid is None else str(int(rid))
        vals = ", ".join(["v_elem", rid_sql] + [sql_str(r.get(k)) for k in res_cols[2:]])
        res_rows.append(vals)

    body_lines = []
    body_lines.append(
        '  INSERT INTO "Elements" ("Folder", "MCSUID", "PartType", "ObjectClass", "UserID", "Time", "Preview", "TargetElement") '
        f'VALUES ({elem_vals}) RETURNING "Counter" INTO v_elem;'
    )
    doc_cols_sql = ", ".join('"' + c + '"' for c in ("Element", "NameRID", "Type", "ViewType", "ModelID", "SystemName",
                                                      "GUID", "Time", "Text", "Data", "Preview"))
    for _cols, vals in doc_rows:
        body_lines.append(f'  INSERT INTO "Documents" ({doc_cols_sql}) VALUES ({vals});')
    res_cols_sql = ", ".join('"' + c + '"' for c in res_cols)
    for vals in res_rows:
        body_lines.append(f'  INSERT INTO "Resources" ({res_cols_sql}) VALUES ({vals});')
    decls = ["  v_elem integer;"]
    tbl_cols_sql = '"Element", "TableID", "Type", "Time", "SystemName", "ReferenceUID", "ReferenceID"'
    tcol_cols_sql = '"TableID", "Type", "NameRID", "SystemName"'
    trow_cols_sql = '"TableID", "Row"'
    tval_cols_sql = '"ColumnID", "RowID", "Double", "String"'
    for ti, entry in enumerate(tables):
        t = entry.get("table") or {}
        cols = entry.get("columns") or []
        rows = entry.get("rows") or []
        vals = entry.get("values") or []
        tbl_var = f"v_tbl_{ti}"
        decls.append(f"  {tbl_var} integer;")
        body_lines.append(
            f'  INSERT INTO "Tables" ({tbl_cols_sql}) VALUES (v_elem, {int(t.get("TableID") or 0)}, '
            f'{int(t.get("Type") or 0)}, {sql_str(t.get("Time") or DEFAULT_TIME)}::timestamptz, '
            f'{sql_str(t.get("SystemName"))}, {int(t.get("ReferenceUID") or 0)}, '
            f'{int(t.get("ReferenceID") or 0)}) RETURNING "Counter" INTO {tbl_var};'
        )
        col_map: dict[int, str] = {}
        for ci, c in enumerate(cols):
            cvar = f"v_tcol_{ti}_{ci}"
            decls.append(f"  {cvar} integer;")
            if c.get("Counter") is not None:
                old = int(c["Counter"])
                if old in col_map:
                    raise ValueError(f"дубликат Counter колонки таблицы: {old}")
                col_map[old] = cvar
            body_lines.append(
                f'  INSERT INTO "TableColumns" ({tcol_cols_sql}) VALUES ({tbl_var}, '
                f'{int(c.get("Type") or 0)}, {int(c.get("NameRID") or 0)}, {sql_str(c.get("SystemName"))}) '
                f'RETURNING "Counter" INTO {cvar};'
            )
        row_map: dict[int, str] = {}
        for ri, r in enumerate(rows):
            rvar = f"v_trow_{ti}_{ri}"
            decls.append(f"  {rvar} integer;")
            if r.get("Counter") is not None:
                old = int(r["Counter"])
                if old in row_map:
                    raise ValueError(f"дубликат Counter строки таблицы: {old}")
                row_map[old] = rvar
            body_lines.append(
                f'  INSERT INTO "TableRows" ({trow_cols_sql}) VALUES ({tbl_var}, {int(r.get("Row") or 0)}) '
                f'RETURNING "Counter" INTO {rvar};'
            )
        for v in vals:
            try:
                cvar = col_map[int(v["ColumnID"])]
                rvar = row_map[int(v["RowID"])]
            except (KeyError, TypeError, ValueError):
                raise ValueError(
                    "TableValues ссылается на отсутствующую колонку/строку таблицы: "
                    f"ColumnID={v.get('ColumnID')!r}, RowID={v.get('RowID')!r}"
                )
            body_lines.append(
                f'  INSERT INTO "TableValues" ({tval_cols_sql}) VALUES ({cvar}, {rvar}, '
                f'{sql_double(v.get("Double"))}, {sql_str(v.get("String"))});'
            )
    body_lines.append(f"  RAISE NOTICE 'restored MCSUID {mcsuid}: element Counter=%', v_elem;")
    body = "\n".join(body_lines)
    tag = _pick_dollar_tag(body)
    return (
        "BEGIN;\n"
        f"DO {tag}\n"
        "DECLARE\n"
        + "\n".join(decls) + "\n"
        "BEGIN\n"
        f"{body}\n"
        "END\n"
        f"{tag};\n"
        "COMMIT;\n"
    )


# ---------------------------------------------------------------- psql helpers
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


def psql_scalar(psql: str, args: argparse.Namespace, sql: str) -> str | None:
    # SQL передаём через stdin в UTF-8: на Windows аргументы командной строки psql
    # приходят в ANSI-кодировке и кириллица в -c ломает UTF8-клиент.
    proc = subprocess.run(
        [psql, "-h", args.host, "-p", str(args.port), "-U", args.user, "-d", args.database,
         "-v", "ON_ERROR_STOP=1", "-q", "-t", "-A"],
        input=sql.encode("utf-8"), capture_output=True, env=psql_env(args))
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode:
        raise SystemExit(stderr or stdout)
    out = stdout.strip()
    return out if out else None


def find_folder(psql: str, args: argparse.Namespace, parent: int, name: str) -> int | None:
    sql = (
        'SELECT f."Counter" FROM "Folders" f JOIN "Resources" r ON r."Counter" = f."NameRID" '
        f'WHERE f."Parent" = {int(parent)} AND COALESCE(r."Element", 0) = 0 AND r."Russian" = {sql_str(name)} '
        'ORDER BY f."Counter" LIMIT 1'
    )
    out = psql_scalar(psql, args, sql)
    return int(out) if out else None


def ensure_folder(psql: str, args: argparse.Namespace, path: list[str], dry_run: bool) -> int | None:
    """Найти/создать папку по пути имён от корня (Parent = -1 у корневых папок)."""
    parent = ROOT_FOLDER_PARENT
    for name in path:
        found = find_folder(psql, args, parent, name)
        if found is not None:
            parent = found
            continue
        if dry_run:
            print(f"  dry-run: будет создана папка {name!r} (Parent={parent})")
            return None
        rid = psql_scalar(psql, args,
                          'INSERT INTO "Resources" ("Element", "ElementRID", "Russian") '
                          f'VALUES (0, 0, {sql_str(name)}) RETURNING "Counter"')
        if not rid:
            raise SystemExit("не удалось создать ресурс имени папки: " + name)
        new_id = psql_scalar(psql, args,
                             'INSERT INTO "Folders" ("Parent", "NameRID", "UserID", "Time") '
                             f'VALUES ({parent}, {int(rid)}, 2, now()) RETURNING "Counter"')
        if not new_id:
            raise SystemExit("не удалось создать папку: " + name)
        parent = int(new_id)
        print(f"  создана папка {name!r} -> Counter={parent}")
    return parent


def restore_one(psql: str, args: argparse.Namespace, snap_path: Path, index_entry: dict | None) -> bool:
    snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
    el = snapshot.get("element") or {}
    mcsuid = int(el["MCSUID"])
    name = next((r.get("Russian") for r in snapshot.get("resources") or [] if r.get("ElementRID") == 1), "") or ""
    target_mcsuid = int(args.new_mcsuid) if args.new_mcsuid is not None else mcsuid
    existing = psql_scalar(psql, args, f'SELECT "Counter" FROM "Elements" WHERE "MCSUID" = {target_mcsuid}')
    if existing:
        if args.on_exists == "skip":
            print(f"[skip] MCSUID {target_mcsuid} уже есть (Counter={existing}): {snap_path.name}")
            return True
        raise SystemExit(f"MCSUID {target_mcsuid} уже есть в {args.database} (Counter={existing}); --on-exists skip или --new-mcsuid")
    # папка
    folder_counter = None
    if args.folder is not None:
        folder_counter = int(args.folder)
        if not args.dry_run and not psql_scalar(psql, args, f'SELECT "Counter" FROM "Folders" WHERE "Counter" = {folder_counter}'):
            raise SystemExit(f"папка --folder {folder_counter} не найдена в {args.database}")
    else:
        path = (index_entry or {}).get("folder_path") or []
        if path:
            print(f"  папка {snap_path.name}: путь {path}")
            folder_counter = ensure_folder(psql, args, list(path), args.dry_run)
        else:
            snap_folder = el.get("Folder")
            if snap_folder is not None and psql_scalar(psql, args, f'SELECT "Counter" FROM "Folders" WHERE "Counter" = {int(snap_folder)}'):
                folder_counter = int(snap_folder)
            else:
                raise SystemExit(f"папка не определена для {snap_path.name}: укажите --index (folder_path) или --folder")
    counts = count_snapshot(snapshot)
    docs = counts["documents"]
    resources = counts["resources"]
    if args.dry_run:
        print(f"[dry-run] {snap_path.name}: MCSUID {target_mcsuid} «{name}» -> папка {folder_counter}, "
              f"docs={docs}, resources={resources}, tables={counts['tables']}, values={counts['tableValues']}")
        return True
    sql = build_restore_sql(snapshot, int(folder_counter), args.new_mcsuid)
    proc = subprocess.run(
        [psql, "-h", args.host, "-p", str(args.port), "-U", args.user, "-d", args.database,
         "-v", "ON_ERROR_STOP=1", "-q"],
        input=sql.encode("utf-8"), capture_output=True, env=psql_env(args))
    if proc.returncode:
        err = proc.stderr.decode("utf-8", "replace") or proc.stdout.decode("utf-8", "replace")
        raise SystemExit(f"ошибка restore {snap_path.name}:\n{err}")
    c = int(psql_scalar(psql, args, f'SELECT "Counter" FROM "Elements" WHERE "MCSUID" = {target_mcsuid}'))
    got = {
        "documents": int(psql_scalar(psql, args, f'SELECT count(*) FROM "Documents" WHERE "Element" = {c}') or 0),
        "resources": int(psql_scalar(psql, args, f'SELECT count(*) FROM "Resources" WHERE "Element" = {c}') or 0),
        "tables": int(psql_scalar(psql, args, f'SELECT count(*) FROM "Tables" WHERE "Element" = {c}') or 0),
        "tableColumns": int(psql_scalar(psql, args,
            'SELECT count(*) FROM "TableColumns" c JOIN "Tables" t ON t."Counter"=c."TableID" '
            f'WHERE t."Element" = {c}') or 0),
        "tableRows": int(psql_scalar(psql, args,
            'SELECT count(*) FROM "TableRows" r JOIN "Tables" t ON t."Counter"=r."TableID" '
            f'WHERE t."Element" = {c}') or 0),
        "tableValues": int(psql_scalar(psql, args,
            'SELECT count(*) FROM "TableValues" v JOIN "TableColumns" c ON c."Counter"=v."ColumnID" '
            f'JOIN "Tables" t ON t."Counter"=c."TableID" WHERE t."Element" = {c}') or 0),
    }
    ok = got == counts
    print(json.dumps({"restored": snap_path.name, "mcsuid": target_mcsuid, "counter": c, "name": name,
                      "folder": folder_counter, **got, "verified": ok}, ensure_ascii=False))
    if not ok:
        raise SystemExit(f"проверка не пройдена: получено {got}, ожидалось {counts}")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Восстановление элементов БД СПДС из JSON-снимков.")
    ap.add_argument("snapshots", nargs="+", type=Path, help="файлы *.database.json или каталоги со снимками")
    ap.add_argument("--index", type=Path, help="index.json (folder_path и описания); иначе ищется рядом (../index.json)")
    ap.add_argument("--database", default="nspds240")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--user", default="mclogin")
    ap.add_argument("--password", default="")
    ap.add_argument("--psql", default="", help="путь к psql.exe")
    ap.add_argument("--folder", type=int, default=None, help="Counter целевой папки (перекрывает index.json)")
    ap.add_argument("--new-mcsuid", type=int, default=None, help="восстановить как копию с другим MCSUID")
    ap.add_argument("--on-exists", choices=("error", "skip"), default="error")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if not args.database.replace("_", "").isalnum():
        ap.error("invalid database name")
    files: list[Path] = []
    for p in args.snapshots:
        if p.is_dir():
            files += sorted(p.glob("*.database.json"))
        elif p.is_file():
            files.append(p)
        else:
            ap.error(f"не найден путь: {p}")
    if not files:
        ap.error("нет снимков")
    index = None
    idx_path = args.index
    if idx_path is None:
        guess = files[0].resolve().parent.parent / "index.json"
        if guess.is_file():
            idx_path = guess
    if idx_path:
        index = json.loads(idx_path.read_text(encoding="utf-8"))
    by_mcsuid = {str(o.get("mcsuid")): o for o in (index or {}).get("objects") or []}
    psql = find_psql(args.psql)
    print(f"psql: {psql}; БД: {args.database}@{args.host}:{args.port}; снимков: {len(files)}; index: {idx_path}")
    for f in files:
        snap = json.loads(f.read_text(encoding="utf-8"))
        el = snap.get("element") or {}
        key = str(args.new_mcsuid if args.new_mcsuid is not None else el.get("MCSUID"))
        restore_one(psql, args, f, by_mcsuid.get(key) or by_mcsuid.get(str(el.get("MCSUID"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
