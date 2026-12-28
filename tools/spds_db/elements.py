"""Элементы БД СПДС по номеру или MCSUID (только SELECT).

    python tools/spds_db/elements.py --last                 # последний номер элемента
    python tools/spds_db/elements.py --after 31000          # новые элементы, например после SaveToBase
    python tools/spds_db/elements.py --mcsuid 6249562628425526513

Для каждого: номер, MCSUID, класс, папка, имя, дата и документы (SystemName и размер).
"""
from __future__ import annotations

import argparse
import json

from svp_templates import query

FIELDS = """
  select e."Counter" as counter, e."MCSUID"::text as mcsuid, e."ObjectClass" as object_class, e."Folder" as folder_id,
         (select fr."Russian" from "Folders" f join "Resources" fr on fr."Counter" = f."NameRID"
          where f."Counter" = e."Folder") as folder,
         (select r."Russian" from "Resources" r where r."Element" = e."Counter" and r."ElementRID" = 1 limit 1) as name,
         to_char(e."Time", 'YYYY-MM-DD HH24:MI') as changed,
         (select json_agg(json_build_object('name', d."SystemName", 'bytes',
                 coalesce(octet_length(d."Data"), octet_length(d."Text"), 0)) order by d."Counter")
          from "Documents" d where d."Element" = e."Counter") as documents
  from "Elements" e"""


def elements(where: str, args) -> list[dict]:
    return query(f"select coalesce(json_agg(t order by t.counter), '[]') from ({FIELDS} where {where}) t;", args)


def document_base64(mcsuid: int, system_name: str, args) -> str:
    """Документ элемента в base64 (например GroupBin сборки для шага groupparts)."""
    name = system_name.replace("'", "''")
    sql = (f"""select to_json(encode(d."Data", 'base64')) from "Documents" d join "Elements" e on e."Counter" = d."Element" """
           f"""where e."MCSUID" = {int(mcsuid)} and d."SystemName" = '{name}' limit 1;""")
    data = query(sql, args)
    if not data:
        raise LookupError(f"у элемента {mcsuid} нет документа {system_name}")
    return "".join(data.split())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--last", action="store_true")
    group.add_argument("--after", type=int)
    group.add_argument("--mcsuid", type=int)
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5433)
    ap.add_argument("--db", default="nspds260")
    ap.add_argument("--user", default="mclogin")
    ap.add_argument("--password", default="mclogin")
    args = ap.parse_args()

    if args.last:
        print(query('select max("Counter") from "Elements";', args))
        return
    where = f'e."Counter" > {args.after}' if args.after is not None else f'e."MCSUID" = {args.mcsuid}'
    print(json.dumps(elements(where, args), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
