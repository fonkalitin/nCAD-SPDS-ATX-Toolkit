"""Условие «Имя = …» в блоке SSetData фильтра строки-источника таблицы СПДС (McSelectionSet).

Та же логика, что в PRPR_APISTART_NC/src/ReportTemplate.cs: разбор ответа /api/filterDump
и проверка правки имени без nanoCAD.

    python tools/spds_db/sset_filter.py FILTERDUMP.json

Формат: 04 "Name" 09 02 <3+2n> DD 02 <n> <n символов UTF-16>; [8..11] — длина блока без шапки,
[12..15] — длина шапки.
"""
from __future__ import annotations

import json
import struct
import sys

NAME_KEY = bytes.fromhex("044E616D65")


def _name_at(blob: bytes) -> int:
    i = blob.find(NAME_KEY)
    return -1 if i < 0 else i + len(NAME_KEY)


def read_name(blob: bytes) -> str | None:
    p = _name_at(blob)
    if p < 0 or blob[p] != 0x09 or blob[p + 3] != 0xDD:
        return None
    n = blob[p + 5]
    return blob[p + 6:p + 6 + 2 * n].decode("utf-16-le")


def patch_name(blob: bytes, name: str) -> bytes:
    p = _name_at(blob)
    if p < 0:
        raise ValueError("в фильтре нет условия по имени")
    n = blob[p + 5]
    if blob[p:p + 2] != b"\x09\x02" or blob[p + 3:p + 5] != b"\xDD\x02" or blob[p + 2] != 3 + 2 * n:
        raise ValueError("незнакомый формат условия по имени")
    if not 0 < len(name) <= 62:
        raise ValueError("имя 1..62 символа")
    payload, head = struct.unpack_from("<ii", blob, 8)
    if payload + head != len(blob):
        raise ValueError("длина блока SSetData не сходится")
    text = name.encode("utf-16-le")
    out = bytearray(blob[:p + 2] + bytes([3 + len(text), 0xDD, 0x02, len(name)]) + text + blob[p + 6 + 2 * n:])
    struct.pack_into("<i", out, 8, payload + len(out) - len(blob))
    return bytes(out)


def filter_names(dump: dict) -> list[dict]:
    """Имена и области строк-источников из ответа /api/filterDump."""
    rows = (dump.get("value") or dump).get("rows", [])
    result = []
    for row in rows:
        blob = next((bytes.fromhex(e["hex"]) for e in row.get("entries", []) if "hex" in e), b"")
        result.append({"row": row.get("row"), "area": row.get("area"), "name": read_name(blob)})
    return result


def main(argv: list[str]) -> int:
    for path in argv[1:]:
        with open(path, encoding="utf-8-sig") as fh:
            for item in filter_names(json.load(fh)):
                print(path, item["row"], item["area"], item["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
