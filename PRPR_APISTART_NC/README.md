# PRPR_APISTART_NC — HTTP API объектов СПДС

Назначение: загрузчик nanoCAD поднимает HTTP API объектов чертежа СПДС.

Предпосылки: nanoCAD СПДС 26 x64, собранная DLL, копия DWG. Handle локален текущему документу.

Вход: HTTP-запрос к `127.0.0.1:8734`. Выход: JSON маршрута. Наличие ответа не подтверждает native-приёмку.

Плагин **nanoCAD** (Multicad .NET 6, x64) поднимает HTTP API чтения и записи объектов открытого чертежа. Запись требует подтверждения на стороне MCP-каталога `host__*`. Канон запуска: [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).

Видит: пользовательские и параметрические объекты, штатные СПДС (`McUMarker`, `McTable`, `McGroup`, …),
обычные `McEntity`. Включая **GeometryCache** (`/api/getGeometry`).

## Загрузка

```
NETLOAD  …\PRPR_APISTART_NC\dist\PRPR_APISTART_NC.dll
```

**Автостарт:** при `Initialize` сразу поднимается `http://127.0.0.1:8734`.  
Команду `PRPR_APISTART_NC` звать не нужно (оставлена для ручного рестарта).

| Команда | Действие |
|---------|----------|
| `PRPR_APISTART_NC` / `PRPR_APISTART_G` | старт (если остановили) |
| `PRPR_APISTOP_NC` / `PRPR_APISTOP_G` | стоп |

Одна актуальная DLL в `dist/`. Сборка копирует туда сама (`CopyToDist` после `CoreCompile`),
даже если `bin/` залочен nanoCAD.

После пересборки — **перезапуск nanoCAD** (повторный NETLOAD того же `AssemblyName`
процесс игнорирует). Без рестарта: `dist/PRPR_APISTART_NC_logic.dll` — то же содержимое,
другое имя сборки, грузится параллельно и занимает порт 8734 (старый сервер сначала
`PRPR_APISTOP_NC`).

## Эндпоинты

| Путь | Тело | Возвращает |
|------|------|-----------|
| `GET/POST /api/ping` | — | `pong` |
| `POST /api/debug` | — | sheet/doc counts, activeDoc |
| `POST /api/findObjects` | `{classNameContains?, kind?}` | список |
| `POST /api/getObject` | `{id, props?}` | класс, bounds, props, geometry… |
| `POST /api/getGeometry` | `{id}` | примитивы GeometryCache → ГСК |
| `POST /api/getGroup` | `{id}` | члены группы |
| `POST /api/getTable` | `{id}` | ячейки |
| `POST /api/getMarkerLogic` | `{id}` | McUMarker: поля, формулы, паттерны, FeedBack, related, Info |
| `POST /api/getMarkersLogic` | `{ids:[…]}` / `{kind:"marker"}` | пакетный разбор маркеров (один UI-тик) |
| `POST /api/explainRawFormulas` | `{id}` | почему поле сырое vs свёрнутое (Value=формула или результат) |
| `POST /api/parseFormula` | `{formula, attr?}` | парсинг строки `{ iff(...); ceil(...) }` без объекта |
| `POST /api/dumpAll` | `{limit?, props?}` | bulk |
| `POST /api/spdsDbBounce` | `{db?, alt?}` | `SetParam(alt,9)`→`SetParam(db,9)` — сброс кэша форм после SQL MainForm |
| `POST /api/spdsDbReselect` | `{db?}` | `SetParam(db,9)` |
| `POST /api/spdsDbImportMcdi` | `{path, folder?, createFolder?, confirmDatabase:true}` | `Folder.Import`: импорт `.mcdi` в текущую БД; `path`/`folder`/`bytes`/`sha256`/`createdFolders`/`elementsBefore`/`elementsAfter` |
| `POST /api/spdsDbExportMcdi` | `{mcsuid, path, overwrite?}` | `Element.Export`: запись `.mcdi` через временный файл; `mcsuid`/`elementName`/`path`/`bytes`/`sha256`/`lookup` |

Импорт `.mcdi` требует `confirmDatabase=true` и пишет в текущую БД элементов СПДС (только локальная/изолированная БД; штатную не перезаписывать). Экспорт не перезаписывает существующий `.mcdi` без `overwrite=true`. MCP-обёртки — `spds__mcdi.import`/`spds__mcdi.export` ([knowledge/mcp/README.md](../knowledge/mcp/README.md)); host-приёмка в nanoCAD 26 выполнена 30.12.2026 на копии БД (экспорт 311 588 байт → импорт → повторный экспорт 311 588 байт).

`id` = `McObjectId.Handle` текущего документа. Имя базы PostgreSQL сверять с установленным продуктом; учебные умолчания стенда не переносить как константу API.

### Маркеры: что реально извлекается

| Слой | Источник | Содержание |
|------|----------|------------|
| `fields[].value` | `ObjectProperties` | текущее (часто уже посчитанное) значение |
| `fields[].formula` | value, если СПДС не свернул `{iff…}`, иначе `McProperty.Expression*` | исходник формулы |
| `formulas[]` | парсер | `pattern` (`catalog-latch` / `qty-mode` / …), `refs`, `functions` |
| `feedbackLinks[]` | зондирование McProperty (`IdFrom` / `strPropName`) | dest ← sourceId.sourceProp, feedType 1/2 |
| `related[]` | агрегация FeedBack | уникальные source-объекты + какие dest тянут с них |
| `connected[]` | `McEntity` connections | соседние объекты чертежа (kind/className/name) |
| `infoRows[]` | свойство `Info` | русские подписи `AutoCalcAttrib […]` ↔ значение |
| `OnEditMat*` / MCS | шаблон в базе элементов | **не** в экземпляре DWG — HTTP их не отдаёт |

Пример:

```bash
curl -s -X POST http://127.0.0.1:8734/api/findObjects -H "Content-Type: application/json" -d "{\"kind\":\"marker\"}"
curl -s -X POST http://127.0.0.1:8734/api/getMarkerLogic -H "Content-Type: application/json" -d "{\"id\":1400}"
curl -s -X POST http://127.0.0.1:8734/api/getMarkersLogic -H "Content-Type: application/json" -d "{\"kind\":\"marker\"}"
curl -s -X POST http://127.0.0.1:8734/api/parseFormula -H "Content-Type: application/json" -d "{\"formula\":\"{ iff( saveMat == 1 ; tableMaterialCode; codeMat1) }\",\"attr\":\"codeMat1\"}"
```

## Сборка

```
dotnet build PRPR_APISTART_NC.csproj -c Release -p:Platform=x64
copy bin\x64\Release\PRPR_APISTART_NC.dll dist\
```

SDK берётся из каталога `bin_nPlat` установленного nanoCAD. Путь установки задаёт [NANOCAD_PREREQUISITES.md](../NANOCAD_PREREQUISITES.md).

## Клиент геометрии

Геометрию читать маршрутом `/api/getGeometry`. Отдельный клиент выгрузки листа в этот комплект не входит. Отсутствующий клиент даёт `unsupported`.

Проверка: `/api/ping`, затем чтение объекта текущего документа. Ограничение: команда `PRPR_APISTART_NC` поднимает только API, не весь стек MCP.
