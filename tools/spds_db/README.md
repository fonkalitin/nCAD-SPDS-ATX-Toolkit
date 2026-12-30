# Инструменты работы с БД элементов СПДС

Скрипты чтения и переноса данных PostgreSQL-базы элементов nanoCAD СПДС. Параметры
подключения (`--database`/`--db`, `--host`, `--port`, `--user`, `--password`) задаются
аргументами; значения по умолчанию относятся к установке nanoCAD и не являются
константами комплекта. `psql.exe` ищется в установке nanoCAD 26/24, путь можно задать
`--psql` или переменной `PSQL`.

| Скрипт | Назначение |
|---|---|
| [elements.py](elements.py) | элементы БД по номеру или MCSUID (`--last`, `--after`, `--mcsuid`), документы и размеры; только `SELECT` |
| [svp_templates.py](svp_templates.py) | опись шаблонов схем внешних проводок в папках БД, XML-шаблоны трасс/коннекторов и состав сборок; только `SELECT` |
| [svp_native.py](svp_native.py) | вызовы `/api/svpNative`: вставка групп, маркеров, таблиц, трасс, коннекторов, отчётов и служебные шаги; пишет только в активный документ `--document` |
| [kip_list.py](kip_list.py) | вставка/перестроение «Перечня КИПиА на схеме внешних» и исправленной копии шаблона; через `/api/svpNative` |
| [sset_filter.py](sset_filter.py) | разбор и правка условия «Имя = …» в блоке `SSetData` фильтра строки-источника; офлайн-логика без nanoCAD |
| [snapshot_export.py](snapshot_export.py) | БД → JSON-снимок `spds-db-element-snapshot-v1` (Elements + Documents + Resources + Tables/TableColumns/TableRows/TableValues); только `SELECT` |
| [snapshot_restore.py](snapshot_restore.py) | JSON-снимок → строки Elements/Documents/Resources/Tables/TableColumns/TableRows/TableValues в целевую БД; новые `Counter`, переназначение ссылок, папки по `index.json` / `--folder`, `--new-mcsuid`, `--dry-run` |

## MCP-инструменты

Те же операции доступны через шлюз MCP (бэкенд `spds`, модуль
[spds_snapshots.py](../nanocad-combine/spds_snapshots.py)): `spds__snapshot.catalog`,
`spds__snapshot.inspect`, `spds__snapshot.validate`, `spds__snapshot.export`,
`spds__snapshot.restore`. Описание и примеры — [knowledge/mcp/README.md](../../knowledge/mcp/README.md).
`spds__snapshot.export` только читает БД (`SELECT`) и пишет JSON-файлы; `spds__snapshot.restore`
требует `confirm=true` и явную `database`, `dryRun=true` проверяет без записи. После изменения
Python-сервера шлюза перезапустите процесс `gateway_http.py` (не nanoCAD).

## Примеры снимков

Готовый учебный набор из 16 снимков шаблонов БД СПДС и команды restore/export:
[examples/svp/svp_length_autospec/spds_db_templates/README.md](../../examples/svp/svp_length_autospec/spds_db_templates/README.md).
Правила безопасного переноса — [knowledge/spds/37_DATABASE_TEMPLATE_POLICY.md](../../knowledge/spds/37_DATABASE_TEMPLATE_POLICY.md):
восстановление только в новую/изолированную БД или копией под новым MCSUID, штатную БД не
перезаписывать; host-приёмка в nanoCAD обязательна.
