"""Высокоуровневые MCP-инструменты: блоки с атрибутами/полями ACAD и маркеры СПДС со связями.

Модуль подключается к spds_server.py (бэкенд spds шлюза nanocad-combine), поэтому публичные
имена инструментов в шлюзе: spds__blocks.* и spds__markers.*.

Запись намеренно крупнозернистая (один вызов = одно логическое действие) и всегда требует
documentPath активного чертежа и confirm=true; чтение — без confirm.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

# Шаблоны БД СПДС, проверенные в 207/208 (только чтение; фактические MCSUID из nspds260).
KNOWN_TEMPLATES: dict[str, dict[str, Any]] = {
    "КИПиА на схеме внешних": {"mcsuid": 5767403248786411062, "class": 648, "kind": "McUMarker"},
    "Кабельный маркер": {"mcsuid": 5079389768976474628, "class": 648, "kind": "McUMarker"},
    "Кабельный маркер коробки": {"mcsuid": 6041628151032438463, "class": 648, "kind": "McUMarker"},
    "Длина кабеля": {"mcsuid": 5867240038996249724, "class": 648, "kind": "McUMarker"},
    "Кабель и способ прокладки": {"mcsuid": 5779737567157818921, "class": 648, "kind": "McUMarker"},
    "Заземление (PE/FE)": {"mcsuid": 6071661467881437979, "class": 648, "kind": "McUMarker"},
    "КИП-ОЛ-Дистанционный": {"mcsuid": 4946786455705267953, "class": 648, "kind": "McUMarker"},
    "Кабель КИПиА": {"mcsuid": 5338861761166525758, "class": 821, "kind": "McTraceObj2"},
    "Точка подключения кабеля": {"mcsuid": 4974481704552484601, "class": 820, "kind": "McConnectorObj2"},
    "Клеммная коробка": {"mcsuid": 5246987148440947793, "class": 647, "kind": "McParametricObject"},
    "Коробка с 1 кабелем": {"mcsuid": 5890347166962791695, "class": 650, "kind": "McGroup"},
    "КИП с кабелем v1": {"mcsuid": 6129448862968939297, "class": 650, "kind": "McGroup"},
    "КИП с преобразователем и кабелями": {"mcsuid": 5785006546606330900, "class": 650, "kind": "McGroup"},
    "Перечень КИПиА на схеме внешних (NEW)": {"mcsuid": 5266417160531154474, "class": 601, "kind": "McTable"},
    "Угловая спецификация для схемы внешних (ver.3)": {"mcsuid": 5577592112116068051, "class": 601, "kind": "McTable"},
    "Перечень элементов": {"mcsuid": 5525139739717999387, "class": 601, "kind": "McTable"},
    "Перечень КИПиА на схеме внешних": {"mcsuid": 6249562628425526513, "class": 601, "kind": "McTable"},
}


def _obj(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


_DOC = {"type": "string", "description": "Полный путь активного DWG (должен совпадать с активным документом)."}
_CONFIRM = {"type": "boolean", "description": "Для записи обязательно true."}
_VALUES = {"type": "object", "additionalProperties": {"type": ["string", "number", "boolean"]}}
_ATTR_SPEC = _obj({
    "tag": {"type": "string"},
    "default": {"type": "string"},
    "prompt": {"type": "string"},
    "x": {"type": "number"}, "y": {"type": "number"},
    "height": {"type": "number"},
    "rotation": {"type": "number", "description": "Градусы."},
    "layer": {"type": "string"},
    "style": {"type": "string"},
    "halign": {"enum": ["left", "center", "right", "middle"]},
    "valign": {"enum": ["base", "bottom", "middle", "top"]},
    "invisible": {"type": "boolean", "description": "Скрытый атрибут (для подсчёта/отчётов)."},
    "constant": {"type": "boolean"},
    "preset": {"type": "boolean"},
    "verify": {"type": "boolean"},
    "lock": {"type": "boolean"},
    "color": {"type": "integer"},
    "field": {"type": "string", "description": "Шаблон связанного поля ACAD, например 'C-{POSITION}' или '{POSITION}-1'; {TAG} — ссылка на другой атрибут блока."},
}, ["tag"])
_PRIM_SPEC = _obj({
    "type": {"enum": ["line", "polyline", "circle", "arc", "text"]},
    "layer": {"type": "string"},
    "color": {"type": "integer"},
}, ["type"])
_MARKER_LINK = _obj({
    "tag": {"type": "string", "description": "Атрибут (свойство) маркера-приёмника."},
    "target": {"type": "integer", "description": "Handle объекта-источника (свойства)."},
    "sourceProp": {"type": "string", "description": "Имя свойства-источника (по умолчанию = tag)."},
    "propertyType": {"enum": ["Object", "Field", "Project", "Unknown"]},
    "feedType": {"type": "integer", "description": "1 = двусторонняя, 2 = односторонняя."},
}, ["tag", "target"])

TOOLS: list[dict[str, Any]] = [
    {
        "name": "blocks.create",
        "description": (
            "Создать определение блока в активном DWG с геометрией (line/polyline/circle/arc/text), "
            "атрибутами ATTDEF (видимыми и скрытыми) и связанными полями ACAD. field=\"C-{POSITION}\" "
            "создаёт поле, которое подставляет значение атрибута POSITION и обновляется при его изменении. "
            "Один вызов, требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "name": {"type": "string"},
            "baseX": {"type": "number"}, "baseY": {"type": "number"},
            "textStyle": {"type": "string"},
            "createLayers": {"type": "boolean"},
            "primitives": {"type": "array", "items": _PRIM_SPEC},
            "attributes": {"type": "array", "items": _ATTR_SPEC},
            "confirm": _CONFIRM,
        }, ["documentPath", "name", "primitives", "attributes", "confirm"]),
    },
    {
        "name": "blocks.insert",
        "description": (
            "Вставить определённый блок в текущее пространство активного DWG с масштабом/поворотом "
            "(градусы) и значениями атрибутов; поля пересчитываются под атрибуты этой вставки. "
            "Возвращает handle вставки. Требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "name": {"type": "string"},
            "x": {"type": "number"}, "y": {"type": "number"},
            "scale": {"type": "number"},
            "rotation": {"type": "number", "description": "Градусы."},
            "layer": {"type": "string"},
            "values": _VALUES,
            "confirm": _CONFIRM,
        }, ["documentPath", "name", "x", "y", "confirm"]),
    },
    {
        "name": "blocks.set_attributes",
        "description": (
            "Изменить значения обычных атрибутов вставки блока и пересчитать связанные поля ACAD "
            "(например, POSITION -> C-INST1 и INST1-1…). Атрибуты-поля пропускаются. "
            "Требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "id": {"type": "integer", "description": "Handle вставки блока."},
            "values": _VALUES,
            "confirm": _CONFIRM,
        }, ["documentPath", "id", "values", "confirm"]),
    },
    {
        "name": "blocks.inspect",
        "description": (
            "Прочитать определение блока (по name или handle) или вставку (по id): атрибуты, "
            "флаги hidden/constant/preset, коды и значения полей ACAD. Только чтение."),
        "inputSchema": _obj({
            "name": {"type": "string"},
            "id": {"type": "integer"},
        }),
    },
    {
        "name": "markers.create",
        "description": (
            "Создать McUMarker из шаблона БД СПДС (mcsuid или известное имя template) в активном DWG: "
            "точка вставки, свойства params и нативные feedback-связи links (SetFeedBackAtribute). "
            "Один вызов с одной точкой отмены; требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "mcsuid": {"type": "integer"},
            "template": {"type": "string", "description": "Имя из markers.templates, если mcsuid не задан."},
            "x": {"type": "number"}, "y": {"type": "number"},
            "params": _VALUES,
            "links": {"type": "array", "items": _MARKER_LINK},
            "confirm": _CONFIRM,
        }, ["documentPath", "x", "y", "confirm"]),
    },
    {
        "name": "markers.update",
        "description": (
            "Записать свойства (ObjectProperties/SystemProperties/CustomProperties) существующего "
            "маркера/объекта СПДС по handle. Требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "id": {"type": "integer", "description": "Handle маркера/объекта."},
            "params": _VALUES,
            "confirm": _CONFIRM,
        }, ["documentPath", "id", "params", "confirm"]),
    },
    {
        "name": "markers.link",
        "description": (
            "Создать нативную feedback-связь атрибута маркера McUMarker с объектом/свойством "
            "(SetFeedBackAtribute): tag — свойство маркера, target — handle источника, sourceProp — "
            "свойство источника, propertyType Object|Field|Project, feedType 1 (двусторонняя) или "
            "2 (односторонняя). Требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "id": {"type": "integer", "description": "Handle маркера-приёмника."},
            "tag": {"type": "string"},
            "target": {"type": "integer"},
            "sourceProp": {"type": "string"},
            "propertyType": {"enum": ["Object", "Field", "Project", "Unknown"]},
            "feedType": {"type": "integer"},
            "confirm": _CONFIRM,
        }, ["documentPath", "id", "tag", "target", "confirm"]),
    },
    {
        "name": "markers.reference",
        "description": (
            "Создать одностороннюю RTF-ссылку свойства (ReferenceInfo + McDbObject.AddReference): "
            "строковое свойство tag приёмника обновляется из sourceProp источника target. "
            "В отличие от markers.link (SetFeedBackAtribute), это ReferenceInfo-ссылка; "
            "требует documentPath активного чертежа и confirm=true."),
        "inputSchema": _obj({
            "documentPath": _DOC,
            "id": {"type": "integer", "description": "Handle объекта-приёмника (маркер/таблица/параметрический)."},
            "tag": {"type": "string", "description": "Строковое свойство-приёмник."},
            "target": {"type": "integer", "description": "Handle объекта-источника."},
            "sourceProp": {"type": "string", "description": "Свойство-источник (по умолчанию = tag)."},
            "propertyType": {"enum": ["Object", "Field", "Project", "Unknown"]},
            "sourceValue": {"type": "string", "description": "Начальное значение для RTF (иначе читается из источника)."},
            "confirm": _CONFIRM,
        }, ["documentPath", "id", "tag", "target", "confirm"]),
    },
    {
        "name": "markers.inspect",
        "description": (
            "Прочитать логику McUMarker (поля/формулы, feedbackLinks, connected) и входящие "
            "нативные ссылки ReferenceItems. Только чтение."),
        "inputSchema": _obj({"id": {"type": "integer"}}, ["id"]),
    },
    {
        "name": "markers.templates",
        "description": "Список известных шаблонов маркеров/таблиц/трасс СПДС (имя -> MCSUID, класс) и снимка БД.",
        "inputSchema": _obj(),
    },
]

TOOL_NAMES = {tool["name"] for tool in TOOLS}
WRITE_TOOLS = {"blocks.create", "blocks.insert", "blocks.set_attributes", "markers.create", "markers.update", "markers.link", "markers.reference"}


def _require(args: dict[str, Any], key: str) -> Any:
    if key not in args or args[key] is None or (isinstance(args[key], str) and not args[key].strip()):
        raise ValueError(f"{key} is required")
    return args[key]


def _document(args: dict[str, Any]) -> str:
    return str(_require(args, "documentPath"))


def _confirm(args: dict[str, Any], name: str) -> None:
    if name in WRITE_TOOLS and args.get("confirm") is not True:
        raise ValueError("write refused: this tool requires confirm=true")


def _resolve_marker_mcsuid(args: dict[str, Any]) -> int:
    if args.get("mcsuid") not in (None, "", 0, "0"):
        return int(args["mcsuid"])
    template = args.get("template")
    if not template:
        raise ValueError("mcsuid or template is required")
    if template in KNOWN_TEMPLATES:
        return int(KNOWN_TEMPLATES[template]["mcsuid"])
    lowered = {k.lower(): v for k, v in KNOWN_TEMPLATES.items()}
    if str(template).lower() in lowered:
        return int(lowered[str(template).lower()]["mcsuid"])
    raise ValueError(f"unknown template: {template}. Use markers.templates for known names or pass mcsuid.")


def _native_payload(step: str, document: str, args: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    payload: dict[str, Any] = {"step": step, "document": document}
    for key in keys:
        if key in args and args[key] is not None:
            payload[key] = args[key]
    return payload


def _templates() -> dict[str, Any]:
    snapshot = ROOT / "knowledge" / "atx" / "etalon" / "spds_db_svp_templates.json"
    database_items: list[dict[str, Any]] = []
    if snapshot.exists():
        try:
            data = json.loads(snapshot.read_text(encoding="utf-8"))
            for item in data.get("items", []):
                database_items.append({
                    "counter": item.get("counter"),
                    "mcsuid": int(item["mcsuid"]) if item.get("mcsuid") else None,
                    "name": item.get("name"),
                    "object_class": item.get("object_class"),
                    "kind": item.get("kind"),
                    "folder": item.get("folder"),
                })
        except Exception as exc:  # снимок не должен ломать инструмент
            database_items = [{"error": str(exc)}]
    return {"known": KNOWN_TEMPLATES, "database_snapshot": database_items}


def call_tool(name: str, args: dict[str, Any], post) -> tuple[Any, bool]:
    """Выполнить инструмент blocks.* / markers.*; post(route, payload) -> dict ответа API 8734."""
    if name not in TOOL_NAMES:
        raise ValueError("unknown blocks/markers tool: " + name)
    args = args or {}
    _confirm(args, name)

    if name == "markers.templates":
        return _templates(), False

    if name == "blocks.inspect":
        payload: dict[str, Any] = {}
        if args.get("id") not in (None, 0, "0"):
            payload["id"] = int(args["id"])
        if args.get("name"):
            payload["name"] = str(args["name"])
        if not payload:
            raise ValueError("name or id is required")
        return post("blockInspect", payload), False

    if name == "markers.inspect":
        ident = int(_require(args, "id"))
        logic = post("getMarkerLogic", {"id": ident})
        connected = post("getConnected", {"id": ident})
        return {"id": ident, "markerLogic": logic, "connected": connected}, False

    if name == "blocks.create":
        payload = {
            "documentPath": _document(args),
            "name": _require(args, "name"),
            "primitives": args.get("primitives") or [],
            "attributes": args.get("attributes") or [],
        }
        for key in ("baseX", "baseY", "textStyle", "createLayers"):
            if key in args:
                payload[key] = args[key]
        return post("blockCreate", payload), True

    if name == "blocks.insert":
        payload = {
            "documentPath": _document(args),
            "name": _require(args, "name"),
            "x": float(args.get("x", 0)),
            "y": float(args.get("y", 0)),
        }
        for key in ("scale", "rotation", "layer", "values"):
            if key in args:
                payload[key] = args[key]
        return post("blockInsert", payload), True

    if name == "blocks.set_attributes":
        payload = {
            "documentPath": _document(args),
            "id": int(_require(args, "id")),
            "values": args.get("values") or {},
        }
        return post("blockSetAttributes", payload), True

    if name == "markers.create":
        document = _document(args)
        mcsuid = _resolve_marker_mcsuid(args)
        payload = {
            "step": "markerfull",
            "document": document,
            "mcsuid": mcsuid,
            "x": float(args.get("x", 0)),
            "y": float(args.get("y", 0)),
        }
        if args.get("params") is not None:
            payload["params"] = args["params"]
        if args.get("links") is not None:
            payload["links"] = args["links"]
        return post("svpNative", payload), True

    if name == "markers.update":
        payload = {
            "step": "markerset",
            "document": _document(args),
            "id": int(_require(args, "id")),
            "params": args.get("params") or {},
        }
        return post("svpNative", payload), True

    if name == "markers.link":
        payload = {
            "step": "markerlink",
            "document": _document(args),
            "id": int(_require(args, "id")),
            "tag": _require(args, "tag"),
            "target": int(_require(args, "target")),
        }
        for key in ("sourceProp", "propertyType", "feedType"):
            if key in args:
                payload[key] = args[key]
        return post("svpNative", payload), True

    if name == "markers.reference":
        payload = {
            "step": "markerref",
            "document": _document(args),
            "id": int(_require(args, "id")),
            "tag": _require(args, "tag"),
            "target": int(_require(args, "target")),
        }
        for key in ("sourceProp", "propertyType", "sourceValue"):
            if key in args:
                payload[key] = args[key]
        return post("svpNative", payload), True

    raise ValueError("unhandled blocks/markers tool: " + name)
