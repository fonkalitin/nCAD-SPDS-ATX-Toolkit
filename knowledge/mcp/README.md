# MCP nanoCAD СПДС

Единый шлюз: `http://127.0.0.1:8765/mcp`.

Сначала выполнить [FIRST_START.md](../../FIRST_START.md). Затем проверить `combine__status`.

## Порты

| Порт | Сервис |
|---|---|
| 8734 | HTTP API СПДС, загрузчик `PRPR_APISTART_NC` |
| 5080 | CAD-мост |
| 8765 | MCP-шлюз |

## Префиксы инструментов

| Префикс | Назначение |
|---|---|
| `cad__` | базовый CAD-мост |
| `cad2__` | второй CAD-адаптер; специализированные BIM-команды отфильтрованы |
| `host__` | список, открытие, закрытие и копирование документов |
| `spds__` | объекты СПДС, форматка, таблицы, блоки, маркеры, подсветка, JSON-снимки БД СПДС (`spds__snapshot.*`) |
| `atx__` | типизированная сборка схем АТХ, если доступен нативный адаптер |
| `svp__` | учебные листы схем внешних: `sheets.list`, `scheme.preview`, `book.build` |
| `combine__status` | доступность серверов и число инструментов |

Исходники шлюза: `tools/nanocad-combine/`. Загрузчик: `PRPR_APISTART_NC/`. Навык живого стенда: `skills/nanocad-live-stand/SKILL.md`.

## Подсветка ошибок

Временная красная подсветка: MCP `spds.review.overlay.sync`, `focus`, `clear`. Цвет в DWG не записывать. Чужие чертежи не сохранять.

## Учебные вызовы без nanoCAD

`svp__sheets.list` и `svp__scheme.preview` собирают DXF учебных листов в `runtime/`. `svp__book.build` собирает учебную книгу в один DWG и требует `confirm=true`. Полный DWG с нативной форматкой требует живого стенда.

## JSON-снимки БД СПДС

Инструменты подключены в `tools/nanocad-combine/spds_snapshots.py` к бэкенду `spds`; в шлюзе доступны как `spds__snapshot.*`. Формат — `spds-db-element-snapshot-v1` (Elements + Documents + Resources + Tables/TableColumns/TableRows/TableValues). Чтение и проверка снимков работают без nanoCAD и без БД; export/restore используют PostgreSQL и `psql.exe` (как CLI-скрипты [tools/spds_db/README.md](../../tools/spds_db/README.md)).

| Инструмент | Назначение | Запись |
|---|---|---|
| `spds__snapshot.catalog` | Каталог 16 снимков шаблонов (`examples/svp/svp_length_autospec/spds_db_templates/index.json`), фильтр `roleGroup` | нет |
| `spds__snapshot.inspect` | Прочитать снимок(и): MCSUID, имя, счётчики, документы, таблицы, при необходимости исходные секции (`sections`) | нет |
| `spds__snapshot.validate` | Проверить формат, счётчики, ссылки `TableValues` на `ColumnID`/`RowID`, `DataHex`/`DataBase64`, `Double` | нет |
| `spds__snapshot.export` | Снять JSON-снимки из PostgreSQL (только `SELECT`): `mcsuid`/`mcsuids`/`index`, `output`/`outDir`, `dataEncoding` | файлы JSON |
| `spds__snapshot.restore` | Восстановить снимки в БД: Elements → Documents → Resources → таблицы, папки по `index.json`/`folder`, `newMcsuid`, `onExists`, `dryRun` | да: `confirm=true` и явная `database` |

Примеры:

```json
{"name": "spds__snapshot.catalog", "arguments": {"roleGroup": "core"}}
{"name": "spds__snapshot.inspect", "arguments": {"path": "examples/svp/svp_length_autospec/spds_db_templates/objects/dlina_kabelya__5867240038996249724.database.json"}}
{"name": "spds__snapshot.validate", "arguments": {"path": "examples/svp/svp_length_autospec/spds_db_templates/objects"}}
{"name": "spds__snapshot.export", "arguments": {"mcsuid": 5867240038996249724, "output": "runtime/exports/mark.json", "dataEncoding": "hex", "database": "nspds240"}}
{"name": "spds__snapshot.restore", "arguments": {"path": "examples/svp/svp_length_autospec/spds_db_templates/objects", "index": "examples/svp/svp_length_autospec/spds_db_templates/index.json", "database": "nspds_restore_test", "confirm": true}}
```

`spds__snapshot.restore` — запись в БД: только новая/изолированная БД или копия под новым MCSUID, штатную БД не перезаписывать; `dryRun=true` проверяет без записи. Правила — [37_DATABASE_TEMPLATE_POLICY.md](../spds/37_DATABASE_TEMPLATE_POLICY.md), пример и результаты проверки — [spds_db_templates](../../examples/svp/svp_length_autospec/spds_db_templates/README.md). После изменения Python-сервера шлюза перезапустите процесс `gateway_http.py` (не nanoCAD).

## MCDI: нативный импорт и экспорт

Инструменты подключены в `tools/nanocad-combine/spds_mcdi.py` к бэкенду `spds`; в шлюзе доступны как `spds__mcdi.import` и `spds__mcdi.export`. Они вызывают нативные маршруты `POST /api/spdsDbImportMcdi` и `POST /api/spdsDbExportMcdi` загрузчика `PRPR_APISTART_NC` (`PRPR_APISTART_NC/src/SpdsMcdiCommands.cs`).

| Инструмент | Назначение | Запись |
|---|---|---|
| `spds__mcdi.import` | Импортировать локальный `.mcdi` в текущую БД элементов СПДС через `Folder.Import`: `path`, `folder` (пусто/`root` — корень), `createFolder` | да: `confirm=true` и `confirmDatabase=true` |
| `spds__mcdi.export` | Экспортировать элемент по `mcsuid` в бинарный `.mcdi` через `Element.Export`: `path`, `overwrite`; возвращает `bytes`, `sha256`, `elementName`, `lookup` | да: `confirm=true`; существующий файл — только с `overwrite=true` |

```json
{"name": "spds__mcdi.export", "arguments": {"mcsuid": 5867240038996249724, "path": "runtime/exports/dlina_kabelya.mcdi", "confirm": true}}
{"name": "spds__mcdi.import", "arguments": {"path": "runtime/projects/demo/run1/template.mcdi", "folder": "Тест", "confirm": true, "confirmDatabase": true}}
```

Низкоуровневые маршруты также доступны как `host__spdsDbImportMcdi` и `host__spdsDbExportMcdi`. Импорт пишет в текущую БД соединения nanoCAD: только новая/изолированная БД, штатную не перезаписывать; `Folder.Import` может обновлять элемент с тем же MCSUID. Экспорт пишет файл через временный `.tmp.mcdi` и проверяет непустой результат; при `overwrite=false` существующий файл не перезаписывается. `.mcdi` в репозиторий не коммитить. Реализация, C#-сборка и **host-приёмка в nanoCAD 26 выполнены 30.12.2026**: экспорт «Длина кабеля» (`5867240038996249724`) в `.mcdi` — 311 588 байт; импорт в отдельную копию БД (папка `MCP_MCDI_Test`) восстановил MCSUID, 10 документов, 1708 ресурсов, 2 таблицы (2 колонки, 21 строка, 21 значение); повторный экспорт из копии — 311 588 байт; тестовая БД удалена, соединение возвращено на `nspds240`. Правила — [37_DATABASE_TEMPLATE_POLICY.md](../spds/37_DATABASE_TEMPLATE_POLICY.md), контейнер — [01_MCDI_OBJECTS.md](../spds/01_MCDI_OBJECTS.md).
