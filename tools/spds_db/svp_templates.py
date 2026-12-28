"""Опись шаблонов схем внешних проводок в БД элементов nanoCAD СПДС (только SELECT).

    runtime\\nc2-venv\\Scripts\\python.exe tools\\spds_db\\svp_templates.py [--json OUT.json]

БД: PostgreSQL nanoCAD 26, localhost:5433, база nspds260, роль mclogin (умолчание установки).
Папки: «КИП / Схемы внешних проводок» и подпапки, выноски на плане, старые версии схем внешних.
В JSON дополнительно: XML-шаблоны трасс и коннекторов (Documents.Template) и состав сборок (Documents.Parts).
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

PSQL = Path(r"C:\Program Files\Nanosoft\nanoCAD x64 26.0\PGSQL\psql.exe")
FOLDERS = (334, 335, 336, 337, 344, 357)
CLASSES = {601: "McTable (прототип таблицы-отчёта)", 647: "параметрический объект / McTable с формой",
           648: "McUMarker", 650: "McGroup", 820: "McConnectorObj2 (шаблон XML)", 821: "McTraceObj2 (шаблон XML)"}

INVENTORY = f"""
select coalesce(json_agg(t order by t.folder_id, t.name), '[]') from (
  select e."Counter" as counter, e."MCSUID"::text as mcsuid, e."ObjectClass" as object_class, e."Folder" as folder_id,
         (select fr."Russian" from "Folders" f join "Resources" fr on fr."Counter" = f."NameRID"
          where f."Counter" = e."Folder") as folder,
         (select r."Russian" from "Resources" r where r."Element" = e."Counter" and r."ElementRID" = 1 limit 1) as name,
         to_char(e."Time", 'YYYY-MM-DD') as changed,
         (select json_agg(d."SystemName" order by d."Counter") from "Documents" d where d."Element" = e."Counter") as documents
  from "Elements" e where e."Folder" in {FOLDERS}) t;
"""

DOCS = f"""
select coalesce(json_agg(json_build_object('element', d."Element", 'system_name', d."SystemName", 'text', d."Text")), '[]')
from "Documents" d join "Elements" e on e."Counter" = d."Element"
where e."Folder" in {FOLDERS} and d."SystemName" in ('Template', 'Parts');
"""


def query(sql, args):
    env = dict(os.environ, PGPASSWORD=args.password, PGCLIENTENCODING="UTF8")
    out = subprocess.run([str(PSQL), "-h", args.host, "-p", str(args.port), "-U", args.user, "-d", args.db,
                          "-At", "-c", sql], env=env, capture_output=True, check=True).stdout.decode("utf-8")
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5433)
    ap.add_argument("--db", default="nspds260")
    ap.add_argument("--user", default="mclogin")
    ap.add_argument("--password", default="mclogin")
    args = ap.parse_args()

    items = query(INVENTORY, args)
    for i in items:
        i["kind"] = CLASSES.get(i["object_class"], "")
        print(f"{i['mcsuid']:>20}  {i['object_class']:>3}  {(i['folder'] or '')[:24]:24}  {i['name']}")
    if args.json:
        by_counter = {i["counter"]: i for i in items}
        for d in query(DOCS, args):
            item = by_counter[d["element"]]
            if d["system_name"] == "Parts":
                item["parts"] = [p for p in d["text"].splitlines() if p.strip()]
            else:
                item["template_xml"] = d["text"]
        Path(args.json).write_text(json.dumps(dict(database=args.db, items=items), ensure_ascii=False, indent=1),
                                   encoding="utf-8")
        print("JSON:", args.json, len(items), "элементов")


if __name__ == "__main__":
    main()
