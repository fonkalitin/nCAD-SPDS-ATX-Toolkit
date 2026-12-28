"""MCP-инструменты учебных схем соединений внешних проводок публичного пакета."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "runtime" / "nc2-venv" / "Scripts" / "python.exe"
EXAMPLES = ROOT / "examples" / "svp"
BOOK_GEN = ROOT / "knowledge" / "atx" / "etalon" / "svp_book" / "gen_svp.py"
BOOK_SOURCE = EXAMPLES / "svp_book" / "source.json"
GENERATORS = {
    "svp_3pt_2ls": ROOT / "knowledge" / "atx" / "etalon" / "svp_3pt_2ls" / "gen_svp.py",
    "svp_2tt_pt_ls": ROOT / "knowledge" / "atx" / "etalon" / "svp_2tt_pt_ls" / "gen_svp_2TT_PT_LS.py",
    "svp_2ft_lt_tt": ROOT / "knowledge" / "atx" / "etalon" / "svp_2ft_lt_tt" / "gen_svp_2FT_LT_TT.py",
}
BOOK = ROOT / "tools" / "svp" / "build_svp_book.py"
TIMEOUT = 300


def book_sheets() -> dict[str, dict[str, Any]]:
    if not BOOK_SOURCE.is_file():
        return {}
    payload = json.loads(BOOK_SOURCE.read_text(encoding="utf-8"))
    return {row["id"]: row for row in payload.get("sheets") or []}


def schema(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


TOOLS = [
    {
        "name": "sheets.list",
        "description": "Список учебных листов СВП публичного пакета: состав, коробка и маршруты.",
        "inputSchema": schema(),
    },
    {
        "name": "scheme.preview",
        "description": "Собрать DXF учебного листа без nanoCAD. Пишет только в runtime/.",
        "inputSchema": schema(
            {"sheet": {"type": "string"}, "out": {"type": "string"}},
            ["sheet"],
        ),
    },
    {
        "name": "book.build",
        "description": "Собрать учебные листы СВП в один DWG слева направо. Требует confirm=true и свободный путь --out.",
        "inputSchema": schema(
            {"out": {"type": "string"}, "confirm": {"type": "boolean", "const": True}},
            ["out", "confirm"],
        ),
    },
]
TOOL_MAP = {tool["name"]: tool for tool in TOOLS}


class BridgeError(RuntimeError):
    pass


def _python() -> str:
    return str(PY if PY.exists() else sys.executable)


def sheets_list() -> dict[str, Any]:
    rows = []
    for sheet_id, generator in GENERATORS.items():
        source = EXAMPLES / sheet_id / "source.json"
        payload = json.loads(source.read_text(encoding="utf-8")) if source.is_file() else {}
        rows.append(
            {
                "id": sheet_id,
                "title": payload.get("title"),
                "stamp": payload.get("stamp"),
                "junction_box": payload.get("junction_box"),
                "devices": payload.get("devices"),
                "generator": str(generator.relative_to(ROOT)).replace("\\", "/"),
                "source": str(source.relative_to(ROOT)).replace("\\", "/"),
            }
        )
    for sheet_id, payload in book_sheets().items():
        rows.append(
            {
                "id": sheet_id,
                "title": payload.get("title"),
                "stamp": "XXXX-XX-АТХ2",
                "junction_box": payload.get("junction_box"),
                "devices": payload.get("devices"),
                "generator": str(BOOK_GEN.relative_to(ROOT)).replace("\\", "/"),
                "source": str(BOOK_SOURCE.relative_to(ROOT)).replace("\\", "/"),
            }
        )
    return {"ok": True, "count": len(rows), "sheets": rows}


def scheme_preview(sheet: str, out: str | None) -> dict[str, Any]:
    book = book_sheets()
    if sheet not in GENERATORS and sheet not in book:
        raise BridgeError("неизвестный учебный лист: " + sheet)
    generator = GENERATORS.get(sheet, BOOK_GEN)
    target = Path(out) if out else ROOT / "runtime" / "svp" / f"{sheet}_preview.dxf"
    target = target if target.is_absolute() else ROOT / target
    runtime_root = (ROOT / "runtime").resolve()
    if runtime_root not in target.resolve().parents and target.resolve() != runtime_root:
        raise BridgeError("preview пишет только в runtime/")
    target.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if sheet in book:
        env["SVP_SHEET"] = sheet
    proc = subprocess.run(
        [_python(), "-u", str(ROOT / "tools" / "svp" / "build_svp.py"), str(generator), "--out", str(target), "--dxf-only"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=TIMEOUT,
        env=env,
    )
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "out": str(target),
        "stdout": proc.stdout[-8000:],
        "stderr": proc.stderr[-4000:],
    }


def book_build(out: str, confirm: bool) -> dict[str, Any]:
    if confirm is not True:
        raise BridgeError("write refused: book.build requires confirm=true")
    target = Path(out)
    target = target if target.is_absolute() else ROOT / target
    runtime_root = (ROOT / "runtime").resolve()
    if runtime_root not in target.resolve().parents and target.resolve() != runtime_root:
        raise BridgeError("book.build пишет только в runtime/")
    if target.exists():
        raise BridgeError("существующий DWG не перезаписывается: " + str(target))
    proc = subprocess.run(
        [_python(), "-u", str(BOOK), "--out", str(target)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=1800,
    )
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "out": str(target),
        "stdout": proc.stdout[-8000:],
        "stderr": proc.stderr[-4000:],
    }


def call_tool(name: str, args: dict[str, Any]) -> tuple[Any, bool]:
    if name not in TOOL_MAP:
        raise BridgeError("unknown SVP tool: " + name)
    props = TOOL_MAP[name]["inputSchema"]["properties"]
    required = TOOL_MAP[name]["inputSchema"].get("required", [])
    if set(args) - set(props) or set(required) - set(args):
        raise BridgeError("unknown or missing SVP arguments")
    if name == "sheets.list":
        return sheets_list(), False
    if name == "book.build":
        return book_build(str(args["out"]), bool(args.get("confirm"))), True
    return scheme_preview(str(args["sheet"]), args.get("out")), False


def tool_result(data: Any, wrote: bool) -> dict[str, Any]:
    failed = isinstance(data, dict) and data.get("ok") is False
    return {
        "isError": failed,
        "content": [{"type": "text", "text": json.dumps({"writeAttempted": wrote, "apiResult": data}, ensure_ascii=False)}],
    }


def dispatch(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    if method and method.startswith("notifications/"):
        return None
    if "id" not in message:
        return None
    response: dict[str, Any] = {"jsonrpc": "2.0", "id": message["id"]}
    params = message.get("params") or {}
    if method == "initialize":
        version = params.get("protocolVersion", "2024-11-05")
        response["result"] = {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "nanoCAD-svp", "version": "0.1.0"},
        }
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        response["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            data, wrote = call_tool(str(params.get("name", "")), params.get("arguments") or {})
            response["result"] = tool_result(data, wrote)
        except Exception as exc:
            response["result"] = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    else:
        response["error"] = {"code": -32601, "message": f"Method not found: {method}"}
    return response


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try:
            message = json.loads(line)
            response = dispatch(message)
            if response is not None:
                print(json.dumps(response, ensure_ascii=False, separators=(",", ":")), flush=True)
        except Exception as exc:
            print(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}, ensure_ascii=False),
                flush=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
