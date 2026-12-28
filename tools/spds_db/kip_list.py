"""«Перечень КИПиА на схеме внешних» из БД СПДС, исправленный и перестроенный (208, разделы 4 и 6).

    python tools/spds_db/kip_list.py --document NAME.dwg (--x X --y Y | --id HANDLE) [--fixed] [--out OUT.json]

Шаблон 6249562628425526513 ищет старое ядро КИП и в области Box, а его служебная кабельная секция
пишет заголовок таблицы в w1..w4 кабельных маркеров. Скрипт: вставка (или готовая таблица --id) →
секция КИП ищет --kip-name, обе секции — весь документ → снятие ctlSetValue со ссылкой на строку 1 →
перестроение. С --fixed вставляется своя исправленная копия 5266417160531154474 и выполняется
только перестроение. Все шаги — /api/svpNative, только в активном документе --document.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svp_native import call  # noqa: E402

KIP_LIST_MCSUID = 6249562628425526513
KIP_LIST_FIXED_MCSUID = 5266417160531154474
HEADER_WRITEBACK = re.compile(r"^=\s*ctlSetValue\(\s*\$?[A-Z]+\$?1\s*;", re.I)


def step(document: str, step_name: str, /, **params):
    res = call({**params, "step": step_name, "document": document})
    if res.get("ok") is False:
        raise RuntimeError(f"{step_name}: {res.get('error')}")
    return res.get("value", res)


def source_rows(table: dict) -> list[list[dict]]:
    return [row for row in table["cells"] if row and row[0].get("sectionType") == "ReportSource"]


def header_writebacks(table: dict) -> list[dict]:
    cells = []
    for source, row in enumerate(source_rows(table)):
        for col, cell in enumerate(row):
            if HEADER_WRITEBACK.match(cell.get("formula") or ""):
                cells.append({"source": source, "col": col, "formula": ""})
    return cells


def data_rows(table: dict) -> list[list[str]]:
    return [[c.get("text", "") for c in row] for row in table["cells"] if row and row[0].get("sectionType") == "ReportData"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", required=True)
    ap.add_argument("--id", type=int)
    ap.add_argument("--x", type=float, default=0)
    ap.add_argument("--y", type=float, default=0)
    ap.add_argument("--fixed", action="store_true", help="своя исправленная копия шаблона, только перестроение")
    ap.add_argument("--kip-name", default="КИП-ОЛ-Дистанционный")
    ap.add_argument("--keep-writeback", action="store_true", help="не снимать ctlSetValue со ссылкой на строку 1")
    ap.add_argument("--out")
    a = ap.parse_args()

    log = {}
    handle = a.id
    if handle is None:
        mcsuid = KIP_LIST_FIXED_MCSUID if a.fixed else KIP_LIST_MCSUID
        log["insert"] = step(a.document, "table", mcsuid=mcsuid, x=a.x, y=a.y)
        handle = log["insert"]["id"]
    log["before"] = step(a.document, "reportfilters", id=handle)
    if len(log["before"]["sources"]) != 2:
        raise RuntimeError("ожидались две строки-источника (КИП и кабели)")
    if not a.fixed:
        log["kip"] = step(a.document, "reportfiltername", id=handle, source=0, name=a.kip_name, area="Document")
        log["cables"] = step(a.document, "reportfiltername", id=handle, source=1, area="Document")
        if not a.keep_writeback:
            cells = header_writebacks(step(a.document, "reportdump", id=handle)["table"])
            log["writeback"] = step(a.document, "reportcells", id=handle, cells=cells) if cells else "нет"
    log["trigger"] = step(a.document, "reporttrigger", id=handle)
    log["after"] = step(a.document, "reportfilters", id=handle)
    table = step(a.document, "reportdump", id=handle)["table"]
    log["rows"] = data_rows(table)

    if a.out:
        Path(a.out).write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print("таблица", handle)
    for f in log["after"]["sources"]:
        print(" источник", f["source"], f["area"], f["name"])
    for row in log["rows"]:
        print(" |", " | ".join(row[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
