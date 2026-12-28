# Маркеры СПДС и нативные типы связей

## 1. Модель в одном абзаце

Для нативных отчётов и связей на листе используются объекты СПДС, а не обычные блоки:
`McUMarker` (шаблон из БД элементов СПДС по `MCSUID`, класс 648), `McGroup` (класс 650,
наследник `McUMarker`), `McTable` (класс 601; отчёт или параметрическая таблица),
`McTraceObj2` (класс 821, кабель-трасса), `McConnectorObj2` (класс 820, точка подключения).
Шаблон загружается `LoadFromBase(mcsuid)` (для трасс/коннекторов — через
`DataServices.Connection.GetElement(mcsuid)` + `LoadFromXmlTemplate`). Свойства экземпляра
лежат в `DbEntity.ObjectProperties` (у маркеров — `McProperty`, значения-строки, формулы
`AutoCalc`/`iff(...)` хранятся в базе шаблона или приходят из MCS).

Связи между объектами:
- **feedback-связь атрибута маркера** с объектом/свойством — `McUMarker.SetFeedBackAtribute`;
- **Assembly/ссылки объектов** — `McDbEntity.ReferenceItems` (`McReferenceItem`: `Source`,
  `Target`, `ClassID`);
- **группы** — `McGroup`, `GetObjects`/`SetObjects`;
- **сетевая модель трасс** — `McConnection.McDynPropObject2` (`ObjNetId`, `NetNetId`,
  `ParamStart/End`, `GetInteractObjects()`), не `ReferenceItems`;
- **ссылки таблиц-отчётов** — запись `McReferenceItem` у таблицы (`ClassID 767affd8…`).

## 2. Известные шаблоны (MCSUID)

Снимок БД `knowledge/atx/etalon/spds_db_svp_templates.json` (только чтение; БД `nspds260`,
`localhost:5433`, роль `mclogin`). Полный список в `spds__markers.templates` и
`knowledge/atx/docs/207_SPDS_DB_SVP_TEMPLATES.md`.

| Шаблон | MCSUID | Класс/вид | Назначение |
|---|---|---|---|
| КИПиА на схеме внешних | 5767403248786411062 | 648 `McUMarker` | ядро прибора: `KIPpos`, `KIPparam`, `KIPplace`, `KIPasu`, `ConnectToJB`, `wireAuto*`/`wireMan*` |
| Кабельный маркер | 5079389768976474628 | 648 `McUMarker` | `cableFullName`, `PosKIP`, `w1…w6`, `wire1…6`, `cabL`, `Wires` |
| Кабельный маркер коробки | 6041628151032438463 | 648 `McUMarker` | маркер кабеля коробки |
| Длина кабеля | 5867240038996249724 | 648 `McUMarker` | «Длины и типы кабеля и материалов»: 77 свойств `matType*`, `unit*` и др. |
| Кабель и способ прокладки | 5779737567157818921 | 648 `McUMarker` | способ прокладки, материал |
| Заземление (PE/FE) | 6071661467881437979 | 648 `McUMarker` | заземление |
| КИП-ОЛ-Дистанционный | 4946786455705267953 | 648 `McUMarker` | рабочий источник секции КИП в отчёте (208) |
| Кабель КИПиА | 5338861761166525758 | 821 `McTraceObj2` | трасса-кабель, XML-шаблон |
| Точка подключения кабеля | 4974481704552484601 | 820 `McConnectorObj2` | коннектор, XML-шаблон |
| Клеммная коробка | 5246987148440947793 | 647 | `McParametricObject.Initialize`, не `McTable` |
| Коробка с 1 кабелем | 5890347166962791695 | 650 `McGroup` | сборка |
| КИП с кабелем v1 | 6129448862968939297 | 650 `McGroup` | сборка (разворачивается `PlaceObject`, спрашивает точку) |
| КИП с преобразователем и кабелями | 5785006546606330900 | 650 `McGroup` | сборка с двумя кабелями |
| Перечень КИПиА на схеме внешних (NEW) | 5266417160531154474 | 601 `McTable` | исправленный отчёт: фильтры `Document`, обратная запись снята |
| Угловая спецификация для схемы внешних (ver.3) | 5577592112116068051 | 601 `McTable` | отчёт по маркерам длин и коробкам |
| Перечень элементов | 5525139739717999387 | 601 `McTable` | отчёт |
| Перечень КИПиА на схеме внешних | 6249562628425526513 | 601 `McTable` | исходный шаблон (не трогать/не сохранять поверх) |

## 3. Инструменты MCP `spds__markers.*`

Реализация: `tools/nanocad-combine/blocks_markers.py` + C# `PRPR_APISTART_NC/src/SpdsMarkers.cs`
(шаги `/api/svpNative`: `markerfull`, `markerset`, `markerlink`, `groupcreate`).

### 3.1. `markers.create` -> шаг `markerfull`

```
POST /api/svpNative {
  "step": "markerfull", "document": "active.dwg",
  "mcsuid": 5079389768976474628, "x": 250, "y": 40,
  "params": { "cableFullName": "C-FT101", "PosKIP": "FT101", "cabL": "15",
              "wire1": "FT101+", "wire2": "FT101-" },
  "links": [
    { "tag": "PosKIP", "target": 1428, "sourceProp": "KIPpos",
      "propertyType": "Object", "feedType": 1 },
    { "tag": "wire1", "target": 1428, "sourceProp": "wire1", "feedType": 2 }
  ]
}
```

Порядок в C#: `new McUMarker().LoadFromBase(mcsuid)` -> запись `params` в
`ObjectProperties`/`SystemProperties`/`CustomProperties` (`McProperty.SetValue`) ->
`SetOrigin(x,y)` -> `DbEntity.AddToCurrentDocument()` -> для каждого `links`
`SetFeedBackAtribute(tag, targetId, sourceProp, propertyType, feedType)` -> чтение
`ObjectReader.ReadFeedBackLinks(marker.ID)`. Один вызов — одна точка отмены (`Undoable`).
Ответ: `id` (handle), `loaded`, `paramsSet`, `paramsMissing`, `paramsErrors`, `origin`,
`links` (по каждой связи: `ok`/`nativeResult`, `connected` — записи `ReferenceItem` с
источником, `feedback`/`matched`), `feedback`, `log`.

Если `mcsuid` не задан, Python-обёртка берёт `template` из `KNOWN_TEMPLATES`
(`markers.templates`). Для незнакомого имени переданный `mcsuid` обязателен.

### 3.2. `markers.update` -> шаг `markerset`

```
POST /api/svpNative { "step": "markerset", "document": "active.dwg", "id": 1430,
                      "params": { "wire1": "FT101+", "cabL": "15" } }
```
Объект находится по handle (`ObjectReader.FromHandle`), берётся `DbEntity`
(`(obj as McEntity)?.DbEntity ?? obj as McDbEntity`), свойства пишутся по трём bag-ам,
затем `DbEntity.Update()`. Возвращает `set`, `missing`, `errors`, `log`. Полезно для
маркеров и любых объектов СПДС с `ObjectProperties`; для `McParametricObject` остаётся
прежний `spds__drawing.object.param.set` (`/api/paramSet`, `Public.GetOrCreate`).

### 3.3. `markers.link` -> шаг `markerlink`

```
POST /api/svpNative { "step": "markerlink", "document": "active.dwg",
  "id": 1430, "tag": "wire1", "target": 1428, "sourceProp": "wire1",
  "propertyType": "Object", "feedType": 1 }
```
`propertyType`: `Object` (по умолчанию, `iPtyType=0x2000`), `Field` (`0x10000`),
`Project` (`0x80000`), `Unknown` (`0`) — это `mcsPropertyType` для `SetFeedBackAtribute`,
**не** `ReferenceInfo.PropertyType`. `feedType`: `1` — двусторонняя, `2` — односторонняя
(«Базовая»). Ответ содержит `nativeResult` (bool возврата `SetFeedBackAtribute`),
`connected` (новые `ReferenceItem` с `Source == target`, ClassID `57cb55f8…`),
`feedback` (чтение `ObjectReader.ReadFeedBackLinks` + RTF-ссылок), `matched`.
Для существующего маркера повторный вызов с тем же `tag` перезаписывает привязку.
Проверено на `SVP_2FT_LT_TT_r3_probe.dwg` 27.12.2026: `nativeResult=true`, в `connected`
появляются записи `Source=<источник>, Target=<маркер>`. Прямое изменение свойства через
`markers.update` (`McProperty.SetValue`) не всегда прогоняет UI-пересчёт feedback — для
гарантированного автообновления строкового свойства используйте `markers.reference`
(см. 4.5); сама нативная связь при этом создана и видна СПДС.

### 3.3-бис. `markers.reference` -> шаг `markerref`

```
POST /api/svpNative { "step": "markerref", "document": "active.dwg",
  "id": 1430, "tag": "CabName", "target": 1428, "sourceProp": "KIPparam",
  "propertyType": "Object" }
```
Создаёт `ReferenceInfo` + `McDbObject.AddReference`, получает `refId` и записывает в
строковое свойство приёмника RTF `{\rtf1\ansi <ref id="...">значение</ref>}` (при
необходимости значение можно задать `sourceValue`, иначе читается из источника).
`propertyType` — уже `ReferenceInfo.PropertyType` (`Object`/`Field`/`Project`/`Unknown`).
Ответ: `ok`, `refId`, `rtf`, `references`. `getMarkerLogic.feedbackLinks` показывает такую
ссылку с `method: "reference"`.

### 3.4. `markers.inspect` (чтение)

Вызывает `POST /api/getMarkerLogic {"id": N}` и `POST /api/getConnected {"id": N}`.
`getMarkerLogic` возвращает `fields`, `formulas`, `feedbackLinks`, `related`, `infoRows`,
`markerSummary` (в MCP-ответе `apiResult.markerLogic`/`apiResult.connected` — это ответы API
8734 в конверте `{ok, value}`); `feedbackLinks` объединяет: (а) зондирование
`McProperty`/`ExtendedAtributes`
(если SDK отдаёт `McAttribut`), (б) `ReferenceInfo`-ссылки (`GetReferences()`), (в) native
feedback через `ReferenceItems` виден в `connected`/`getConnected` (`Source`, `Target`,
`ClassID`, `to`). Внимание: у самого объекта `ReferenceItems` может быть пуст — запись
ссылки хранится у приёмника; для полной картины обходите соседей или используйте
`connected` из `getObject`.

### 3.5. `markers.templates`

Возвращает `known` (см. таблицу выше) и `database_snapshot` из
`knowledge/atx/etalon/spds_db_svp_templates.json`. Источник не заменяет живой запрос к БД:
для неизвестных элементов используйте `tools/spds_db/svp_templates.py` (только SELECT) или
`spds__spds.native` шаг `describe`/`probeMarkerTemplate` через API 8734.

## 4. Нативные типы связей подробнее

### 4.1. Feedback-связь (`SetFeedBackAtribute`)

Сигнатура из `mapimgd.xml`:

```
McUMarker.SetFeedBackAtribute(string szTag, McObjectId id, string szProp, int iPtyType, int iFeedType)
```

- `szTag` — имя атрибута/свойства маркера-приёмника (например, `wire1`, `PosKIP`);
- `id` — `McObjectId` объекта-источника;
- `szProp` — имя свойства-источника (например, `KIPpos`, `wire1`, `cableFullName`, `cabL`);
- `iPtyType` — `mcsPropertyType` из `IMcObjects.h`: `mcPropsObject=0x2000`,
  `mcPropsField=0x10000`, `mcPropsProject=0x80000` (НЕ `ReferenceInfo.PropertyType`!);
- `iFeedType` — `1` (двусторонняя) или `2` (односторонняя, «Базовая»);
- возвращает `bool`; `false` — атрибут/свойство не приняты (неверный `iPtyType`, тег и т.п.).
- Созданная native feedback-связь сохраняется в `McDbEntity.ReferenceItems` приёмника:
  в `getConnected` видны записи с `Source=<id источника>`, `Target=<id маркера>`,
  ClassID `57cb55f8-a02f-42cb-9b6f-f3dc325fe52d` (а также вложенность `ab6aac65…`).
  Наш `ObjectReader.ReadFeedBackLinks` дополнительно обходит `McProperty.ExtendedAtributes`
  (одна `t` в «Atributes»!) и `MarkerLinks` (reflection по внутренним полям `IdFrom/strTag/
  strPropName/lFlags/lData`, как `nCAD_Base/examples/PRPR_markerField`).
  В `MarkerLogicReader` это даёт `feedbackLinks[]` и `related[]` — паспорт источника
  (`sourceId`, `sourceProp`, `dest`, `feedType`). В примере
  `report_cable_marker_writeback.json` у кабельного маркера `PosKIP`/`cableFullName` связаны
  с ядром КИП (Source 1429/1428).

Практическое правило: связь **не заменяет** явные свойства маркера; после создания
проверяйте `nativeResult=true` и `connected`, а значения-приёмники задавайте в `params`
(или через `markers.update`), так как автоподстановка зависит от формул/UI шаблона в БД.
Учебные шаблоны и проверенные константы: `nCAD_Base/templates/19_McUMarker_FeedBackLink.cs`,
`21_MarkerBidirectionalPair_Scenario.cs`; описание:
`nCAD-SPDS-ATX/docs/05_TABLES_MARKERS_UI.md` §1.

### 4.2. `ReferenceItems` (сборки, таблицы, вложенность)

`McDbEntity.ReferenceItems` — коллекция `McReferenceItem` (у нас в API читается в
`ObjectReader.Connected`, в `getObject.connected`). Известные `ClassID` (206):

| ClassID | Роль |
|---|---|
| `57cb55f8-a02f-42cb-9b6f-f3dc325fe52d` | сборка `McGroup` → члены; feedback маркер → маркер/трасса/таблица |
| `767affd8-d285-42e1-8c89-c70e836bb6df` | таблица-отчёт → объекты листа, из которых берёт данные |
| `ab6aac65-4a07-477c-a70e-a97bd1b82fc3` | вложенность таблиц и блоков |

Запись лежит у приёмника (`Source` — источник, `Target` — приёмник). В текущем API
публичного метода создания произвольного `McReferenceItem` нет (в XML SDK есть
`ReferenceInfo` + `McDbObject.AddReference` для ссылок свойств с RTF `<ref id=…>`, это
другой механизм; см. 4.5). Поэтому в наших инструментах нативные ссылки:
- создаются штатными методами СПДС — `SetFeedBackAtribute`, `McGroup.SetObjects`,
  отчётными фильтрами/таблицами из БД, `McConnection`-методами;
- читаются `getConnected`/`getObject`/`getMarkerLogic`.

### 4.3. Группы (`McGroup`)

- шаблонная сборка: `spds.native` шаг `group` (`LoadFromBase` -> `PlaceObject`);
- без запроса точки: `groupparts` (разворачивает части из `GetOriginalGroup()`, сдвигает
  к `(x,y)` и при `keepGroup=true` заново собирает `McGroup`);
- из готовых объектов: шаг `groupcreate` (`POST /api/svpNative`, `ids:[...]`, `x`, `y`) —
  `new McGroup()`, `SetObjects(List<McObjectId>)`, `SetOrigin`, `AddToCurrentDocument`;
  доступен через `spds.native` с `confirm=true`;
- состав читается `getGroup {id}` / `/api/svpNative inspect`.

Сборки из БД (207): «КИП с кабелем v1» 6129448862968939297, «КИП с преобразователем и
кабелями» 5785006546606330900, «Коробка с 1 кабелем» 5890347166962791695. При
`PlaceObject(PlaceFlags 7)` nanoCAD всё равно спрашивает точку вставки; для автоматизации
используйте `groupparts` или соберите позицию из частей.

### 4.4. Трассы, коннекторы и сетевая модель

- шаблон трассы/коннектора грузится только через `DataServices.Connection.GetElement(mcsuid)`
  + `LoadFromXmlTemplate(element)`; одного `TemplateUId` мало;
- `McTraceObj2.Trace` — `Polyline3d`, `McConnectorObj2.InsertPoint`;
- связь «трасса ↔ коннектор» хранится не в `ReferenceItems`, а в `McConnection`:
  `ObjNetId`, `NetNetId`, `ParamStart/End`, `AttachDistance/AngleStart/End`,
  `GetInteractObjects()`; шаг `connect` вызывает `IsEnableConnectionTo`,
  `UpdateAttachTracePosition`, `UpdateInteractObjects`, `UpdateNetIDs`;
- программная привязка шаблонных трассы и коннектора пока не гарантирована (208):
  `IsEnableConnectionTo` для шаблонных пар вернул `false`, `UpdateAttachTracePosition` — `false`;
  для эталона привязки нужен пользовательский протяг в пробном чертеже и чтение `inspect`.

### 4.5. Ссылки свойств `ReferenceInfo` (не путать с feedback)

`McDbObject.AddReference(ReferenceInfo, out uint id)` + в значении строкового свойства
конструкция `<ref id="id">текущее_значение</ref>` в RTF
(`{\rtf1\ansi <ref id="...">значение</ref>}`). `ReferenceInfo` содержит
`SourceObjectId`, `SourcePropertyName`, `SourcePropertyType` (`PropertyType.Object/Field/
Project/Unknown`), `TargetPropertyName`, `Formula` (`"$"` — подстановка значения источника).
Направление всегда источник → приёмник (одностороннее). Если `<ref>` удалить из RTF,
ссылка становится «висящей» и SDK её удалит; явное удаление — `RemoveReference(refId)`.
Обёрнуто в MCP-инструмент `spds__markers.reference` (шаг `markerref` в `/api/svpNative`);
чтение — `MarkerLinks.ReadReferenceLinks` через `McDbObject.GetReferences()` и
`getMarkerLogic.feedbackLinks` (`method: "reference"`). Проверено: `refId` создаётся,
RTF пишется в свойство, ссылка читается. Не смешивать с `SetFeedBackAtribute` (feedback)
и полями ACAD (`AcDbField`). Источник: `nCAD-SPDS-ATX/docs/05_TABLES_MARKERS_UI.md` §4,
`nCAD_Base/templates/20_MarkerPropertyReference_RtfLink.cs`.

### 4.6. Таблицы-отчёты (`McTable`, `ReportSource`)

- `McTable.LoadFromBase(mcsuid)` вставляет таблицу-отчёт; фильтр строки `ReportSource` —
  `McSelectionSet` (сериализуется в `SSetData`, читается `filterDump`).
- После вставки шаблон «сухой»: фильтр ищет объекты по старому имени/области `Box`.
  Рецепт (208):
  1. `reportfiltername {id, source, name, area:"Document"}` (или `reportarea`/`reportpreset`)
     для каждой строки-источника;
  2. `reportcells` — при необходимости убрать обратную запись `ctlSetValue(B1; Object.w1)`
     (абсолютные ссылки на строку 1 портят свойства маркеров);
  3. `reporttrigger` — изменить текст формулы (`=(f)`, затем `f`) и `reportrebuild`.
     Без изменения текста формулы `UpdateSystemRow` новые фильтры не применяет.
- Своя исправленная копия «Перечня КИПиА»: MCSUID 5266417160531154474 (элемент 30923,
  фильтры `Document`, обратная запись снята) — после вставки нужен только `reporttrigger`.
  Исходный 6249562628425526513 не сохранять поверх.
- `tablesave` (`McTable.SaveToBase()`) пишет в БД: из чужого элемента создаёт новый, из
  своего — заменяет (тот же MCSUID). Только с явного согласия пользователя
  (`confirm=true` + `confirmDatabase=true`); сохранять из пустого черновика после
  перестроения, чтобы не зашить кэш строк.
- Отчёт по произвольному блоку `INSERT` не строится: источник отчёта — объекты СПДС
  (`McUMarker` и др.). Для подсчёта по блокам — скрытые атрибуты + извлечение данных
  (скрипт/таблица), либо маркеры (метод 3).

### 4.7. MCDI, AutoCalc и формы (из `nCAD-SPDS-ATX`)

- `.mcdi` — бинарный контейнер базы элементов СПДС (`MCS_SCRIPT` + отдельная графика);
  вручную не редактируется, только Мастер объектов/редактор БД/импорт
  (`Connection`/`Folder.Import`, см. `nCAD-SPDS-ATX/docs/03_SPDS_MCDI_OBJECTS.md`).
- Атрибуты маркера в шаблоне могут быть `AutoCalcAttrib` (`{ iff(...) }`, `ceil(...)`,
  self-latch `saveMat==N`), `CustomFormAttrib` (пишет форма `Main`), служебные `*`.
  Каталог формы — `Table0`; типовой поток: форма пишет `table*` и `saveMat=N`, защёлки
  слота N сворачивают формулы в значения.
- Полное чтение формул — не только live `getMarkerLogic` (значения часто свёрнуты):
  `nCAD-SPDS-ATX/tools/export_marker_logic_snapshot.py` (каналы live/template/stream/
  PostgreSQL/grid TSV, `coverage.level`), см. skill `spds-marker-fields-formulas` и
  `docs/design/04_MARKER_FULL_READ_PLAYBOOK.md`.
- Навыки `nCAD-SPDS-ATX/skills/spds-marker-to-object-form-clone`, `spds-form-editor-handler-binding`,
  `spds-native-form-codec` и др. — для клонирования форм/обработчиков и нативных отчётов.
- Подробный конспект — `05-mcdi-autocalc-forms.md`.

## 5. Пример сценария «кабель + материалы»

1. Создать ядро КИП и кабельный маркер (`markers.create`):
   - ядро: `template: "КИПиА на схеме внешних"`, свойства `KIPpos=FT101`, `KIPparam=Расход`,
     `KIPplace=...`, `wireAuto1=+`, `wireAuto2=-`;
   - кабельный маркер: `template: "Кабельный маркер"`, `PosKIP=FT101`,
     `cableFullName=C-FT101`, `cabL=15`, `wire1=FT101+`, `wire2=FT101-`;
   - связь: `links: [{tag:"PosKIP", target:<ядро>, sourceProp:"KIPpos", feedType:1},
     {tag:"wire1", target:<ядро>, sourceProp:"wire1", feedType:2}, ...]`.
2. Создать маркер «Длина кабеля» (`template: "Длина кабеля"`), заполнить свойства
   материала/длины (имена свойств смотреть `getObject`/`getParams` у шаблона или
   `probeMarkerTemplate`), связать с кабельным маркером/трассой.
3. Трасса `McTraceObj2` + коннектор `McConnectorObj2` шагами `trace`/`connector`/`connect`;
   `CabL`/`cableFullName` — в свойствах трассы/маркера (не выводятся из геометрии сами).
4. Для отчёта вставить таблицу из БД (`table`, лучше 5266417160531154474) и выполнить
   `reporttrigger`/`reportrebuild`; проверить строки `getTable`.
5. Скрытые/расчётные данные для собственных сводок хранить в свойствах маркеров
   (например, `matType*`, `cabL`) и в скрытых атрибутах блоков; не дублировать вручную
   значения, которые должны считаться формулами.

## 6. Ловушки

- `Entity.Clone()` для объектов СПДС не создаёт объект (получается прокси); только
  `LoadFromBase`/конструктор с XML-шаблоном.
- Не редактировать БД СПДС (`tablesave`) без согласия; не запускать psql одновременно с
  редактором БД СПДС.
- Активный документ: все шаги `/api/svpNative`, кроме `describe`/`inspect`, проверяют
  `document`, что защищает соседние открытые чертежи. После открытия чертежей с СПДС
  `DBMOD` может стать 1 без правок (пересчёт при открытии) — не сохранять чужие.
- Тяжёлые эталоны (87 МБ) не открывать через COM при чужих несохранённых правках.
- `McUMarker` без `params` может показать в свойствах сырые формулы AutoCalc; это не
  означает, что значение вычислено. Проверяйте `getMarkerLogic` (`formulas`, `summary`).
