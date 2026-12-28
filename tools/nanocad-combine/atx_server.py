"""MCP substack for typed ATX/PRPR construction through the local native API."""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import ProxyHandler, Request, build_opener

DEFAULT_API_BASE = "http://127.0.0.1:8734/api"
TIMEOUT_SECONDS = 300
GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")


def schema(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


XML = {"type": "string", "minLength": 1, "maxLength": 8_000_000,
       "description": "Полная версия 1–3 EngineeringRepresentation с typed Assembly из PRPR_ATX."}
POINT = {"type": "number", "minimum": -1_000_000_000, "maximum": 1_000_000_000}
DOC = {"type": "string", "minLength": 1, "maxLength": 1024,
       "description": "Имя активного DWG из atx.catalog.list."}
FINGERPRINT = {"type": "string", "format": "uuid"}

ID = {"type": "integer", "minimum": 1}
TEXT = {"type": "string", "maxLength": 512}

TOOLS = [
    {"name": "spds.objects.find", "description": "Найти СПДС/PRPR-сущности по имени класса и типу объекта.",
     "inputSchema": schema({"classNameContains": TEXT, "kind": TEXT})},
    {"name": "spds.object.get", "description": "Прочитать СПДС-сущность по handle, включая тип и свойства.",
     "inputSchema": schema({"id": ID, "props": {"type": "boolean"}}, ["id"])},
    {"name": "spds.object.properties", "description": "Прочитать свойства СПДС-сущности.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "spds.object.params", "description": "Прочитать параметры и данные СПДС-сущности.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "spds.object.geometry", "description": "Прочитать геометрию СПДС-сущности.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "spds.object.connected", "description": "Найти связанные с СПДС-сущностью объекты.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "spds.object.group", "description": "Прочитать состав группы СПДС-сущности.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "spds.object.table", "description": "Прочитать содержимое табличной СПДС-сущности.",
     "inputSchema": schema({"id": ID}, ["id"])},
    {"name": "catalog.list", "description": "Показать активный ATX host, семь версионируемых data-профилей и найденные CustomEntity PRPR с состоянием адаптера.",
     "inputSchema": schema()},
    {"name": "scheme.preview", "description": "Без записи разобрать и проверить EngineeringRepresentation состава ATX. Проверка уникальности позиций по текущему чертежу выполняется повторно при apply.",
     "inputSchema": schema({"definitionXml": XML, "documentName": DOC, "documentFingerprint": FINGERPRINT,
                            "x": POINT, "y": POINT, "z": POINT},
                           ["definitionXml", "documentName", "documentFingerprint", "x", "y", "z"])},
    {"name": "scheme.apply", "description": "Вставить типизированный ATX/PRPR состав через нативный PRPR_ATX transaction backend. Запись требует confirm=true, UUID operationId и свежую идентичность DWG. Повтор UUID возвращает квитанцию без повторной вставки.",
     "inputSchema": schema({"definitionXml": XML, "documentName": DOC, "documentFingerprint": FINGERPRINT,
                            "x": POINT, "y": POINT, "z": POINT,
                            "operationId": {"type": "string", "format": "uuid"},
                            "confirm": {"type": "boolean", "const": True}},
                           ["definitionXml", "documentName", "documentFingerprint", "x", "y", "z", "operationId", "confirm"])},
]
TOOL_MAP = {tool["name"]: tool for tool in TOOLS}
READ_ENDPOINTS = {
    "spds.objects.find": "findObjects", "spds.object.get": "getObject",
    "spds.object.properties": "getProperties", "spds.object.params": "getParams",
    "spds.object.geometry": "getGeometry", "spds.object.connected": "getConnected",
    "spds.object.group": "getGroup", "spds.object.table": "getTable",
}
WRITE_TOOLS = {"scheme.apply"}
API_ENDPOINTS = frozenset({"atxCapabilities", "atxSchemeValidate", "atxSchemeApply"})
ALLOWED_ENDPOINTS = API_ENDPOINTS | frozenset(READ_ENDPOINTS.values())
OPENER = build_opener(ProxyHandler({}))


class BridgeError(RuntimeError):
    pass


class AtxBridge:
    API_ENDPOINTS = API_ENDPOINTS
    def __init__(self, api_base: str | None = None, timeout: int = TIMEOUT_SECONDS):
        base = (api_base or os.environ.get("NANOCAD_API_BASE") or DEFAULT_API_BASE).rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.query or parsed.fragment:
            raise BridgeError("NANOCAD_API_BASE must use plain HTTP on loopback")
        self.api_base = base
        self.timeout = timeout

    def post(self, endpoint: str, payload: dict[str, Any]) -> Any:
        if endpoint not in ALLOWED_ENDPOINTS:
            raise BridgeError("endpoint is not allowlisted")
        request = Request(f"{self.api_base}/{endpoint}",
                          data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
        try:
            with OPENER.open(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise BridgeError(f"HTTP {exc.code} at /{endpoint}: {body}") from exc
        except (URLError, TimeoutError) as exc:
            raise BridgeError(f"Native ATX API request failed; a submitted write may have unknown completion: {exc}") from exc

    @staticmethod
    def _validate(name: str, args: dict[str, Any]) -> None:
        if not isinstance(args, dict):
            raise BridgeError("arguments must be an object")
        props = TOOL_MAP[name]["inputSchema"]["properties"]
        required = TOOL_MAP[name]["inputSchema"].get("required", [])
        if set(args) - set(props) or set(required) - set(args):
            raise BridgeError("unknown or missing ATX arguments")
        if name == "catalog.list":
            return
        if name in READ_ENDPOINTS:
            if name == "spds.objects.find":
                if any(not isinstance(value, str) for value in args.values()):
                    raise BridgeError("search filters must be strings")
            elif type(args["id"]) is not int or args["id"] <= 0:
                raise BridgeError("id must be a positive integer handle")
            if name == "spds.object.get" and "props" in args and type(args["props"]) is not bool:
                raise BridgeError("props must be boolean")
            return
        for key in ("x", "y", "z"):
            if type(args[key]) not in (int, float):
                raise BridgeError(f"{key} must be a finite number")
        if not all(abs(float(args[k])) <= 1_000_000_000 for k in ("x", "y", "z")):
            raise BridgeError("placement coordinate is outside the supported range")
        for key in ("definitionXml", "documentName", "documentFingerprint"):
            if not isinstance(args[key], str) or not args[key]:
                raise BridgeError(f"{key} must be a non-empty string")
        if len(args["definitionXml"]) > 8_000_000:
            raise BridgeError("definitionXml exceeds 8 MB")
        if not GUID.fullmatch(args["documentFingerprint"]):
            raise BridgeError("documentFingerprint must be a UUID")
        if name == "scheme.apply":
            if args.get("confirm") is not True:
                raise BridgeError("write refused: scheme.apply requires confirm=true")
            if not GUID.fullmatch(args["operationId"]):
                raise BridgeError("operationId must be a UUID")

    def call_tool(self, name: str, args: dict[str, Any]) -> tuple[Any, bool]:
        if name not in TOOL_MAP:
            raise BridgeError(f"unknown ATX tool: {name}")
        self._validate(name, args)
        if name == "catalog.list":
            return self.post("atxCapabilities", {}), False
        if name in READ_ENDPOINTS:
            payload = dict(args)
            return self.post(READ_ENDPOINTS[name], payload), False
        payload = {key: args[key] for key in ("definitionXml", "documentName", "documentFingerprint", "x", "y", "z")}
        if name == "scheme.preview":
            return self.post("atxSchemeValidate", payload), False
        payload["operationId"] = args["operationId"]
        payload["confirm"] = True
        return self.post("atxSchemeApply", payload), True


def tool_result(data: Any, wrote: bool) -> dict[str, Any]:
    failed = isinstance(data, dict) and data.get("ok") is False
    return {"isError": failed, "content": [{"type": "text", "text": json.dumps(
        {"writeAttempted": wrote, "apiResult": data}, ensure_ascii=False)}]}


def dispatch(message: dict[str, Any], bridge: AtxBridge) -> dict[str, Any] | None:
    method = message.get("method")
    if method and method.startswith("notifications/"):
        return None
    if "id" not in message:
        return None
    response: dict[str, Any] = {"jsonrpc": "2.0", "id": message["id"]}
    params = message.get("params") or {}
    if method == "initialize":
        version = params.get("protocolVersion", "2024-11-05")
        response["result"] = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                              "serverInfo": {"name": "nanoCAD-atx", "version": "0.1.0"}}
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        response["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            name = str(params.get("name", ""))
            data, wrote = bridge.call_tool(name, params.get("arguments") or {})
            response["result"] = tool_result(data, wrote)
        except Exception as exc:
            response["result"] = {"isError": True, "content": [{"type": "text", "text": str(exc) +
                ". Проверить состояние nanoCAD перед повтором записи."}]}
    else:
        response["error"] = {"code": -32601, "message": f"Method not found: {method}"}
    return response


def main() -> int:
    try:
        bridge = AtxBridge()
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try:
            message = json.loads(line)
            response = dispatch(message, bridge)
            if response is not None:
                print(json.dumps(response, ensure_ascii=False, separators=(",", ":")), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32700, "message": str(exc)}}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
