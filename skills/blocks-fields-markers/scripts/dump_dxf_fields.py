#!/usr/bin/env python3
"""Офлайн-разбор DXF-снимка: блоки, ATTDEF, ACAD-поля, вставки с атрибутами.

Пример:
    runtime\nc2-venv\Scripts\python.exe skills\blocks-fields-markers\scripts\dump_dxf_fields.py ref.dxf

Читает только DXF (экспорт cad2__export_dxf или ezdxf), nanoCAD не нужен.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

import ezdxf


def field_dicts(raw: str) -> dict[str, str]:
    """handle сущности -> handle DICTIONARY с ACAD_FIELD (если есть)."""
    out: dict[str, str] = {}
    for m in re.finditer(r"\{ACAD_XDICTIONARY\n360\n([0-9A-F]+)\n102\n\}", raw):
        dh = m.group(1)
        dm = re.search(r"\n  5\n" + dh + r"\n(.*?)(?=\n  0\n)", raw, re.S)
        if not dm or "ACAD_FIELD" not in dm.group(1):
            continue
        s = raw.rfind("\n  0\n", 0, m.start())
        snip = raw[s:m.start()]
        hm = re.search(r"\n  5\n([0-9A-F]+)\n", snip)
        if hm:
            out[hm.group(1)] = dh
    return out


def field_codes(raw: str) -> dict[str, dict]:
    """handle FIELD -> {code, raw_code, value} из сырого DXF."""
    result: dict[str, dict] = {}
    for part in re.split(r"\n  0\n", raw):
        if not part.startswith("FIELD\n"):
            continue
        hm = re.search(r"\n  5\n([0-9A-F]+)\n", part)
        if not hm:
            continue
        h = hm.group(1)
        c1 = re.search(r"\n  1\n([^\n]*)\n", part)
        c2 = re.search(r"\n  2\n([^\n]*)\n", part)
        val = None
        vm = re.search(r"\n  1\n([^\n]*)\n(?:.*?)ACFD_FIELD_VALUE", part, re.S)
        if vm:
            # первая 1 после 7 ACFD_FIELD_VALUE
            pass
        m = re.search(r"\n  7\nACFD_FIELD_VALUE\n.*?\n  1\n([^\n]*)\n", part, re.S)
        if m:
            val = m.group(1)
        result[h] = {"raw_code": c2.group(1) if c2 else (c1.group(1) if c1 else ""), "value": val}
    return result


def inspect_dxf(path: Path) -> dict:
    doc = ezdxf.readfile(str(path))
    raw = path.read_text(encoding="utf-8", errors="ignore")
    fdict = field_dicts(raw)
    fcodes = field_codes(raw)
    msp = doc.modelspace()
    summary = {
        "file": str(path),
        "dxfversion": doc.dxfversion,
        "layers": len(doc.layers),
        "blocks": len([b for b in doc.blocks if not b.name.startswith("*")]),
        "modelspace_entities": len(msp),
        "msp_types": dict(collections.Counter(e.dxftype() for e in msp)),
        "field_objects": raw.count("\nFIELD\n"),
        "acad_field_owners": dict(collections.Counter()),
        "blocks_with_attdefs": [],
        "inserts_with_attrs": [],
        "spds": {
            "SPDSFORMAT": sum(1 for lay in doc.layouts for e in lay if e.dxftype() == "SPDSFORMAT"),
            "SPDSTABLE2": sum(1 for lay in doc.layouts for e in lay if e.dxftype() == "SPDSTABLE2"),
        },
    }
    owners = collections.Counter()
    for b in doc.blocks:
        for e in b:
            if e.dxf.handle in fdict:
                owners[(b.name, e.dxftype())] += 1
    for lay in doc.layouts:
        for e in lay:
            if e.dxf.handle in fdict:
                owners[(lay.name, e.dxftype())] += 1
    summary["acad_field_owners"] = {f"{k[0]}:{k[1]}": v for k, v in owners.most_common(30)}

    for b in doc.blocks:
        if b.name.startswith("*"):
            continue
        atts = [e for e in b if e.dxftype() == "ATTDEF"]
        if not atts:
            continue
        rows = []
        for a in atts:
            tags = []
            h = a.dxf.handle
            if h in fdict:
                # найти FIELD с кодом содержащим C- или FldIdx: упрощённо — все поля словаря
                tags = [{"handle": fh, **fc} for fh, fc in fcodes.items()][:0]
            rows.append({
                "tag": a.dxf.tag,
                "default": a.dxf.text,
                "prompt": a.dxf.get("prompt", ""),
                "flags": int(a.dxf.get("flags", 0)),
                "invisible": bool(int(a.dxf.get("flags", 0)) & 1),
                "constant": bool(int(a.dxf.get("flags", 0)) & 2),
                "preset": bool(int(a.dxf.get("flags", 0)) & 8),
                "has_field_dict": h in fdict,
                "position": [round(float(a.dxf.insert.x), 2), round(float(a.dxf.insert.y), 2)],
            })
        summary["blocks_with_attdefs"].append({
            "name": b.name,
            "entities": len(list(b)),
            "attdefs": len(atts),
            "attrs": rows,
        })

    for lay in doc.layouts:
        for ins in lay.query("INSERT"):
            if not ins.attribs:
                continue
            attrs = []
            for a in ins.attribs:
                item = {
                    "tag": a.dxf.tag,
                    "text": a.dxf.text,
                    "invisible": bool(a.is_invisible),
                    "has_field": a.dxf.handle in fdict,
                }
                if item["has_field"]:
                    item["field_dict"] = fdict[a.dxf.handle]
                attrs.append(item)
            summary["inserts_with_attrs"].append({
                "layout": lay.name,
                "name": ins.dxf.name,
                "handle": ins.dxf.handle,
                "insert": [round(float(ins.dxf.insert.x), 2), round(float(ins.dxf.insert.y), 2)],
                "attributes": attrs,
            })
            if len(summary["inserts_with_attrs"]) >= 80:
                break
        if len(summary["inserts_with_attrs"]) >= 80:
            break
    summary["field_samples"] = dict(list(fcodes.items())[:5])
    return summary


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    data = inspect_dxf(Path(sys.argv[1]))
    print(json.dumps(data, ensure_ascii=False, indent=1)[:20000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
