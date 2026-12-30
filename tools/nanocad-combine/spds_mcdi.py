"""MCP-инструменты нативного импорта/экспорта .mcdi БД СПДС.

Модуль подключается к spds_server.py (бэкенд spds шлюза nanocad-combine), публичные
имена в шлюзе: spds__mcdi.import и spds__mcdi.export.

Оба инструмента требуют confirm=true; импорт дополнительно требует confirmDatabase=true.
Импорт пишет в текущую БД элементов СПДС через Folder.Import (локальная/изолированная БД),
экспорт сохраняет бинарный .mcdi элемента через Element.Export (существующий файл —
только с overwrite=true).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _obj(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


TOOLS: list[dict[str, Any]] = [
    {
        "name": "mcdi.import",
        "description": (
            "Импортировать локальный .mcdi в текущую БД элементов СПДС через нативный Folder.Import. "
            "folder — целевая папка (пусто/root — корень), createFolder создаёт её при отсутствии. "
            "Запись в БД: требует confirm=true и confirmDatabase=true; использовать только для "
            "локальной/изолированной БД, штатную БД не перезаписывать."),
        "inputSchema": _obj({
            "path": {"type": "string", "description": "Локальный путь к файлу .mcdi."},
            "folder": {"type": "string", "description": "Целевая папка БД СПДС (пусто/root — корень)."},
            "createFolder": {"type": "boolean", "default": True},
            "confirm": {"type": "boolean", "description": "Для записи обязательно true."},
            "confirmDatabase": {"type": "boolean", "description": "Подтверждение записи в БД: обязательно true."},
        }, ["path", "confirm", "confirmDatabase"]),
    },
    {
        "name": "mcdi.export",
        "description": (
            "Экспортировать элемент БД СПДС по MCSUID в бинарный .mcdi через нативный Element.Export. "
            "Требует confirm=true; существующий файл не перезаписывается без overwrite=true. "
            "Экспорт не заменяет host-приёмку и не публикует .mcdi автоматически."),
        "inputSchema": _obj({
            "mcsuid": {"type": "integer", "description": "MCSUID элемента БД СПДС."},
            "path": {"type": "string", "description": "Путь к выходному файлу .mcdi."},
            "overwrite": {"type": "boolean", "default": False},
            "confirm": {"type": "boolean", "description": "Для экспорта обязательно true."},
        }, ["mcsuid", "path", "confirm"]),
    },
]

TOOL_NAMES = {tool["name"] for tool in TOOLS}
WRITE_TOOLS = {"mcdi.import", "mcdi.export"}


def _resolve(raw: str) -> Path:
    path = Path(str(raw)).expanduser()
    return path if path.is_absolute() else ROOT / path


def _mcdi_path(raw: Any, *, must_exist: bool, parent_must_exist: bool) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("path is required")
    path = _resolve(raw.strip().strip('"'))
    if path.suffix.lower() != ".mcdi":
        raise ValueError("path must end with .mcdi: " + str(path))
    if must_exist and not path.is_file():
        raise ValueError("MCDI file not found: " + str(path))
    if parent_must_exist and (not path.parent.is_dir()):
        raise ValueError("output directory not found: " + str(path.parent))
    if path.exists() and path.is_dir():
        raise ValueError("path is a directory: " + str(path))
    return path


def _check_confirm(args: dict[str, Any], name: str) -> None:
    if args.get("confirm") is not True:
        raise ValueError("write refused: " + name + " requires confirm=true")
    if name == "mcdi.import" and args.get("confirmDatabase") is not True:
        raise ValueError("write refused: mcdi.import requires confirmDatabase=true")


def call_tool(name: str, args: dict[str, Any], post) -> tuple[Any, bool]:
    if name not in TOOL_NAMES:
        raise ValueError("unknown mcdi tool: " + name)
    args = args or {}
    _check_confirm(args, name)
    if name == "mcdi.import":
        path = _mcdi_path(args.get("path"), must_exist=True, parent_must_exist=False)
        folder = args.get("folder") or ""
        if not isinstance(folder, str):
            raise ValueError("folder must be a string")
        payload = {
            "path": str(path),
            "folder": folder.strip(),
            "createFolder": bool(args.get("createFolder", True)),
            "confirmDatabase": True,
        }
        return post("spdsDbImportMcdi", payload), True
    mcsuid = args.get("mcsuid")
    if isinstance(mcsuid, bool) or not isinstance(mcsuid, int) or mcsuid <= 0:
        raise ValueError("mcsuid must be a positive integer")
    path = _mcdi_path(args.get("path"), must_exist=False, parent_must_exist=True)
    payload = {
        "mcsuid": mcsuid,
        "path": str(path),
        "overwrite": bool(args.get("overwrite", False)),
    }
    return post("spdsDbExportMcdi", payload), True
