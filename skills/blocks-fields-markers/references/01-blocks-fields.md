# Блоки с атрибутами и связанными полями ACAD

## 1. Зачем

Группа примитивов + отдельных `TEXT`/`MTEXT` (способ 1) не является объектом: её нельзя
переиспользовать, а подписи не связаны с данными. Способ 2 — определить обычный блок
(`BlockTableRecord`) с геометрией и атрибутами `ATTDEF`:

- **видимые** атрибуты — марка кабеля, позиция, подписи полок, номера жил;
- **скрытые** атрибуты (`invisible: true`) — тип кабеля/материала, РКН, гофра, длина,
  количество, единица измерения, категория — для подсчёта и извлечения данных;
- **поля ACAD** (`AcDbField`) — вычисляемые атрибуты, например марка кабеля `C-FT101`
  автоматически из `POSITION = FT101`, жилы `FT101+`, `FT101-1`, и т.п.

Примеры `KIP_PRIBOR` и `KIP_CABLE_INSTR` в `учебный чертёж СПДС` и `учебный чертёж СПДС`
(см. `03-examples-analysis.md`) реализуют именно это: позиция хранится в одном атрибуте,
остальные подписи — поля, пересчитываемые при изменении позиции.

## 2. Инструменты MCP

Публичные имена в шлюзе `tools/nanocad-combine` (бэкенд `spds`):

| Имя | API 8734 | Назначение |
|---|---|---|
| `spds__blocks.create` | `POST /api/blockCreate` | создать определение блока (геометрия + ATTDEF + поля) |
| `spds__blocks.insert` | `POST /api/blockInsert` | вставить блок в текущее пространство |
| `spds__blocks.set_attributes` | `POST /api/blockSetAttributes` | изменить атрибуты вставки и пересчитать поля |
| `spds__blocks.inspect` | `POST /api/blockInspect` | прочитать блок (`name`) или вставку (`id`) |

Записи требуют `documentPath` активного чертежа и `confirm=true`; API проверяет, что
`documentPath` совпадает с активным документом (`SpdsAuthoring.RequireDocument`).
Координаты блока — локальные, мм, Z=0. Повороты в JSON — **в градусах**.
`blocks.insert` пишет в `db.CurrentSpaceId` (текущее пространство: Model или активный лист).

## 3. Примитивы определения блока

`primitives` — массив объектов; общие ключи: `type`, `layer`, `color` (ACI, необязательно).
Слой создаётся, если его нет (`createLayers`, по умолчанию `true`).

| type | Ключи |
|---|---|
| `line` | `x1,y1,x2,y2` |
| `polyline` | `points`: `[[x,y], [x,y,bulge], ...]`, `closed` (bool) |
| `circle` | `cx,cy,r` |
| `arc` | `cx,cy,r,startAngle,endAngle` (градусы) |
| `text` | `x,y,text,height` (по умолч. 2.5), `rotation`, `style`, `halign` (`left/center/right/middle`), `valign` (`base/bottom/middle/top`), `alignX/alignY` |

Слои геометрии и атрибутов могут быть разными (`SVP_CAB_TAG`, `SVP_CAB_SHELF`,
`SVP_JB_BUS` и т.д.). В определении блока сущности лежат на своих слоях, а не только на `0`.

## 4. Атрибуты (`attributes`)

```json
{
  "tag": "CAB_TAG",
  "default": "C-FT101",
  "prompt": "Маркировка кабеля",
  "x": 14, "y": 4, "height": 2.5, "rotation": 0,
  "layer": "SVP_CAB_SHELF", "style": "Standard",
  "halign": "left", "valign": "base",
  "invisible": false, "preset": false, "verify": false, "constant": false, "lock": true,
  "field": "C-{POSITION}"
}
```

| Ключ | По умолчанию | Смысл |
|---|---|---|
| `tag` | обязателен | уникальный тег в блоке (`^[A-Za-z_][A-Za-z0-9_]*$`) |
| `default` | `""` | значение по умолчанию / стартовый текст |
| `prompt` | = `tag` | подсказка при ручной вставке |
| `x,y,height,rotation` | `0,0,2.5,0` | положение и высота текста в локальных координатах блока |
| `layer`, `style` | `0`, `Standard` | слой и текстовый стиль |
| `halign`,`valign` | `left`,`base` | выравнивание (при не-left/base используется `alignX/alignY` или позиция) |
| `invisible` | `false` | **скрытый атрибут**: не виден на чертеже, но входит в `AttributeReference` вставки и доступен для подсчёта |
| `preset` | = `invisible` | не спрашивать значение при ручной вставке |
| `verify` | `false` | проверять значение при вводе |
| `constant` | `false` | константный ATTDEF **не создаёт ATTRIB у вставки** — не использовать для данных подсчёта |
| `lock` | `true` | блокировать положение атрибута в блоке |
| `color` | ByLayer | ACI-цвет текста |
| `field` | нет | шаблон связанного поля ACAD (см. ниже) |

Флаги ATTDEF в DXF: `flags & 1` — invisible, `& 2` — constant, `& 4` — verify, `& 8` — preset.
В примерах `KIP_PRIBOR` `TAGID`, `KIP_CABLE_INSTR` `TAGID` — скрытые (`flags=1`);
`POS_CABLE`, `J1_WIRE…` — `preset` (`flags=8`) и с полем.

## 5. Поля ACAD: шаблон `field`

В `field` пишется строка с токенами `{TAG}` других атрибутов этого же блока:

| `field` | Что получится | Пример |
|---|---|---|
| `C-{POSITION}` | `C-FT101` | `POS_CABLE` в `KIP_PRIBOR` |
| `{POSITION}-1` … `{POSITION}-6` | `FT101-1` … | `J1_WIRE…J6_WIRE` |
| `{POSITION}+`, `{POSITION}-` | `FT101+`, `FT101-` | маркировка жил кабеля |
| `{TAG1}/{TAG2}` | несколько полей в одном атрибуте | составная маркировка |

Ограничения текущего инструмента:
- ссылки только на **соседние атрибуты того же определения блока** (при вставке они
  автоматически переназначаются на атрибуты конкретного `INSERT`);
- исходный атрибут должен быть обычным (не поле), иначе цепочка полей не гарантируется;
- `field` без `{...}` игнорируется (это обычный текст);
- после `blocks.set_attributes` поля пересчитываются; атрибуты-поля нельзя задать вручную
  (они попадают в `skipped: ["TAG:field"]`).

### 5.1. Как это устроено внутри (DXF/Teigha)

Связанные поля в эталоне `KIP_PRIBOR` (DXF-экспорт):

```
ATTDEF POSITION  (handle 5A6052E4)  text="INST1"
ATTDEF POS_CABLE (handle 5A6052E8)  text="C-INST1", flags=8 (preset)
  extension dictionary -> ACAD_FIELD -> DICTIONARY -> key TEXT -> FIELD (5A6052EB)
    field code (_text): "C-%<\\_FldIdx 0>%"
    child FIELD (5A6052EC):
      code:  "\\AcObjProp.16.2 Object(%<\\_ObjIdx 0>%,1).TextString"
      data:  ObjectPropertyId = 330 5A6052E4  (ObjectId атрибута POSITION)
      cache: ACFD_FIELD_VALUE = "INST1"
    ACFD_FIELD_VALUE: "C-INST1"
ATTDEF J1_WIRE   (handle 5A6052EF)  text="INST1-1"
    code: "%<\\_FldIdx 0>%-1"  -> child -> POSITION
```

В DXF поля лежат не в тексте `1` атрибута, а в объектах `FIELD` (словарь `ACAD_FIELD` ->
`TEXT`); глобальный `ACAD_FIELDLIST` (`FIELDLIST`) перечисляет все поля чертежа. На листе
с полями ACAD объектов `FIELD` могут быть тысячи; базовые формулы: `AcObjProp`, `AcVar`,
`AcExpr` и обёртка текстового поля `_text`.

В нативном API nanoCAD (`Teigha.DatabaseServices`):
- `Field(fieldCode, true)` — текстовое поле; полный код строится подстановкой
  `%<\AcObjProp.16.2 Object(%<\_ObjId <ObjectId.OldIdPtr>%,1).TextString>%` в литерал;
- `DBObject.SetField(field)` привязывает поле к свойству `"TEXT"` владельца;
- `FieldEngine.EvaluateFields(db, 32, objIds, null, null, EvalFields.Recursive)` пересчитывает;
- `field.GetStringValue()` / `field.Value` — вычисленный текст; `DBText.GetTextWithFieldCodes()`,
  `GetField()`, `GetChildren()`, `GetData("ObjectPropertyId")` — чтение;
- `DBText.Invisible` / `AttributeDefinition.Invisible` — скрытость, `HasFields` — наличие поля.

Наш `BlocksFields.cs` при создании блока:
1. создаёт все `ATTDEF` и запоминает `tag -> ObjectId`;
2. для каждого `field` строит полный код и вызывает `Field(fullCode, true)` + `SetField`;
3. пересчитывает поля и синхронизирует `TextString` кэшем значения.

При вставке (`blockInsert`) атрибуты создаются через `AttributeReference.SetAttributeFromBlock`,
поля пересоздаются под `ObjectId` атрибутов конкретной вставки (источники находятся через
`GetData("ObjectPropertyId")` поля определения), затем `EvaluateFields` и синхронизация текста.

## 6. Проверка и отладка

```
spds__blocks.inspect {"name": "SVP_CAB_TAG"}
```

Ответ по определению: `attributes[]` с `tag`, `prompt`, `default`, `invisible`, `constant`,
`preset`, `verify`, `handle`, `hasField`, `fieldCode`, `outerCode`, `children`, `value`.
`fieldCode`/`outerCode` в API могут быть уже развёрнуты в `\AcObjProp.16.2 ...\_ObjIdx 0...`
(в DXF тот же внешний FIELD сериализуется как `C-%<\_FldIdx 0>%` + дочерние поля).
В `log` ответа `blocks.create`/`insert`/`set_attributes` пишутся строки `поле ... <- TAGS`,
`field(handle): value='...' st=Success/0/`; при ошибках — сообщения исключений. Если поле не
создалось — `log` содержит ошибку; не «лечить» это подменой на статический текст.

Проверка вставки (проверено на копии `SVP_2FT_LT_TT_r3_probe.dwg`):
```
spds__blocks.inspect {"id": 12345}           # id = handle (число) из blocks.insert
spds__blocks.set_attributes {"documentPath": "...", "id": 12345,
                             "values": {"POSITION": "FT102"}, "confirm": true}
spds__blocks.inspect {"id": 12345}
```
Ожидается: `CAB_TAG` = `C-FT102`, `W1` = `FT102+` и т.д. `set_attributes` пересоздаёт поля
вставки по шаблону определения блока (полученному из `FIELD`/`GetChildren()`), затем
вычисляет их; поэтому связанные поля обновляются сразу, даже если исходный атрибут изменён
в той же операции вместе с несколькими зависимыми (например, `HOSE_TYPE` → `NOTE_HOSE`).
Если поле в определении не распознано (`ReadTemplate`), в `log` будет сообщение, а атрибут
останется со старым текстом.

## 7. Скрытые атрибуты и подсчёт материалов

Рекомендуемый набор скрытых атрибутов на блок кабельной сборки/полки:

| Тег | Пример | Назначение |
|---|---|---|
| `MATERIAL` / `CABLE_TYPE` | `КУИНнг(А)-LS 2x2x1,0` | марка кабеля для группировки |
| `LENGTH_M` / `LEN` | `15` | длина, м (числовая строка) |
| `UNIT` | `м` | единица |
| `HOSE` | `Труба ПВХ 20` / `Герда-МГ-20-нг-LS` | рукав/гофра |
| `HOSE_LEN` | `3` | длина рукава |
| `FIT` | `РКн20` | ввод/фитинг |
| `FIT_QTY` | `2` | количество вводов |
| `SUBSYSTEM` | `АТХ` / `ПТ` | фильтр по подсистеме |
| `CATEGORY` | `cable` / `hose` / `fitting` / `box` | тип строки для сводного подсчёта |
| `QTY` | `1` | количество (для комплектов/коробок) |

Правила:
- скрытые атрибуты — `invisible: true`, `preset: true`, `constant: false`;
- имена тегов стабильные и латиницей (A-Z, цифры, `_`) — так проще группировать отчётом;
- числовые значения пиши строкой без единиц измерения (единица — отдельный тег `UNIT`);
- при вставке блока значения скрытых атрибутов передаются в `values` обычным образом;
- поля и скрытые атрибуты можно совмещать: например, `CABLE_TAG` — поле `C-{POSITION}`,
  а `CAB_NAME` — скрытый атрибут с полным обозначением.

Как считать:
- для **произвольных блоков** стандартные таблицы-отчёты СПДС не строят выборку по `INSERT`;
  данные скрытых атрибутов извлекаются скриптом/таблицей (например, через `blocks.inspect`
  или экспорт DXF) с группировкой по `MATERIAL`/`CATEGORY` и суммой `LENGTH_M * QTY`;
- для **нативных отчётов СПДС** (`McTable` с `ReportSource`) используются объекты СПДС —
  `McUMarker` и др. (см. `02-markers-links.md`): скрытые данные лучше хранить в свойствах
  маркеров, а графику блока показывать как часть сборки/маркера;
- если нужен и блок, и нативный отчёт — ставьте рядом маркер с теми же свойствами и
  связывайте его с блоком/объектом через `SetFeedBackAtribute` (feedback) или группу.

## 8. Реализация и сборка

- C#: `PRPR_APISTART_NC/src/BlocksFields.cs` (+ `SpdsMarkers.cs`, `MarkerLinks.cs`),
  маршруты в `ApiServer.cs`: `/api/blockCreate`, `/api/blockInsert`,
  `/api/blockSetAttributes`, `/api/blockInspect`; шаги `/api/svpNative`: `markerfull`,
  `markerset`, `markerlink`, `markerref`, `groupcreate`.
- Python MCP: `tools/nanocad-combine/blocks_markers.py` (инструменты `blocks.*`,
  `markers.*`), подключён в `tools/nanocad-combine/spds_server.py`; разрешённые маршруты —
  `tools/nanocad-mcp/server.py` (`NanoCadBridge.post`).
- **Автозагрузка из `load.config`**: nanoCAD грузит модуль раньше `hostdbmgd`/`mapimgd`.
  Не используйте в автозагружаемой DLL лямбды/LINQ-замыкания, захватывающие типы Teigha
  (`ObjectId`, `DBText`, `Transaction`, ...): компилятор создаёт display-класс с полем
  внешнего типа (`Dictionary<string,ObjectId>`), и модуль молча не загружается при старте
  (через NETLOAD та же DLL работает). Проверено 27.12.2026: замена таких лямбд циклами
  восстановила автостарт. Для быстрой проверки без перезапуска собирают алиас
  `PRPR_APISTART_NC_fixN` (порт 8733+N, N≥5) и NETLOAD-ят его.
- Сборка C# (из корня репозитория):
  ```powershell
  $env:DOTNET_ROOT="$PWD\runtime\dotnet"
  .\runtime\dotnet\dotnet.exe build PRPR_APISTART_NC\PRPR_APISTART_NC.csproj -c Release -p:Platform=x64 `
    "-p:NanocadSdk=C:\Program Files\Nanosoft\nanoCAD x64 26.0/bin_nPlat" `
    "-p:NanoCadHostBin=C:\Program Files\Nanosoft\nanoCAD x64 26.0/bin"
  Remove-Item Env:DOTNET_ROOT
  ```
  Затем при закрытом nanoCAD скопировать `bin/x64/Release/PRPR_APISTART_NC.dll` в
  `PRPR_APISTART_NC/dist/` и запустить nanoCAD (см. `nanocad-live-stand`).
- Тесты Python: `runtime\nc2-venv\Scripts\python.exe -m unittest discover -s tools/nanocad-combine -p test_blocks_markers.py -q`.
