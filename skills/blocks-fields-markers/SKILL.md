---
name: blocks-fields-markers
description: >-
  Навык создания в nanoCAD универсальных блоков с атрибутами (видимыми и скрытыми) и связанными
  полями ACAD (AcObjProp, ссылки на атрибуты блока) и маркеров СПДС McUMarker/групп с нативными
  связями (SetFeedBackAtribute, ReferenceItems, группы, трассы/коннекторы, таблицы-отчёты).
  Использовать, когда нужно заменить группу примитивов блоком, сделать атрибуты для подсчёта
  материалов, связать выноску кабеля с засечками/маркировками через поля, создать или связать
  маркер СПДС, а также для схем СВП АТХ и подобных схем.
---

# Блоки с полями и маркеры СПДС

Назначение: создать блоки с атрибутами и полями ACAD либо маркеры СПДС со связями.

Предпосылки: копия DWG, доступный MCP, словарь [knowledge/spds](../../knowledge/spds/README.md). Handle локален документу.

Вход: состав примитивов или шаблон маркера текущей базы. Выход: блок, поля или маркер и проверка inspect.

Порядок: выбрать метод, создать объект, задать атрибуты, связать поля или feedback, проверить чтением.

Ограничение: MCSUID примера не является константой API. Отсутствующий шаблон — `unsupported`.

Автономный навык: не требует истории чата. Сначала прочитай разделы ниже и нужные файлы
`references/` этого навыка. Примеры запросов — в `examples/`.

## Что выбрать

| Задача | Инструмент / объект |
|---|---|
| Логическая сборка из графики + подписей, повторяется | Определение блока `spds__blocks.create` + `spds__blocks.insert` |
| Подпись должна сама обновляться при смене позиции/марки | Атрибут с шаблоном поля `field: "C-{POSITION}"` или `"{POSITION}-1"` |
| Нужны данные для подсчёта материалов/длин | Скрытые атрибуты (`invisible: true`, `preset: true`, `constant: false`) |
| Нужны нативные отчёты СПДС и связи объектов листа | `McUMarker` из БД СПДС через `spds__markers.create`, связи `spds__markers.link` |
| Нужна коробка/кабель/отчёт как в эталоне АТХ | Шаблоны БД (таблица в `references/02-markers-links.md`), `spds__markers.templates` |

Метод 1 (примитивы + `McFormat`/`McTable` текстом) описан в навыке `svp-wiring-scheme`;
этот навык — про методы 2 (блоки с атрибутами и полями ACAD) и 3 (маркеры СПДС и своя
мини-БД шаблонов). Разбор примеров — `references/03-examples-analysis.md`.

## Инструменты MCP `spds__blocks.*` и `spds__markers.*`

Подключены в `tools/nanocad-combine/blocks_markers.py` (бэкенд `spds` шлюза
`tools/nanocad-combine/spds_server.py`). После правки Python-сервера перезапустить шлюз
`gateway_http.py`; после правки C# — перезапустить nanoCAD с обновлённым
`PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll` (см. навык `nanocad-live-stand`).

| Инструмент | Назначение | Запись |
|---|---|---|
| `spds__blocks.create` | Создать блок: `primitives` (line/polyline/circle/arc/text) + `attributes` (ATTDEF, флаги, поля) | да, `confirm=true` + `documentPath` |
| `spds__blocks.insert` | Вставить блок: `x,y,scale,rotation` (градусы), `layer`, `values: {TAG: value}` | да |
| `spds__blocks.set_attributes` | Изменить атрибуты вставки по handle и пересчитать связанные поля | да |
| `spds__blocks.inspect` | Прочитать определение блока (`name`) или вставку (`id`): теги, флаги, коды и значения полей | нет |
| `spds__markers.create` | Создать `McUMarker` по `mcsuid`/`template`, `x,y`, `params`, `links` одной операцией | да |
| `spds__markers.update` | Записать свойства существующего маркера/объекта СПДС по handle | да |
| `spds__markers.link` | Нативная feedback-связь атрибута маркера с объектом/свойством (`SetFeedBackAtribute`) | да |
| `spds__markers.reference` | RTF-ссылка свойства (`ReferenceInfo` + `AddReference`), однонаправленная | да |
| `spds__markers.inspect` | Логика маркера (поля, формулы, feedback, connected) | нет |
| `spds__markers.templates` | Известные шаблоны (имя → MCSUID, класс) и снимок БД | нет |

Все записи требуют `documentPath` **активного** документа (сравнение полного пути в API 8734)
и `confirm=true`. Чужие чертежи не сохранять; перед записью в рабочий чертёж — строка в
`runtime/COORDINATION.md`. Существующие DWG не перезаписывать: новая ревизия/копия.

## Мини-рецепт: блок с полями

1. Придумай теги: `POSITION` — обычный видимый атрибут; `CAB_TAG`, `W1`, `W2` — поля
   `C-{POSITION}`, `{POSITION}+`, `{POSITION}-`; `MATERIAL`, `LENGTH_M`, `HOSE`, `RKN`,
   `COUNT` — скрытые (`invisible: true`) для подсчёта. `constant` для скрытых не ставить:
   константный ATTDEF не попадает в `AttributeReference` вставки.
2. `spds__blocks.create` с `primitives` и `attributes` (шаблон `examples/block_cable_tag.json`).
3. `spds__blocks.inspect {"name": "..."}` — проверить, что поля созданы (`hasField`, `outerCode`).
4. `spds__blocks.insert` с `values: {"POSITION": "FT101", "MATERIAL": "...", ...}` — handle вставки.
5. `spds__blocks.set_attributes {"id": handle, "values": {"POSITION": "FT102"}}` — связанные
   поля должны обновиться автоматически (`CAB_TAG`, `W1`, `W2`).
6. Если поля не обновились/не созданы — смотреть `log` ответа и раздел «Поля ACAD» в
   `references/01-blocks-fields.md`; не подменять их статическим текстом.

```json
// spds__blocks.create (сокращённо; полный пример — examples/block_cable_tag.json)
{
  "documentPath": "C:/.../SVP.dwg", "confirm": true,
  "name": "SVP_CAB_TAG",
  "baseX": 0, "baseY": 0,
  "primitives": [
    {"type": "polyline", "layer": "SVP_CAB_TAG", "closed": true,
     "points": [[0,0,0.5],[12,0,0.5],[12,6,0.5],[0,6,0.5]]},
    {"type": "line", "layer": "SVP_CAB_SHELF", "x1": 8, "y1": 3, "x2": 30, "y2": 3}
  ],
  "attributes": [
    {"tag": "POSITION", "default": "FT101", "x": 2, "y": 2, "height": 2.5,
     "layer": "SVP_CAB_TAG", "invisible": true, "preset": true},
    {"tag": "CAB_TAG", "default": "C-FT101", "x": 14, "y": 4, "height": 2.5,
     "layer": "SVP_CAB_SHELF", "field": "C-{POSITION}"},
    {"tag": "MATERIAL", "default": "КУИНнг(А)-LS 2x2x1,0", "x": 14, "y": 0.5,
     "layer": "SVP_CAB_SHELF", "invisible": true, "preset": true},
    {"tag": "LENGTH_M", "default": "15", "x": 14, "y": -1, "layer": "SVP_CAB_SHELF",
     "invisible": true, "preset": true}
  ]
}
```

Видимость задаётся ключом `invisible` (по умолчанию `false` — атрибут видим);
ключа `visible` в схеме нет. `POSITION` можно оставить видимым (как в `KIP_PRIBOR`) или
скрытым — тогда на чертеже остаётся только поле `CAB_TAG`.

## Мини-рецепт: маркер СПДС со связью

1. Найти `mcsuid` шаблона: `spds__markers.templates` или `references/02-markers-links.md`.
2. `spds__markers.create`:
   ```json
   {
     "documentPath": "C:/.../SVP.dwg", "confirm": true,
     "template": "Кабельный маркер", "x": 250, "y": 40,
     "params": {"cableFullName": "C-FT101", "PosKIP": "FT101", "cabL": "15", "wire1": "FT101+", "wire2": "FT101-"},
     "links": [
       {"tag": "PosKIP", "target": 1428, "sourceProp": "KIPpos", "propertyType": "Object", "feedType": 1},
       {"tag": "cableFullName", "target": 1428, "sourceProp": "cableFullName", "propertyType": "Object", "feedType": 2}
     ]
   }
   ```
   `target` — handle объекта-источника (например, ядра КИП), значения свойств предварительно
   прочитать `spds__drawing.object.params`/`spds__spds.object.inspect`.
3. Проверить: `spds__markers.inspect {"id": handle}` — `feedbackLinks`/`related`; `spds__markers.update`
   для точечной правки свойств; `spds__markers.link` для добавления связи к существующему маркеру.
4. Нативные отчёты (`spds.native` шаги `report*`, `reporttrigger`) требуют, чтобы фильтр искал
   маркеры в области `Document`, а формула строки `ReportSource` изменилась (см. навык
   `spds-native-links` и `references/02-markers-links.md`).

## Порядок работы

```
- [ ] 1. Прочитать references/03-examples-analysis.md и нужный раздел (блоки/маркеры/СВП)
- [ ] 2. Проверить активный документ и согласовать запись: runtime/COORDINATION.md
- [ ] 3. Для блока: создать (blocks.create) -> inspect -> insert -> inspect -> set_attributes
- [ ] 4. Для маркера: markers.templates -> markers.create -> markers.inspect -> (update/link)
- [ ] 5. Проверить отчёт/подсчёт/обновление связей, сохранить и вернуть активный чертёж
```

## Правила и ловушки

- **Не перезаписывать эталоны** `<внешний корпус примеров>/*.dwg`; анализ только на копиях в
  `runtime/ref_blocks/` или через экспорт DXF. Оригиналы не открывать на запись.
- **`constant: true`** не использовать для скрытых атрибутов подсчёта: константный ATTDEF не
  создаёт ATTRIB у вставки, значение не попадёт в извлечение данных.
- **Поля ссылаются только на атрибуты того же блока** (шаблон `{TAG}`). Для ссылки на чужой
  объект нужен `_ObjId` его ObjectId; в навыке это пока не обёрнуто — не выдумывать шаблон.
- **Один вызов = одна логическая операция**: `blocks.create`/`insert`/`set_attributes` и
  `markers.create` обёрнуты в одну точку отмены nanoCAD.
- **C# маршруты** `/api/blockCreate`, `/api/blockInsert`, `/api/blockSetAttributes`,
  `/api/blockInspect`, а также шаги `/api/svpNative`: `markerfull`, `markerset`, `markerlink`,
  `groupcreate` — в `PRPR_APISTART_NC/src/BlocksFields.cs`, `SpdsMarkers.cs`, `SvpNativeProbe.cs`.
  После сборки DLL в `bin/x64/Release` скопировать в `dist/` может только после остановки
  nanoCAD (файл `dist/PRPR_APISTART_NC.dll` заблокирован запущенным процессом).
- **Шлюз MCP** `gateway_http.py` держит список инструментов на старте: после изменения
  `spds_server.py`/`blocks_markers.py` нужен перезапуск процесса шлюза (не nanoCAD).
- **Формулы/поля СПДС** (`AutoCalc`, `iff(...)`, `ctlSetValue(...)`) — это не поля ACAD;
  не путать. Поля ACAD создают объекты `AcDbField` в словаре `ACAD_FIELD`/`TEXT` владельца.
  Про `.mcdi`, MCS_SCRIPT, AutoCalc, формы и полное чтение маркеров —
  `references/05-mcdi-autocalc-forms.md` и `knowledge/spds/README.md`.
- **`SetFeedBackAtribute`**: `iPtyType` — это `mcsPropertyType` (`Object=0x2000`,
  `Field=0x10000`, `Project=0x80000`), НЕ `ReferenceInfo.PropertyType`; `iFeedType`
  `1` = двусторонняя, `2` = односторонняя («Базовая»). Метод возвращает bool; созданная
  feedback-связь видна в `connected`/`getConnected` как `ReferenceItem` с `Source=источник`,
  `Target=маркер` (ClassID `57cb55f8…`). Для авто-обновления строковых свойств используйте
  также `markers.reference` (ReferenceInfo/RTF).
- **Автозагрузка плагина из `load.config`**: nanoCAD грузит модуль раньше `hostdbmgd`/`mapimgd`.
  Не используйте в таком плагине лямбды/ LINQ-замыкания, захватывающие типы Teigha
  (`ObjectId`, `DBText`, ...): компилятор создаёт display-класс с полем внешнего типа, и
  загрузка модуля при старте падает молча. Проверяйте автостарт после перезапуска nanoCAD,
  а не только через NETLOAD.
- **Отчёт СПДС по произвольным блокам**: `McTable`-отчёты СПДС выбирают объекты СПДС
  (`McUMarker` и др.), а не обычные `INSERT`; для блоков данные скрытых атрибутов извлекаются
  таблицей/скриптом, либо параллельно ставятся маркеры (метод 3).
- Позиции, места установки, типы и длины, не заданные пользователем, — условные; фиксировать
  это в отчёте.
- **Поля ACAD в nanoCAD подсвечиваются серой подложкой** при `FIELDDISPLAY=1` (текст при этом
  корректен). Для чистого экрана: `FIELDDISPLAY 0` / `SetVariable("FIELDDISPLAY",0)` + `REGEN`.
- **Готовые примеры сборки СВП**: `tools/svp/build_svp_blocks.py` (метод 2 — блоки с полями и
  скрытыми атрибутами) и `tools/svp/build_svp_markers.py` (метод 3 — маркеры СПДС и
  feedback-связи); описание результатов — `references/04-svp-application.md`, раздел 5.

## Файлы навыка

- `references/01-blocks-fields.md` — схема JSON блоков, ATTDEF-флаги, внутренности полей ACAD.
- `references/02-markers-links.md` — шаблоны БД СПДС, MCSUID, нативные типы связей и отчёты.
- `references/03-examples-analysis.md` — разбор `учебный чертёж блоков`, `учебный чертёж СПДС`,
  `учебный чертёж СПДС`: блоки, атрибуты, поля, таблицы, слои.
- `references/04-svp-application.md` — применение к СВП АТХ (методы 2 и 3, состав блоков,
  скрытые атрибуты, жёлтые кабельные вводы коробки, подсчёт материалов).
- `references/05-mcdi-autocalc-forms.md` — `.mcdi`/MCS_SCRIPT, AutoCalc `{ iff… }`,
  CustomForm/Table0, полное чтение маркеров. Канон: `knowledge/spds/README.md`.
- `examples/*.json` — готовые payload-примеры.
- `scripts/dump_dxf_fields.py` — офлайн-разбор блоков/полей из DXF-снимка (без nanoCAD).
