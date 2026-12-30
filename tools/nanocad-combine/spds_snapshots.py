"""MCP-инструменты JSON-снимков БД СПДС (spds-db-element-snapshot-v1).

Модуль подключается к spds_server.py (бэкенд spds шлюза nanocad-combine), поэтому
публичные имена в шлюзе: spds__snapshot.catalog, spds__snapshot.inspect,
spds__snapshot.validate, spds__snapshot.export, spds__snapshot.restore.

Экспорт читает PostgreSQL только SELECT и пишет JSON-файлы. Restore восстанавливает
строки Elements/Documents/Resources/Tables в целевую БД и требует confirm=true и
явную database; dryRun=true проверяет без записи.
"""
from __future__ import annotations

import base64
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT_DIR = ROOT / "examples" / "svp" / "svp_length_autospec" / "spds_db_templates"
DEFAULT_INDEX = SNAPSHOT_DIR / "index.json"
EXPORT_SCRIPT = ROOT / "tools" / "spds_db" / "snapshot_export.py"
RESTORE_SCRIPT = ROOT / "tools" / "spds_db" / "snapshot_restore.py"
PYTHON = ROOT / "runtime" / "nc2-venv" / "Scripts" / "python.exe"
SNAPSHOT_FORMAT = "spds-db-element-snapshot-v1"
SECTIONS = ("element", "documents", "resources", "tables")
HEX_RE = re.compile(r"^[0-9a-fA-F]*$")
DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _obj(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


_DB_PROPS = {
    "host": {"type": "string", "description": "Хост PostgreSQL (по умолчанию localhost)."},
    "port": {"type": "integer", "description": "Порт PostgreSQL (по умолчанию 5432)."},
    "user": {"type": "string", "description": "Роль PostgreSQL (по умолчанию mclogin)."},
    "password": {"type": "string", "description": "Пароль PostgreSQL; лучше передавать через PGPASSWORD окружения."},
    "psql": {"type": "string", "description": "Путь к psql.exe (иначе из установки nanoCAD или PSQL)."},
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "snapshot.catalog",
        "description": (
            "Каталог JSON-снимков шаблонов БД СПДС (index.json): состав 16 шаблонов, роли, "
            "счётчики, нейтрализованные пути папок. По умолчанию — публичный "
            "examples/svp/svp_length_autospec/spds_db_templates/index.json. Только чтение."),
        "inputSchema": _obj({
            "path": {"type": "string", "description": "Путь к index.json (иначе каталог примеров)."},
            "roleGroup": {"type": "string", "description": "Фильтр по role_group (core, related_probe, ...)."},
            "includeObjects": {"type": "boolean", "description": "Вернуть список объектов (по умолчанию true)."},
        }),
    },
    {
        "name": "snapshot.inspect",
        "description": (
            "Прочитать JSON-снимок(и) БД СПДС: MCSUID, имя, счётчики, документы, таблицы и "
            "результаты проверки целостности. path — файл *.database.json или каталог. Только чтение."),
        "inputSchema": _obj({
            "path": {"type": "string", "description": "Файл снимка или каталог со снимками."},
            "mcsuid": {"type": "integer", "description": "Оставить только снимок с этим MCSUID."},
            "sections": {
                "type": "array",
                "items": {"enum": list(SECTIONS)},
                "description": "Дополнительно вернуть исходные секции снимка.",
            },
        }, ["path"]),
    },
    {
        "name": "snapshot.validate",
        "description": (
            "Проверить JSON-снимки БД СПДС без подключения к БД: формат spds-db-element-snapshot-v1, "
            "счётчики, ссылки TableValues → ColumnID/RowID, DataHex/DataBase64, Double. Только чтение."),
        "inputSchema": _obj({
            "path": {"type": "string", "description": "Файл снимка или каталог со снимками."},
        }, ["path"]),
    },
    {
        "name": "snapshot.export",
        "description": (
            "Снять JSON-снимок(и) элементов БД СПДС из PostgreSQL (только SELECT) в файлы. "
            "Один mcsuid с output; несколько mcsuids или index — с outDir. "
            "Данные: Elements + Documents (DataHex/DataBase64) + Resources + Tables/TableColumns/TableRows/TableValues."),
        "inputSchema": _obj({
            "mcsuid": {"type": "integer", "description": "Один MCSUID элемента БД СПДС."},
            "mcsuids": {"type": "array", "items": {"type": "integer"}, "description": "Несколько MCSUID."},
            "index": {"type": "string", "description": "index.json: экспортировать все объекты из карты."},
            "output": {"type": "string", "description": "Файл снимка для одного mcsuid."},
            "outDir": {"type": "string", "description": "Каталог снимков для нескольких mcsuids или index."},
            "dataEncoding": {"enum": ["base64", "hex"], "default": "hex",
                             "description": "DataBase64 или DataHex (hex-байты через пробел)."},
            "database": {"type": "string", "default": "nspds240"},
            **_DB_PROPS,
        }),
    },
    {
        "name": "snapshot.restore",
        "description": (
            "Восстановить JSON-снимок(и) БД СПДС в целевую PostgreSQL БД: Elements → Documents → "
            "Resources → Tables/TableColumns/TableRows/TableValues (новые Counter, переназначение "
            "TableID/ColumnID/RowID), папки по index.json или folder. Запись требует confirm=true "
            "и явной database; dryRun=true только проверяет без записи. Штатную БД не перезаписывать."),
        "inputSchema": _obj({
            "path": {"type": "string", "description": "Файл снимка или каталог со снимками."},
            "snapshots": {"type": "array", "items": {"type": "string"},
                          "description": "Несколько файлов/каталогов снимков (альтернатива path)."},
            "index": {"type": "string", "description": "index.json с folder_path (иначе ищется рядом)."},
            "database": {"type": "string", "description": "Целевая БД PostgreSQL (обязательна)."},
            **_DB_PROPS,
            "folder": {"type": "integer", "description": "Counter целевой папки (перекрывает index.json)."},
            "newMcsuid": {"type": "integer", "description": "Восстановить копию под новым MCSUID."},
            "onExists": {"enum": ["error", "skip"], "default": "error"},
            "dryRun": {"type": "boolean", "default": False, "description": "Проверка без записи в БД."},
            "confirm": {"type": "boolean", "description": "Для записи в БД обязательно true."},
        }, ["database"]),
    },
]

TOOL_NAMES = {tool["name"] for tool in TOOLS}
WRITE_TOOLS = {"snapshot.restore"}


def _resolve(raw: str) -> Path:
    path = Path(str(raw)).expanduser()
    return path if path.is_absolute() else ROOT / path


def _snapshot_files(raw_path: str) -> list[Path]:
    target = _resolve(raw_path)
    if target.is_file():
        return [target]
    if not target.exists():
        raise ValueError(f"путь не найден: {raw_path}")
    files = sorted(target.glob("*.database.json"))
    if not files and (target / "objects").is_dir():
        files = sorted((target / "objects").glob("*.database.json"))
    if not files:
        raise ValueError(f"в каталоге нет *.database.json: {raw_path}")
    return files


def _recount(snapshot: dict[str, Any]) -> dict[str, int]:
    tables = snapshot.get("tables") if isinstance(snapshot.get("tables"), list) else []
    return {
        "documents": len(snapshot.get("documents") or []) if isinstance(snapshot.get("documents"), list) else 0,
        "resources": len(snapshot.get("resources") or []) if isinstance(snapshot.get("resources"), list) else 0,
        "tables": len(tables),
        "tableColumns": sum(len(t.get("columns") or []) for t in tables if isinstance(t, dict)),
        "tableRows": sum(len(t.get("rows") or []) for t in tables if isinstance(t, dict)),
        "tableValues": sum(len(t.get("values") or []) for t in tables if isinstance(t, dict)),
    }


def _data_info(doc: dict[str, Any]) -> tuple[str | None, int | None, str | None]:
    if "DataHex" in doc and doc.get("DataHex") is not None:
        value = doc.get("DataHex")
        if not isinstance(value, str):
            return "DataHex", None, "DataHex должен быть строкой"
        cleaned = "".join(value.split())
        if len(cleaned) % 2 or HEX_RE.fullmatch(cleaned) is None:
            return "DataHex", None, "некорректный DataHex (ожидались hex-байты, можно через пробел)"
        return "DataHex", len(cleaned) // 2, None
    if "DataHex" in doc:
        return "DataHex", None, None
    if "DataBase64" in doc:
        value = doc.get("DataBase64")
        if value is None:
            return "DataBase64", None, None
        if not isinstance(value, str):
            return "DataBase64", None, "DataBase64 должен быть строкой"
        try:
            raw = base64.b64decode(value, validate=True)
        except Exception:
            try:
                raw = base64.b64decode(value)
            except Exception as exc:
                return "DataBase64", None, f"некорректный DataBase64: {exc}"
        return "DataBase64", len(raw), None
    return None, None, "нет DataHex/DataBase64"


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_snapshot(snapshot: Any) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(snapshot, dict):
        return {"errors": ["снимок должен быть JSON-объектом"], "warnings": [],
                "counts": _recount({}), "mcsuid": None, "name": ""}

    if snapshot.get("format") != SNAPSHOT_FORMAT:
        errors.append(f"format: ожидалось {SNAPSHOT_FORMAT!r}, получено {snapshot.get('format')!r}")

    element = snapshot.get("element")
    mcsuid = None
    if not isinstance(element, dict):
        errors.append("element: ожидался объект")
    else:
        try:
            mcsuid = int(element.get("MCSUID"))
        except (TypeError, ValueError):
            errors.append("element.MCSUID отсутствует или не integer")
        if not _is_int(element.get("Counter")) and element.get("Counter") is not None:
            warnings.append("element.Counter не integer")

    documents = snapshot.get("documents")
    if not isinstance(documents, list):
        errors.append("documents: ожидался массив")
        documents = []
    for i, doc in enumerate(documents):
        if not isinstance(doc, dict):
            errors.append(f"documents[{i}]: ожидался объект")
            continue
        label = str(doc.get("SystemName") or f"documents[{i}]")
        if not doc.get("SystemName"):
            warnings.append(f"{label}: пустой SystemName")
        if "DataHex" in doc and "DataBase64" in doc:
            warnings.append(f"{label}: присутствуют и DataHex, и DataBase64 (используется DataHex)")
        _kind, _size, data_err = _data_info(doc)
        if data_err:
            errors.append(f"{label}: {data_err}")

    resources = snapshot.get("resources")
    if not isinstance(resources, list):
        errors.append("resources: ожидался массив")
        resources = []
    for i, resource in enumerate(resources):
        if not isinstance(resource, dict):
            errors.append(f"resources[{i}]: ожидался объект")
            break

    tables = snapshot.get("tables")
    if tables is None:
        warnings.append("секция tables отсутствует (снимок старого формата без таблиц данных)")
        tables = []
    elif not isinstance(tables, list):
        errors.append("tables: ожидался массив")
        tables = []
    for ti, entry in enumerate(tables):
        if not isinstance(entry, dict):
            errors.append(f"tables[{ti}]: ожидался объект")
            continue
        table = entry.get("table")
        if not isinstance(table, dict):
            errors.append(f"tables[{ti}].table: ожидался объект")
        columns = entry.get("columns")
        rows = entry.get("rows")
        values = entry.get("values")
        if not isinstance(columns, list):
            errors.append(f"tables[{ti}].columns: ожидался массив")
            columns = []
        if not isinstance(rows, list):
            errors.append(f"tables[{ti}].rows: ожидался массив")
            rows = []
        if not isinstance(values, list):
            errors.append(f"tables[{ti}].values: ожидался массив")
            values = []
        col_counters: set[int] = set()
        for ci, column in enumerate(columns):
            if not isinstance(column, dict):
                errors.append(f"tables[{ti}].columns[{ci}]: ожидался объект")
                continue
            counter = column.get("Counter")
            if not _is_int(counter):
                errors.append(f"tables[{ti}].columns[{ci}].Counter: ожидался integer")
            elif counter in col_counters:
                errors.append(f"tables[{ti}].columns: дубликат Counter={counter}")
            else:
                col_counters.add(counter)
        row_counters: set[int] = set()
        for ri, row in enumerate(rows):
            if not isinstance(row, dict):
                errors.append(f"tables[{ti}].rows[{ri}]: ожидался объект")
                continue
            counter = row.get("Counter")
            if not _is_int(counter):
                errors.append(f"tables[{ti}].rows[{ri}].Counter: ожидался integer")
            elif counter in row_counters:
                errors.append(f"tables[{ti}].rows: дубликат Counter={counter}")
            else:
                row_counters.add(counter)
        for vi, value in enumerate(values):
            if not isinstance(value, dict):
                errors.append(f"tables[{ti}].values[{vi}]: ожидался объект")
                continue
            cid, rid = value.get("ColumnID"), value.get("RowID")
            if not _is_int(cid) or cid not in col_counters:
                errors.append(f"tables[{ti}].values[{vi}]: ColumnID={cid!r} отсутствует в columns")
            if not _is_int(rid) or rid not in row_counters:
                errors.append(f"tables[{ti}].values[{vi}]: RowID={rid!r} отсутствует в rows")
            double = value.get("Double")
            if double is None:
                warnings.append(f"tables[{ti}].values[{vi}]: Double=NULL будет восстановлен как 0.0")
            elif isinstance(double, bool) or not isinstance(double, (int, float)):
                errors.append(f"tables[{ti}].values[{vi}]: Double={double!r} не число")
            elif not math.isfinite(float(double)):
                errors.append(f"tables[{ti}].values[{vi}]: Double={double!r} не finite")
            string = value.get("String")
            if string is not None and not isinstance(string, str):
                errors.append(f"tables[{ti}].values[{vi}]: String должен быть строкой или null")

    actual = _recount(snapshot)
    recorded = snapshot.get("counts")
    if recorded is None:
        warnings.append("секция counts отсутствует")
    elif not isinstance(recorded, dict):
        errors.append("counts: ожидался объект")
    else:
        for key, value in actual.items():
            if key not in recorded:
                warnings.append(f"counts.{key} отсутствует (фактически {value})")
                continue
            try:
                got = int(recorded[key])
            except (TypeError, ValueError):
                errors.append(f"counts.{key}={recorded[key]!r} не integer")
                continue
            if got != value:
                errors.append(f"counts.{key}={got} не совпадает с фактическим {value}")

    name = ""
    for resource in resources:
        if isinstance(resource, dict):
            try:
                rid = int(resource.get("ElementRID"))
            except (TypeError, ValueError):
                continue
            if rid == 1:
                name = str(resource.get("Russian") or "")
                break
    return {"errors": errors, "warnings": warnings, "counts": actual, "mcsuid": mcsuid, "name": name}


def _snapshot_summary(snapshot: dict[str, Any], path: Path, validation: dict[str, Any]) -> dict[str, Any]:
    element = snapshot.get("element") if isinstance(snapshot.get("element"), dict) else {}
    element_summary = {
        "MCSUID": element.get("MCSUID"),
        "Counter": element.get("Counter"),
        "Folder": element.get("Folder"),
        "PartType": element.get("PartType"),
        "ObjectClass": element.get("ObjectClass"),
        "UserID": element.get("UserID"),
        "Time": element.get("Time"),
        "TargetElement": element.get("TargetElement"),
    }
    docs_summary = []
    for doc in snapshot.get("documents") or []:
        if not isinstance(doc, dict):
            continue
        kind, data_bytes, _ = _data_info(doc)
        text = doc.get("Text")
        docs_summary.append({
            "SystemName": doc.get("SystemName"),
            "NameRID": doc.get("NameRID"),
            "Type": doc.get("Type"),
            "ViewType": doc.get("ViewType"),
            "ModelID": doc.get("ModelID"),
            "GUID": doc.get("GUID"),
            "Time": doc.get("Time"),
            "textLength": len(text) if isinstance(text, str) else None,
            "dataEncoding": kind,
            "dataBytes": data_bytes,
            "hasPreview": doc.get("Preview") is not None,
        })
    tables_summary = []
    for entry in snapshot.get("tables") or []:
        if not isinstance(entry, dict):
            continue
        table = entry.get("table") if isinstance(entry.get("table"), dict) else {}
        columns = entry.get("columns") if isinstance(entry.get("columns"), list) else []
        rows = entry.get("rows") if isinstance(entry.get("rows"), list) else []
        values = entry.get("values") if isinstance(entry.get("values"), list) else []
        tables_summary.append({
            "table": table,
            "columns": columns,
            "rowNumbers": [r.get("Row") for r in rows if isinstance(r, dict)],
            "valuesCount": len(values),
        })
    result = {
        "path": str(path),
        "format": snapshot.get("format"),
        "source": snapshot.get("source"),
        "exportedAt": snapshot.get("exportedAt"),
        "element": element_summary,
        "name": validation["name"],
        "counts": validation["counts"],
        "recordedCounts": snapshot.get("counts"),
        "documents": docs_summary,
        "tables": tables_summary,
        "valid": not validation["errors"],
        "errors": validation["errors"],
        "warnings": validation["warnings"],
    }
    return result


def _load_snapshot(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, f"не удалось прочитать JSON: {exc}"
    if not isinstance(data, dict):
        return None, "снимок должен быть JSON-объектом"
    return data, None


def _totals(entries: list[dict[str, Any]]) -> dict[str, int]:
    totals = {
        "files": len(entries), "documents": 0, "resources": 0, "tables": 0,
        "tableColumns": 0, "tableRows": 0, "tableValues": 0,
        "errors": 0, "warnings": 0,
    }
    for entry in entries:
        counts = entry.get("counts") or {}
        for key in ("documents", "resources", "tables", "tableColumns", "tableRows", "tableValues"):
            totals[key] += int(counts.get(key, 0))
        totals["errors"] += len(entry.get("errors") or [])
        totals["warnings"] += len(entry.get("warnings") or [])
    return totals


def _default_index() -> Path:
    env_path = os.environ.get("SPDS_SNAPSHOT_INDEX")
    return _resolve(env_path) if env_path else DEFAULT_INDEX


def catalog(path: str | None = None, role_group: str | None = None, include_objects: bool = True) -> dict[str, Any]:
    target = _resolve(path) if path else _default_index()
    if not target.is_file():
        raise ValueError(f"каталог снимков не найден: {target}. Укажите path к index.json.")
    data = json.loads(target.read_text(encoding="utf-8"))
    objects = data.get("objects") or []
    if role_group:
        objects = [obj for obj in objects if obj.get("role_group") == role_group]
    result: dict[str, Any] = {
        "ok": True,
        "indexPath": str(target),
        "templateDir": str(target.parent),
        "format": data.get("format"),
        "sourceDb": data.get("source_db"),
        "snapshotFormat": data.get("snapshot_format"),
        "restoreTools": data.get("restore_tools"),
        "folderPathNote": data.get("folder_path_note"),
        "roleGroups": data.get("role_groups"),
        "counts": data.get("counts"),
        "objectCount": len(objects),
    }
    if role_group:
        result["roleGroup"] = role_group
    if include_objects:
        enriched = []
        for obj in objects:
            item = dict(obj)
            rel = item.get("file")
            if rel:
                item["snapshotPath"] = str((target.parent / rel).resolve())
            enriched.append(item)
        result["objects"] = enriched
    return result


def inspect_snapshots(path: str, mcsuid: int | None = None, sections: list[str] | None = None) -> dict[str, Any]:
    files = _snapshot_files(path)
    selected_sections = [s for s in (sections or []) if s in SECTIONS]
    entries: list[dict[str, Any]] = []
    for file_path in files:
        snapshot, load_error = _load_snapshot(file_path)
        if snapshot is None:
            entries.append({"path": str(file_path), "errors": [load_error], "warnings": [],
                            "counts": _recount({}), "valid": False})
            continue
        validation = _validate_snapshot(snapshot)
        if mcsuid is not None and str(validation.get("mcsuid")) != str(int(mcsuid)):
            continue
        entry = _snapshot_summary(snapshot, file_path, validation)
        for section in selected_sections:
            if section in snapshot:
                entry[section] = snapshot[section]
        entries.append(entry)
    if mcsuid is not None and not entries:
        raise ValueError(f"снимок с MCSUID {mcsuid} не найден: {path}")
    totals = _totals(entries)
    ok = bool(entries) and totals["errors"] == 0
    return {"ok": ok, "path": str(_resolve(path)), "count": len(entries), "files": entries, "totals": totals}


def validate_snapshots(path: str) -> dict[str, Any]:
    files = _snapshot_files(path)
    entries: list[dict[str, Any]] = []
    for file_path in files:
        snapshot, load_error = _load_snapshot(file_path)
        if snapshot is None:
            entries.append({"path": str(file_path), "valid": False, "errors": [load_error], "warnings": [],
                            "counts": _recount({}), "mcsuid": None, "name": ""})
            continue
        validation = _validate_snapshot(snapshot)
        entries.append({
            "path": str(file_path),
            "valid": not validation["errors"],
            "mcsuid": validation["mcsuid"],
            "name": validation["name"],
            "counts": validation["counts"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
        })
    totals = _totals(entries)
    returned = {"ok": totals["errors"] == 0, "path": str(_resolve(path)), "count": len(entries),
                "files": entries, "totals": totals}
    returned["totals"]["valid"] = sum(1 for e in entries if e.get("valid"))
    return returned


def _python() -> str:
    return str(PYTHON if PYTHON.exists() else sys.executable)


def _run_cli(script: Path, argv: list[str], password: str | None = None) -> subprocess.CompletedProcess:
    if not script.is_file():
        raise ValueError(f"скрипт не найден: {script}")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if password:
        env["PGPASSWORD"] = str(password)
    return subprocess.run(
        [_python(), "-u", str(script), *argv],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        env=env,
    )


def _db_args(args: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for key in ("host", "user", "psql"):
        if args.get(key):
            result += ["--" + ("psql" if key == "psql" else key), str(args[key])]
    if args.get("port") is not None:
        result += ["--port", str(int(args["port"]))]
    return result


def export_snapshots(args: dict[str, Any]) -> dict[str, Any]:
    mcsuid = args.get("mcsuid")
    mcsuids = [int(x) for x in (args.get("mcsuids") or [])]
    if mcsuid is not None:
        if mcsuids:
            raise ValueError("укажите mcsuid или mcsuids, не оба одновременно")
        mcsuids = [int(mcsuid)]
    index = args.get("index")
    output = args.get("output")
    out_dir = args.get("outDir")
    command: list[str] = []
    if index:
        if mcsuids:
            raise ValueError("укажите index или mcsuid/mcsuids, не оба одновременно")
        if not out_dir:
            raise ValueError("для экспорта по index нужен outDir")
        command += ["--index", str(_resolve(str(index))), "--out-dir", str(_resolve(str(out_dir)))]
    else:
        if not mcsuids:
            raise ValueError("укажите mcsuid/mcsuids или index")
        command += [str(x) for x in mcsuids]
        if len(mcsuids) == 1 and output:
            command += ["--output", str(_resolve(str(output)))]
        elif out_dir:
            command += ["--out-dir", str(_resolve(str(out_dir)))]
        else:
            raise ValueError("нужен output (для одного mcsuid) или outDir")
    encoding = str(args.get("dataEncoding") or "hex")
    if encoding not in ("base64", "hex"):
        raise ValueError("dataEncoding должен быть base64 или hex")
    database = str(args.get("database") or "nspds240")
    if not DB_NAME_RE.fullmatch(database):
        raise ValueError("invalid database name")
    command += ["--data-encoding", encoding, "--database", database]
    command += _db_args(args)
    proc = _run_cli(EXPORT_SCRIPT, command, args.get("password"))
    if proc.returncode:
        raise RuntimeError("snapshot_export failed: " + ((proc.stderr or proc.stdout).strip()[-2000:]))
    exported = []
    for line in proc.stdout.splitlines():
        text = line.strip()
        if not text.startswith("{"):
            continue
        try:
            exported.append(json.loads(text))
        except ValueError:
            continue
    return {"ok": True, "database": database, "dataEncoding": encoding,
            "count": len(exported), "exported": exported}


def restore_snapshots(args: dict[str, Any]) -> dict[str, Any]:
    raw_paths: list[str] = []
    if args.get("path"):
        raw_paths.append(str(args["path"]))
    for item in args.get("snapshots") or []:
        raw_paths.append(str(item))
    seen: set[str] = set()
    paths: list[str] = []
    for raw in raw_paths:
        if raw in seen:
            continue
        seen.add(raw)
        resolved = _resolve(raw)
        if not resolved.exists():
            raise ValueError(f"путь не найден: {raw}")
        paths.append(str(resolved))
    if not paths:
        raise ValueError("укажите path или snapshots")
    database = str(args.get("database") or "").strip()
    if not database:
        raise ValueError("database is required")
    if not DB_NAME_RE.fullmatch(database):
        raise ValueError("invalid database name")
    dry_run = bool(args.get("dryRun", False))
    if not dry_run and args.get("confirm") is not True:
        raise ValueError("write refused: snapshot.restore requires confirm=true (or use dryRun=true)")
    command = list(paths)
    if args.get("index"):
        index_path = _resolve(str(args["index"]))
        if not index_path.is_file():
            raise ValueError(f"index.json не найден: {args['index']}")
        command += ["--index", str(index_path)]
    command += ["--database", database]
    command += _db_args(args)
    if args.get("folder") is not None:
        command += ["--folder", str(int(args["folder"]))]
    if args.get("newMcsuid") is not None:
        command += ["--new-mcsuid", str(int(args["newMcsuid"]))]
    if args.get("onExists") in ("error", "skip"):
        command += ["--on-exists", str(args["onExists"])]
    if dry_run:
        command.append("--dry-run")
    proc = _run_cli(RESTORE_SCRIPT, command, args.get("password"))
    if proc.returncode:
        raise RuntimeError("snapshot_restore failed: " + ((proc.stderr or proc.stdout).strip()[-2000:]))
    results = []
    logs = []
    for line in proc.stdout.splitlines():
        text = line.strip()
        if text.startswith("{"):
            try:
                results.append(json.loads(text))
                continue
            except ValueError:
                pass
        if text:
            logs.append(line.rstrip())
    processed = len(results)
    if not processed and dry_run:
        processed = sum(1 for line in logs if line.strip().startswith("[dry-run]"))
    if args.get("onExists") == "skip":
        processed += sum(1 for line in logs if line.strip().startswith("[skip]"))
    return {"ok": True, "database": database, "host": args.get("host") or "localhost",
            "dryRun": dry_run, "count": processed, "results": results, "logs": logs}


def call_tool(name: str, args: dict[str, Any]) -> tuple[Any, bool]:
    if name not in TOOL_NAMES:
        raise ValueError("unknown snapshot tool: " + name)
    args = args or {}
    if name == "snapshot.catalog":
        return catalog(args.get("path"), args.get("roleGroup"),
                       bool(args.get("includeObjects", True))), False
    if name == "snapshot.inspect":
        mcsuid = int(args["mcsuid"]) if args.get("mcsuid") is not None else None
        return inspect_snapshots(str(args.get("path") or ""), mcsuid, args.get("sections")), False
    if name == "snapshot.validate":
        return validate_snapshots(str(args.get("path") or "")), False
    if name == "snapshot.export":
        return export_snapshots(args), False
    if name == "snapshot.restore":
        result = restore_snapshots(args)
        return result, not result.get("dryRun", False)
    raise ValueError("unhandled snapshot tool: " + name)
