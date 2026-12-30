#!/usr/bin/env python3
"""Minimal stdio MCP bridge to the loopback PRPR_APISTART_NC host API."""

from __future__ import annotations

import json
import os
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

SERVER_NAME = "nanocad-spds"
SERVER_VERSION = "0.1.0"
DEFAULT_API_BASE = "http://127.0.0.1:8734/api"
TIMEOUT_SECONDS = 30


def obj_schema(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


NATIVE_READ_STEPS = {"describe", "inspect", "reportdump", "reportobjects", "reportfilters"}
NATIVE_WRITE_STEPS = {
    "group", "groupparts", "groupbin", "param", "marker", "markerfull", "markerset", "markerlink", "markerref", "groupcreate",
    "table", "trace", "connector", "connect",
    "reportarea", "reportpreset", "reportrebuild", "reportfiltername", "reportcells", "reporttrigger", "tablesave",
}

TOOLS: list[dict[str, Any]] = [
    {"name": "nanocad.ping", "description": "Check the local nanoCAD host API.", "inputSchema": obj_schema()},
    {"name": "document.debug", "description": "Read active document and host counts.", "inputSchema": obj_schema()},
    {"name": "drawing.objects.find", "description": "Find objects in the active DWG.", "inputSchema": obj_schema({"classNameContains": {"type": "string"}, "kind": {"type": "string"}})},
    {"name": "drawing.object.get", "description": "Read one DWG object and selected properties.", "inputSchema": obj_schema({"id": {"type": "integer"}, "props": {"type": "array", "items": {"type": "string"}}}, ["id"])},
    {"name": "drawing.object.params", "description": "Read public parameters of one SPDS/parametric object.", "inputSchema": obj_schema({"id": {"type": "integer"}}, ["id"])},
    {"name": "drawing.entity.kind", "description": "Read geometry of primitives the CAD bridge reports as Unknown (PolyFaceMesh, Solid, Trace, Leader, Ole2Frame, Viewport, SPDS ImpCurve proxy).", "inputSchema": obj_schema({"id": {"type": "integer"}, "maxVertices": {"type": "integer"}}, ["id"])},
    {"name": "drawing.table.get", "description": "Read McTable cells, formulas, and report rows.", "inputSchema": obj_schema({"id": {"type": "integer"}}, ["id"])},
    {"name": "drawing.table.filters.dump", "description": "Inspect serialized McSelectionSet filters on ReportSource rows.", "inputSchema": obj_schema({"id": {"type": "integer"}}, ["id"])},
    {"name": "drawing.table.filter.enumerate", "description": "Enumerate object IDs from a ReportSource filter.", "inputSchema": obj_schema({"id": {"type": "integer"}, "row": {"type": "integer"}, "max": {"type": "integer"}}, ["id", "row"])},
    {"name": "drawing.table.rows.heights", "description": "Read native table row height and hidden-state diagnostics.", "inputSchema": obj_schema({"id": {"type": "integer"}, "max": {"type": "integer"}}, ["id"])},
    {"name": "drawing.object.param.set", "description": "Set one public object parameter. Requires confirm=true.", "inputSchema": obj_schema({"id": {"type": "integer"}, "name": {"type": "string"}, "value": {}, "confirm": {"type": "boolean"}}, ["id", "name", "value", "confirm"])},
    {"name": "drawing.table.cell.formula.set", "description": "Set one McTable formula. Requires confirm=true.", "inputSchema": obj_schema({"id": {"type": "integer"}, "row": {"type": "integer"}, "col": {"type": "integer"}, "formula": {"type": "string"}, "confirm": {"type": "boolean"}}, ["id", "row", "col", "formula", "confirm"])},
    {"name": "drawing.table.row.copy", "description": "Copy/insert a McTable row, including its native filter when supported. Requires confirm=true.", "inputSchema": obj_schema({"id": {"type": "integer"}, "sourceRow": {"type": "integer"}, "destinationRow": {"type": "integer"}, "count": {"type": "integer"}, "copyFormat": {"type": "boolean"}, "confirm": {"type": "boolean"}}, ["id", "sourceRow", "destinationRow", "confirm"])},
    {"name": "drawing.table.report.rebuild", "description": "Rebuild a native McTable report. Requires confirm=true.", "inputSchema": obj_schema({"id": {"type": "integer"}, "confirm": {"type": "boolean"}}, ["id", "confirm"])},
    {"name": "drawing.objects.corner.renumber", "description": "Dry-run or apply dense positions for supported corner-material slots. Writes require confirm=true.", "inputSchema": obj_schema({"dryRun": {"type": "boolean"}, "confirm": {"type": "boolean"}})},
    {"name": "drawing.save", "description": "Save the active DWG or SaveAs to path. Requires confirm=true.", "inputSchema": obj_schema({"path": {"type": "string"}, "confirm": {"type": "boolean"}}, ["confirm"])},
    {"name": "drawing.documents.list", "description": "List open nanoCAD documents, paths and the active drawing.", "inputSchema": obj_schema()},
    {"name": "drawing.document.close", "description": "Close an open drawing. save=true saves a named DWG first. Closing without save requires discard=true. Requires confirm=true.", "inputSchema": obj_schema({"path": {"type": "string"}, "save": {"type": "boolean"}, "discard": {"type": "boolean"}, "confirm": {"type": "boolean"}}, ["path", "confirm"])},
    {"name": "drawing.objects.copy", "description": "Copy objects, including paper-space SPDS objects, from an open source DWG into the model of the active target DWG. ids are decimal handles. Optional dx/dy shift the copies. Requires confirm=true.", "inputSchema": obj_schema({"sourcePath": {"type": "string"}, "targetPath": {"type": "string"}, "ids": {"type": "array", "items": {"type": "integer"}}, "dx": {"type": "number"}, "dy": {"type": "number"}, "confirm": {"type": "boolean"}}, ["sourcePath", "targetPath", "ids", "confirm"])},
    {"name": "drawing.table.create", "description": (
        "Create a native SPDS table (McTable) with filled rows instead of drawing grid lines and text. "
        "x/y is the table top-left corner; columns/rows are widths/heights in mm; cells is row-major text; "
        "merges are [top, left, bottom, right]; borders are lineweights in 1/100 mm. Writes only when documentPath "
        "is the active drawing. Requires confirm=true."),
     "inputSchema": obj_schema({
         "documentPath": {"type": "string"},
         "x": {"type": "number"}, "y": {"type": "number"},
         "columns": {"type": "array", "minItems": 1, "items": {"type": "number", "exclusiveMinimum": 0}},
         "rows": {"type": "array", "minItems": 1, "items": {"type": "number", "exclusiveMinimum": 0}},
         "cells": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
         "merges": {"type": "array", "items": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer", "minimum": 0}}},
         "textHeight": {"type": "number", "exclusiveMinimum": 0},
         "textStyle": {"type": "string"},
         "textScale": {"type": "number", "exclusiveMinimum": 0},
         "columnAlign": {"type": "array", "items": {"enum": ["left", "center", "right"]}},
         "verticalAlign": {"enum": ["top", "center", "bottom"]},
         "wrap": {"type": "boolean"},
         "cellStyle": {"type": "array", "items": obj_schema({
             "row": {"type": "integer", "minimum": 0}, "col": {"type": "integer", "minimum": 0},
             "h": {"enum": ["left", "center", "right"]}, "v": {"enum": ["top", "center", "bottom"]},
             "textHeight": {"type": "number", "exclusiveMinimum": 0}, "angle": {"type": "number"}}, ["row", "col"])},
         "borders": obj_schema({"inner": {"type": "integer", "minimum": 0}, "outer": {"type": "integer", "minimum": 0},
                                "vertical": {"type": "integer", "minimum": 0}}),
         "rowBorders": {"type": "array", "items": obj_schema({
             "row": {"type": "integer", "minimum": 0}, "side": {"enum": ["Top", "Bottom", "Left", "Right", "All"]},
             "weight": {"type": "integer", "minimum": 0}}, ["row", "side"])},
         "layer": {"type": "string"},
         "title": {"type": "string"},
         "confirm": {"type": "boolean"},
     }, ["documentPath", "x", "y", "columns", "rows", "cells", "confirm"])},
    {"name": "drawing.table.cells.set", "description": "Fill cells of an existing McTable. Writes only when documentPath is the active drawing. Requires confirm=true.",
     "inputSchema": obj_schema({
         "documentPath": {"type": "string"}, "id": {"type": "integer"},
         "cells": {"type": "array", "minItems": 1, "items": obj_schema({
             "row": {"type": "integer", "minimum": 0}, "col": {"type": "integer", "minimum": 0}, "text": {"type": "string"}},
             ["row", "col", "text"])},
         "confirm": {"type": "boolean"},
     }, ["documentPath", "id", "cells", "confirm"])},
    {"name": "drawing.format.create", "description": (
        "Create a native SPDS sheet format (McFormat: frame and title block) instead of drawing it with primitives. "
        "x/y is the frame lower-left corner. fields fills title-block ObjectProperties by name; the result lists "
        "fieldNames and reports unknownFields. template is the SPDS stamp/format MCSUID; without it the host "
        "loads the default SPDS title block. donorPath copies a stamped McFormat from a donor DWG when the "
        "new format has no title block. Writes only when documentPath is the active drawing. Requires confirm=true."),
     "inputSchema": obj_schema({
         "documentPath": {"type": "string"},
         "x": {"type": "number"}, "y": {"type": "number"},
         "format": {"enum": ["A0", "A1", "A2", "A3", "A4", "A5"]},
         "horizontal": {"type": "boolean"},
         "multiplicity": {"type": "integer", "minimum": 1},
         "standard": {"enum": ["SPDS", "GOST"]},
         "first": {"type": "boolean"},
         "autonum": {"type": "boolean"},
         "name": {"type": "string"},
         "sheet": {"type": "integer", "minimum": 1},
         "sheetCount": {"type": "integer", "minimum": 1},
         "textStyle": {"type": "string"},
         "layer": {"type": "string"},
         "fields": {"type": "object", "additionalProperties": {"type": "string"}},
         "template": {"type": "string"},
         "donorPath": {"type": "string"},
         "confirm": {"type": "boolean"},
     }, ["documentPath", "x", "y", "format", "confirm"])},
    {"name": "drawing.format.fields.set", "description": (
        "Fill title-block fields of an existing McFormat and optionally move its origin. "
        "Requires documentPath of the active drawing and confirm=true."),
     "inputSchema": obj_schema({
         "documentPath": {"type": "string"},
         "id": {"type": "integer"},
         "x": {"type": "number"}, "y": {"type": "number"},
         "name": {"type": "string"},
         "sheet": {"type": "integer", "minimum": 1},
         "sheetCount": {"type": "integer", "minimum": 1},
         "layer": {"type": "string"},
         "first": {"type": "boolean"},
         "fields": {"type": "object", "additionalProperties": {"type": "string"}},
         "confirm": {"type": "boolean"},
     }, ["documentPath", "id", "confirm"])},
    {"name": "drawing.format.names", "description": "List format designations accepted by McFormat.", "inputSchema": obj_schema()},
    {"name": "spds.native", "description": (
        "SPDS objects from the element database and native report tables (/api/svpNative). "
        "Read steps: describe {type}, inspect {id}, reportdump {id}, reportobjects {id,row}, reportfilters {id}. "
        "Drawing writes (confirm=true): group/marker/table/param {mcsuid,x,y}, trace/connector {mcsuid,points,...}, "
        "connect {trace,connector}, reportarea {id,ids,area}, reportpreset {id,ids}, reportrebuild {id}, "
        "reportfiltername {id,source,name,area}, reportcells {id,cells:[{source,col,formula}]}, reporttrigger {id}. "
        "Database write: tablesave {id} creates a new table prototype element (confirm=true and confirmDatabase=true). "
        "Every step except describe/inspect runs only when documentPath is the active drawing. "
        "A report from the database is dry until its filters search the Document and a ReportSource formula changes: "
        "reportfiltername/reportarea, then reporttrigger."),
     "inputSchema": obj_schema({
         "step": {"enum": sorted(NATIVE_READ_STEPS | NATIVE_WRITE_STEPS)},
         "documentPath": {"type": "string"},
         "params": {"type": "object"},
         "confirm": {"type": "boolean"},
         "confirmDatabase": {"type": "boolean"},
     }, ["step"])},
    {"name": "drawing.view.zoom_extents", "description": (
        "Zoom the active drawing view to its extents. Changes only the view, not drawing content; "
        "use it after creating geometry when the CAD bridge camera tools are unavailable."),
     "inputSchema": obj_schema()},
]

AUTHORING_ROUTES = {
    "drawing.table.create": "tableCreate",
    "drawing.table.cells.set": "tableCellsSet",
    "drawing.format.create": "formatCreate",
    "drawing.format.fields.set": "formatFieldsSet",
}

READ_ROUTES: dict[str, tuple[str, dict[str, str]]] = {
    "nanocad.ping": ("ping", {}),
    "document.debug": ("debug", {}),
    "drawing.objects.find": ("findObjects", {"classNameContains": "classNameContains", "kind": "kind"}),
    "drawing.object.get": ("getObject", {"id": "id", "props": "props"}),
    "drawing.object.params": ("getParams", {"id": "id"}),
    "drawing.entity.kind": ("entityKind", {"id": "id", "maxVertices": "maxVertices"}),
    "drawing.table.get": ("getTable", {"id": "id"}),
    "drawing.table.filters.dump": ("filterDump", {"id": "id"}),
    "drawing.table.filter.enumerate": ("filterObjects", {"id": "id", "row": "row", "max": "max"}),
    "drawing.table.rows.heights": ("rowHeights", {"id": "id", "max": "max"}),
    "drawing.format.names": ("formatNames", {}),
    "drawing.view.zoom_extents": ("zoomExtents", {}),
    "drawing.documents.list": ("documentList", {}),
}
WRITE_TOOLS = {
    "drawing.object.param.set",
    "drawing.table.cell.formula.set",
    "drawing.table.row.copy",
    "drawing.table.report.rebuild",
    "drawing.save",
    "drawing.document.close",
    "drawing.objects.copy",
    *AUTHORING_ROUTES,
}


class BridgeError(RuntimeError):
    pass


class NanoCadBridge:
    def __init__(self, api_base: str | None = None, timeout: int = TIMEOUT_SECONDS):
        base = (api_base or os.environ.get("NANOCAD_API_BASE") or DEFAULT_API_BASE).rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise BridgeError("NANOCAD_API_BASE must use HTTP on loopback only")
        self.api_base = base
        self.timeout = timeout

    def post(self, endpoint: str, payload: dict[str, Any]) -> Any:
        if endpoint not in {
            "ping", "debug", "findObjects", "getObject", "getParams", "entityKind", "getTable", "filterDump",
            "getMarkerLogic", "getMarkersLogic", "getGroup", "getGeometry", "explainRawFormulas", "parseFormula",
            "filterObjects", "rowHeights", "paramSet", "cellFormulaSet", "invoke",
            "reportRebuild", "cornerMatRenumber", "saveDrawing",
            "tableCreate", "tableCellsSet", "formatCreate", "formatFieldsSet", "formatNames", "zoomExtents", "svpNative",
            "blockCreate", "blockInsert", "blockSetAttributes", "blockInspect", "getConnected",
            "documentList", "documentClose", "copyObjects",
            "spdsDbImportMcdi", "spdsDbExportMcdi",
        }:
            raise BridgeError("endpoint is not allowlisted")
        request = Request(
            f"{self.api_base}/{endpoint}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise BridgeError(f"HTTP {exc.code} at /{endpoint}: {body}") from exc
        except (URLError, TimeoutError) as exc:
            raise BridgeError(f"Host API request to /{endpoint} failed; a write may have unknown completion: {exc}") from exc

    @staticmethod
    def _active_doc() -> str | None:
        return None

    def call_tool(self, name: str, supplied: dict[str, Any]) -> tuple[Any, bool]:
        args = dict(supplied)
        wrote = True
        if name == "spds.native":
            return self._native(args)
        if name in READ_ROUTES:
            endpoint, mapping = READ_ROUTES[name]
            payload = {target: args[source] for source, target in mapping.items() if source in args}
            data = self.post(endpoint, payload)
            return data, False

        if name in WRITE_TOOLS and args.pop("confirm", False) is not True:
            raise BridgeError("write refused: this tool requires confirm=true")

        if name in AUTHORING_ROUTES:
            if not str(args.get("documentPath") or "").strip():
                raise BridgeError("write refused: documentPath is required")
            payload = args
            endpoint = AUTHORING_ROUTES[name]
        elif name == "drawing.object.param.set":
            payload = {key: args[key] for key in ("id", "name", "value")}
            payload["updateRelated"] = True
            endpoint = "paramSet"
        elif name == "drawing.table.cell.formula.set":
            payload = {key: args[key] for key in ("id", "row", "col", "formula")}
            endpoint = "cellFormulaSet"
        elif name == "drawing.table.row.copy":
            payload = {
                "id": args["id"], "method": "CopyRow", "a": str(args["sourceRow"]),
                "b": str(args["destinationRow"]), "c": str(args.get("count", 1)),
                "d": str(args.get("copyFormat", True)).lower(),
            }
            endpoint = "invoke"
        elif name == "drawing.table.report.rebuild":
            payload = {"id": args["id"]}
            endpoint = "reportRebuild"
        elif name == "drawing.objects.corner.renumber":
            dry_run = args.get("dryRun", True)
            if not dry_run and supplied.get("confirm") is not True:
                raise BridgeError("write refused: applying renumbering requires confirm=true")
            payload = {"dryRun": dry_run}
            endpoint = "cornerMatRenumber"
            wrote = not dry_run
        elif name == "drawing.save":
            payload = {"path": args["path"]} if args.get("path") else {}
            endpoint = "saveDrawing"
        elif name == "drawing.document.close":
            payload = {"path": args["path"], "save": bool(args.get("save")), "discard": bool(args.get("discard"))}
            endpoint = "documentClose"
        elif name == "drawing.objects.copy":
            if not str(args.get("targetPath") or "").strip():
                raise BridgeError("write refused: targetPath is required")
            payload = {key: args[key] for key in ("sourcePath", "targetPath", "ids", "dx", "dy") if key in args}
            endpoint = "copyObjects"
        else:
            raise BridgeError(f"unknown tool: {name}")
        data = self.post(endpoint, payload)
        return data, wrote

    def _native(self, args: dict[str, Any]) -> tuple[Any, bool]:
        step = str(args.get("step") or "")
        if step not in NATIVE_READ_STEPS | NATIVE_WRITE_STEPS:
            raise BridgeError(f"unknown spds.native step: {step}")
        wrote = step in NATIVE_WRITE_STEPS
        if wrote and args.get("confirm") is not True:
            raise BridgeError("write refused: this step requires confirm=true")
        if step == "tablesave" and args.get("confirmDatabase") is not True:
            raise BridgeError("write refused: tablesave writes the SPDS database and requires confirmDatabase=true")
        document = str(args.get("documentPath") or "").strip()
        if step not in {"describe", "inspect"} and not document:
            raise BridgeError("refused: documentPath is required")
        params = args.get("params") or {}
        if not isinstance(params, dict):
            raise BridgeError("params must be an object")
        payload = {**params, "step": step, "document": document}
        return self.post("svpNative", payload), wrote


def tool_result(data: Any, wrote: bool) -> dict[str, Any]:
    envelope = {"writeAttempted": wrote, "apiResult": data}
    failed = isinstance(data, dict) and data.get("ok") is False
    return {"content": [{"type": "text", "text": json.dumps(envelope, ensure_ascii=False)}], "isError": failed}


def dispatch(message: dict[str, Any], bridge: NanoCadBridge) -> dict[str, Any] | None:
    method = message.get("method")
    request_id = message.get("id")
    if method == "notifications/initialized" or (method and method.startswith("notifications/")):
        return None
    if method == "initialize":
        params = message.get("params") or {}
        version = params.get("protocolVersion", "2024-11-05")
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            result, wrote = bridge.call_tool(str(params.get("name", "")), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": request_id, "result": tool_result(result, wrote)}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": str(exc)}], "isError": True,
            }}
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    try:
        bridge = NanoCadBridge()
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    for line in sys.stdin:
        message: Any = None
        try:
            message = json.loads(line)
            response = dispatch(message, bridge)
            if response is not None and "id" in message:
                sys.stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            request_id = message.get("id") if isinstance(message, dict) else None
            response = {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
