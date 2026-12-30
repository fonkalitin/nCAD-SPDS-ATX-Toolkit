# JSON-снимки шаблонов БД СПДС для листа с автоспецификацией

16 lossless JSON-снимков элементов базы nanoCAD СПДС (PostgreSQL, локальная БД `nspds240`):
объекты, использованные в итоговом листе [SVP_LENGTH_AUTOSPEC_r3](../README.md), связанные
объектные маркеры кабелей (опция полной схемы), пробы и отклонённые альтернативные
таблицы-отчёты. Бинарные `.mcdi` в комплект не входят; переносимое представление —
JSON-снимки и инструменты [snapshot_export.py](../../../../tools/spds_db/snapshot_export.py) /
[snapshot_restore.py](../../../../tools/spds_db/snapshot_restore.py).

## Состав

| Файл | Назначение |
|---|---|
| `objects/<slug>__<mcsuid>.database.json` | снимок одного элемента БД: `Elements`, `Documents`, `Resources`, `Tables` / `TableColumns` / `TableRows` / `TableValues` |
| [index.json](index.json) | карта 16 снимков: MCSUID, имя, слаг, класс, папка и нейтрализованный `folder_path`, файл, SHA-256, размер, счётчики, список документов, роль (`role_group`, `status`), описание и применение |
| `README.md` | это описание |

Всего 16 снимков; суммарные счётчики: 81 документ, 2755 ресурсов элемента, 6 таблиц данных
(16 колонок, 144 строки, 437 значений). Таблицы есть у трёх снимков:

| MCSUID | Имя | Tables | Columns | Rows | Values |
|---|---|---|---|---|---|
| `5867240038996249724` | Длина кабеля | 2 | 2 | 21 | 21 |
| `5246987148440947793` | Клеммная коробка | 1 | 2 | 1 | 2 |
| `5779737567157818921` | Кабель и способ прокладки | 3 | 12 | 122 | 414 |

### Роли

- **core** — использованы в `SVP_LENGTH_AUTOSPEC_r3.dwg`: таблица-отчёт «Угловая спецификация
  для схемы внешних (ver.3)» (`5577592112116068051`) и маркер «Длина кабеля»
  (`5867240038996249724`).
- **related_probe** — пробы и ограничения: «КИПиА на схеме внешних»
  (`5767403248786411062`), «Клеммная коробка» (`5246987148440947793`).
- **cable_object_markers_option** — объектные маркеры кабелей, трассы, коннекторы, заземление
  и сборки (8 объектов) — опция полной схемы, в r3 не включены.
- **alternative_rejected** — проверенные и отклонённые таблицы-отчёты (4 объекта).

Полный перечень с файлами и описаниями — в [index.json](index.json).

## Формат снимка

Формат `spds-db-element-snapshot-v1`:

- `element` — строка `Elements` (MCSUID, класс, папка, время, превью и т. д.);
- `documents` — строки `Documents` элемента; бинарный `Data` хранится как `DataHex`
  (hex-байты через пробел), инструменты также читают `DataBase64`; тексты RTF/скриптов
  сохраняются без потерь;
- `resources` — строки `Resources` элемента (локализация, включая подписи колонок
  `TableColumns.NameRID`);
- `tables` — массив таблиц данных элемента: `table` (`TableID`, `Type`, `Time`,
  `SystemName`, `ReferenceUID`, `ReferenceID`), `columns` (`Type`, `NameRID`, `SystemName`),
  `rows` (`Row`), `values` (`ColumnID`, `RowID`, `Double`, `String`); `Counter` и ссылки
  сохраняются исходными, при восстановлении в новую БД счётчики выдаются заново, а
  `TableID` / `ColumnID` / `RowID` переназначаются;
- `counts` — счётчики `documents`, `resources`, `tables`, `tableColumns`, `tableRows`,
  `tableValues`.

Глобальные таблицы (`Folders`, `Users`, `Version`, `PPR*`) в снимок не входят. Имена
папок в `index.json` нейтрализованы: `folder_path` содержит путь от корня без
организационных корней локальной БД; при restore папки создаются заново. Поле `folder` —
имя конечной папки.

## Восстановление и экспорт

Требуется PostgreSQL-кластер nanoCAD (по умолчанию `localhost:5432`, роль `mclogin`) и
`psql.exe` из установки nanoCAD; путь можно задать `--psql` или переменной `PSQL`.
Параметры БД — `--database`, `--host`, `--port`, `--user`, `--password`.

Восстановление всех 16 снимков в новую/изолированную БД (создать папки по `folder_path`,
поддерживаются снимки без `tables`):

```powershell
python tools/spds_db/snapshot_restore.py examples/svp/svp_length_autospec/spds_db_templates/objects `
  --index examples/svp/svp_length_autospec/spds_db_templates/index.json `
  --database nspds_restore_test
```

Проверка без записи и восстановление копии под новым MCSUID:

```powershell
python tools/spds_db/snapshot_restore.py examples/svp/svp_length_autospec/spds_db_templates/objects `
  --index examples/svp/svp_length_autospec/spds_db_templates/index.json `
  --database nspds_restore_test --dry-run
python tools/spds_db/snapshot_restore.py examples/svp/svp_length_autospec/spds_db_templates/objects/dlina_kabelya__5867240038996249724.database.json `
  --folder 1 --new-mcsuid 8900000000000000001 --database nspds_restore_test
```

Экспорт из БД в снимки (только `SELECT`):

```powershell
python tools/spds_db/snapshot_export.py --index examples/svp/svp_length_autospec/spds_db_templates/index.json `
  --out-dir exports --data-encoding hex --database nspds240
python tools/spds_db/snapshot_export.py 5867240038996249724 --output mark.json --database nspds240
```

`snapshot_restore.py` только добавляет строки: при существующем MCSUID нужен `--new-mcsuid`
или `--on-exists skip`; повторный запуск в ту же БД без этого завершится ошибкой.
Восстанавливать следует только в новую/изолированную БД либо копией под новым MCSUID —
штатную БД не перезаписывать (см. [политику базы](../../../../knowledge/spds/37_DATABASE_TEMPLATE_POLICY.md)).

## MCP-инструменты

В шлюзе MCP (бэкенд `spds`, [spds_snapshots.py](../../../../tools/nanocad-combine/spds_snapshots.py))
доступны инструменты `spds__snapshot.catalog`, `spds__snapshot.inspect`,
`spds__snapshot.validate`, `spds__snapshot.export`, `spds__snapshot.restore`.
`catalog`/`inspect`/`validate` читают снимки без nanoCAD и БД, `export` снимает снимки из
PostgreSQL только `SELECT`, `restore` пишет в БД только с `confirm=true` и явной `database`
(для проверки — `dryRun=true`). Описание и примеры вызовов —
[knowledge/mcp/README.md](../../../../knowledge/mcp/README.md), CLI-инструменты —
[tools/spds_db/README.md](../../../../tools/spds_db/README.md).

## Проверка

- Юнит-тесты инструментов: 11 тестов `tests/test_spds_snapshot_tools.py` — OK.
- Отдельная чистая БД (схема `nspds240` через `pg_dump --schema-only`, затем DROP):
  до restore 0 строк; после restore 16 элементов, 81 документ, 2761 ресурс
  (2755 ресурсов элементов + 6 ресурсов имён папок), создано 6 папок; таблицы:
  6 / 16 / 144 / 437 (`Tables` / `TableColumns` / `TableRows` / `TableValues`).
- Re-export из чистой БД: 16/16 снимков совпали (0 расхождений), включая таблицы
  (каноническое сравнение без Counter с проверкой `TableID`, `ColumnID`, `RowID` и данных).
- Ветка `DataBase64`: снимок «Длина кабеля» восстановлен с `--new-mcsuid` и `--folder`;
  бинарные `Data` побайтово совпали, таблицы совпали.
- Экспорт из живой `nspds240` (только `SELECT`): 16/16 снимков совпали с публичными
  (0 расхождений), суммы таблиц совпали: 6 / 16 / 144 / 437.
- Текстовый фильтр публичной гигиены по каталогу: 0 срабатываний.
- MCP (`spds_server.py`): tools/list публикует `spds__snapshot.*`; `catalog` — 16 объектов,
  `inspect`/`validate` — 16/16 снимков без ошибок (6/16/144/437), `export` из `nspds240` —
  «Длина кабеля» с 2 таблицами/21 значением; `restore` проверен в отдельной тестовой БД
  (таблицы 2/2/21/21, `verified=true`), `dryRun` и отказ без `confirm=true` работают;
  тестовая БД после проверки удалена.

## Ограничения

- Бинарные `.mcdi` не публикуются и не требуются: снимок — это строки БД, а не
  импортируемый файл `.mcdi`; при необходимости настоящий `.mcdi` экспортируется из UI
  nanoCAD (Мастер объектов / База элементов) или через нативные маршруты/MCP
  `spds__mcdi.export`/`spds__mcdi.import` ([knowledge/mcp/README.md](../../../../knowledge/mcp/README.md)).
  Host-приёмка MCDI выполнена 30.12.2026 в nanoCAD 26 на копии БД: экспорт «Длина кабеля» →
  импорт в папку `MCP_MCDI_Test` (MCSUID, 10 документов, 1708 ресурсов, таблицы 2/2/21/21) →
  повторный экспорт 311 588 байт; тестовая БД удалена.
- Host-приёмка JSON-восстановления на чистой установке nanoCAD **не выполнялась**: открытие
  восстановленной из JSON БД в nanoCAD СПДС, вставка таблицы-отчёта/маркера, форма,
  Apply/Cancel, повторное открытие DWG — отдельная проверка. Для JSON-снимков подтверждён
  SQL round-trip (экспорт → restore → re-export) на отдельной тестовой БД.
- MCSUID, `Counter` и имена папок локальны для БД; после restore `Counter` другие, а папки
  создаются по нейтрализованным путям `folder_path`. Элементы библиотеки — свободная
  библиотека СПДС без проектных данных; сами снимки в `PUBLIC_CONTENTS.json` отмечены как
  `vendored_upstream`, README — как авторский текст.
- Отклонённые альтернативные таблицы оставлены для воспроизводимости отрицательного
  результата и в эталон не входят.
