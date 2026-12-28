# Проба нативной позиции СВП из БД СПДС

Дата: 2026-12-27. Документ пробы — новый `runtime/test-dwg/SVP_native_probe_r1.dwg` (вне Git).
Продолжение [207](207_SPDS_DB_SVP_TEMPLATES.md), раздел 6. Ответы маршрута, сигнатуры типов
и снимок экрана — `knowledge/atx/etalon/svp_native_probe/`.

## 1. Инструмент

Маршрут `POST /api/svpNative` (`PRPR_APISTART_NC/src/SvpNativeProbe.cs`), клиент
`tools/spds_db/svp_native.py`. Пишет только в документ из поля `document`, если он активный;
каждый шаг — одна точка отмены.

| Шаг | Что делает |
|---|---|
| `group` | `new McGroup().LoadFromBase(mcsuid)`; `placeFlags` ≥ 0 — `PlaceObject(PlaceFlags)`, иначе `DbEntity.AddToCurrentDocument()` |
| `groupbin` | `McGroup.LoadGroupFromArray(byte[])` из `Documents.GroupBin` (base64) |
| `marker` / `table` | `McUMarker` / `McTable` `.LoadFromBase(mcsuid)` и вставка |
| `param` | `McParametricObject.Initialize(mcsuid)` (класс БД 647) |
| `trace` / `connector` | `McTraceObj2` / `McConnectorObj2`: шаблон через `DataServices.Connection.GetElement(mcsuid)` и `LoadFromXmlTemplate(Element)`; геометрия `Trace` (`Polyline3d`) или `InsertPoint`; `start`/`end` — `McGeomParam.Init(id, точка)`; `placer` — `McTraceCustomPlacer.FinalizePlaceObject(true, true)` |
| `connect` | `IsEnableConnectionTo`, `UpdateAttachTracePosition`, `UpdateInteractObjects`, `UpdateNetIDs` |
| `inspect` | сетевая модель: `ObjNetId`, `NetNetId`, `ObjNetState`, `ParamStart/End` (цель, параметр), `AttachDistance*`, `GetInteractObjects()`, входящие ссылки |
| `describe` | открытые конструкторы, свойства и методы типа с типами параметров |
| `reportdump`, `reportobjects`, `reportarea`, `reportpreset`, `reportrebuild` | маршруты `/api/filterDump`+`getTable`, `filterObjects`, `reportTypeFilter`, `reportPreset`, `reportRebuild` с проверкой документа (раздел 4) |
| `reportfilters`, `reportfiltername`, `reportcells`, `reporttrigger`, `tablesave` | `ReportTemplate.cs`: фильтры строк-источников, имя в условии фильтра (правка SSetData) и область, формулы по номеру строки-источника, триггер перестроения, `McTable.SaveToBase()` (раздел 6) |

## 2. Результаты

| Что | Итог |
|---|---|
| Сборка «КИП с кабелем v1» `PlaceObject(Silent \| Wout_Position \| Wout_Params)` | **Разворачивается целиком**: `McGroup` + ядро «КИПиА на схеме внешних», `McTraceObj2` «Кабель КИПиА» (шаблон применён, `ObjNetId` 34), «Кабельный маркер», `McTable` «Описание КИПиА на схеме внешних», «Длины и типы кабеля и материалов», «Кабель и способ прокладки», «КИП-ОЛ-Дистанционный», «Выноска КИПиА на плане», «Обозначение технол. линии». Но точку вставки nanoCAD всё равно спросил в командной строке («Укажите точку вставки или [Угол]»), вызов ждал ввода ~95 с |
| Та же сборка через `AddToCurrentDocument` | только пустой `McGroup` «Маркер группы», частей нет |
| Ядро КИП, кабельный маркер (`McUMarker.LoadFromBase`) | вставляются |
| «Перечень КИПиА на схеме внешних» (`McTable.LoadFromBase`) | вставляется как заготовка: строки `ReportSource` с формулами `=Object.KIPtagID`, `=Object.pos`, `=Object.wire1…`, строк данных нет — отчёт не перестроен |
| «Клеммная коробка» (класс 647) | `McTable.LoadFromBase` — `false`; `McParametricObject.Initialize` — создаётся `McParametricObject` (на эталоне коробка — `McTable`, вероятно старая версия) |
| Трасса и коннектор без шаблона (только `TemplateUId`) | создаются с именами «Трасса»/«Коннектор» — шаблон не применяется |
| Трасса и коннектор через `GetElement` + `LoadFromXmlTemplate(Element)` | **шаблон применяется**: «Кабель КИПиА», «Точка подключения кабеля», свойства из XML |
| Привязка конца трассы `McGeomParam.Init(коннектор, точка)` до вставки | после `AddToCurrentDocument` и `FinalizePlaceObject` `ParamEnd` снова пустой |
| `connect` после вставки | `UpdateNetIDs` даёт обоим `ObjNetId`/`NetNetId`; `UpdateAttachTracePosition` — `false`, `GetInteractObjects` пуст. `IsEnableConnectionTo` для шаблонных объектов — `false` (типы соединения «Кабель» и «Электроснабжение»), для безшаблонных — `true` |

Сигнатуры (из `describe`): `McTraceObj2.Trace : Polyline3d`, `ParamStart/End : McGeomParam`
(`Init(McObjectId, Point3d)`, `IsNull`, `Param`, `Data`, `ID`); `McConnectorObj2.InsertPoint : Point3d`,
`setPoints(ICollection<Point3d>)`; `McGroup.LoadGroupFromArray(byte[])`, `GetObjects(ref List<McObjectId>)`;
`McEntity.PlaceFlags`: `Normal=0`, `Wout_Position=1`, `Silent=2`, `Wout_Params=4`;
`CreateObjectFlags`: `Default=0`, `WithoutDbProperties=1`.

## 3. Выводы

1. Позицию КИП целиком даёт сборка из БД — тот же путь, что у пользователя в редакторе. Осталось
   убрать запрос точки: попробовать `PlaceObject` с `AdditionalParameters` (точка вставки) или
   `groupbin` (`LoadGroupFromArray`), сравнить с `PlaceObject`.
2. Шаблоны трасс и коннекторов применять только через `Element` (`DataServices.Connection.GetElement`).
3. Привязку трассы к коннектору программно получить пока не удалось. Нужен эталон привязки:
   пользователь штатно протягивает «Кабель КИПиА» к «Точке подключения кабеля» в документе пробы,
   затем `inspect` обоих — какие `ParamStart/End`, `AttachDistance*` и `GetInteractObjects` ставит редактор.
4. Таблица-отчёт вставляется «сухой», но перестраивается — см. раздел 4.

## 4. Перестроение «Перечня КИПиА на схеме внешних» (таблица 1414)

Ответы — `knowledge/atx/etalon/svp_native_probe/report_*.json`, снимок `report_r1.webp`.

Шаблон из БД: две строки `ReportSource`, обе с областью `Box` (пусто) и фильтром по имени:

| Строка | Фильтр по имени | Формулы | Высота |
|---|---|---|---|
| секция КИП | «Маркер связи для схем внешних проводок» — ядро из папки «старые версии» (MCSUID 4813428912442156032) | `Object.KIPtagID`, `pos`, `kipParam`, `"proc_place.name"`, `asuType`; обратная запись `ctlSetValue(A4; Object.KIPtagIDto)` … | 8, видимая |
| секция кабелей | «Кабельный маркер» | `Object.wire1…wire6`, `Implementation`, `cableFullName`, `Pos`; обратная запись `ctlSetValue(B1; Object.w1)` … `ctlSetValue(J1; Object.PosKIP)` | 0, служебная |

Что сработало (по шагам, всё отменяемо):

| Шаг | Итог |
|---|---|
| `reportTypeFilter {ids:[], area:"Document"}` | фильтр по имени находит 2 кабельных маркера, ядро — 0; строк данных нет |
| `reportPresetRows`, `reportTypeFilter {ids:[1412]}` (`CreateAutoFilter`), `reportRebuild` | фильтр «взведён» (все 9 `McUMarker` листа), строк данных всё равно нет — `UpdateSystemRow` сам отчёт не разворачивает |
| `cellFormulaSet` в ячейке строки `ReportSource` с **новым** текстом, затем `reportRebuild` | **отчёт развернулся**: 5 → 23 строки `ReportData` (по строке на каждый маркер в каждой секции). Тот же текст формулы не принимается (`SetCellFormula=False`) и не срабатывает |
| `reportPresetRows` секции (ядра / кабельные маркеры) + снова смена формулы + `reportRebuild` | 9 строк: КИП — по ядру «КИПиА на схеме внешних» только номер `1` (`pos`, `kipParam` в ядре нет); кабели — `PT5+ PT5- … В корпусе - 2 клеммы | C-PT5 | PT5` и то же для PT112 |
| секция КИП на маркер «КИП-ОЛ-Дистанционный» (1432) | `| PT112 | Давление | Линия 1 |` — видимая строка; итог 8 строк |

Выводы:

- Триггер перестроения — изменение формулы ячейки `ReportSource` (`SetCellFormula` с другим текстом)
  после настройки фильтров; так же развернулась угловая спецификация в `nCAD-SPDS-ATX` (сессия 120).
  Новые фильтры без нового изменения формулы не применяются.
- Новые маркеры шаблон не подхватывает по имени: секция КИП ищет старое ядро. Рабочий источник
  секции КИП — маркер прибора «КИП-ОЛ-Дистанционный» (`pos`, `kipParam`, место в процессе), у ядра
  «КИПиА на схеме внешних» этих полей нет. Номер `KIPtagID` в новых маркерах пуст.
- Обратная запись работает и опасна: `ctlSetValue(B1; Object.w1)` ссылается на абсолютную ячейку `B1`
  (заголовок), и в кабельный маркер 1430 в `w1…w4` записался текст «Перечень КИПиА на схемах
  внешних проводок». `KIPtagIDto`/`posTo` у «КИП-ОЛ-Дистанционный» нет — запись пропускается.
  Перед использованием в рабочих чертежах шаблон надо поправить (или снять служебную секцию).

Рецепт для таблицы-отчёта из БД: `reportTypeFilter {ids:[образец], area:"Document"}` →
`reportPresetRows` для каждой секции со своими объектами (снизу вверх, индексы строк сдвигаются) →
`cellFormulaSet` в любой ячейке `ReportSource` с новым текстом → `reportRebuild` → `getTable`.
Эти маршруты не проверяют документ: в пробе их вызывал `runtime`-скрипт, сверявший активный документ
по COM перед каждым вызовом (во время пробы активный документ однажды сменили). В `/api/svpNative`
добавлены те же шаги с проверкой документа — `reportdump`, `reportobjects`, `reportarea`,
`reportpreset`, `reportrebuild`; работают на стенде с перезапуска 20:45.

## 5. Стенд

- После перезапуска ярлыком дважды поднимались два экземпляра nanoCAD; порты держал один.
  Лишний (только «Без имени0») закрыт `CloseMainWindow`. После запуска проверять `Get-Process nCadS` и
  владельца порта 8734.
- Только что открытые чертежи с объектами СПДС сразу показывают `DBMOD=1` (пересчёт при открытии),
  без правок пользователя.
- Свой чертёж можно сохранить через COM `Document.Save()` без активации — активный чертёж соседа не
  меняется.

## 6. Своя исправленная копия «Перечня КИПиА» в БД

Общие факты (SSetData, триггер, `SaveToBase`) вынесены в канон: nCAD_Base
`docs/39_SPDS_REPORT_TABLE_FROM_DB_AND_MCCONNECTION.md`. Здесь — что сделано в этом стенде.

Код: `PRPR_APISTART_NC/src/ReportTemplate.cs` (шаги `report*`/`tablesave` маршрута `/api/svpNative`),
`tools/spds_db/sset_filter.py` (чтение и правка имени в SSetData, тест `tests/test_sset_filter.py`),
`tools/spds_db/kip_list.py` (исправление и перестроение «Перечня», тест `tests/test_kip_list.py`),
`tools/spds_db/elements.py` (последние элементы БД, только чтение).

Порядок `kip_list.py` для исходного шаблона 6249562628425526513 (таблица 1449):

1. `reportfiltername` строки-источника 0: имя «КИП-ОЛ-Дистанционный», область `Document`
   (путь «мешок» — `s_Ok`, пересборка мешка не понадобилась). Пресеты объектов не нужны.
2. `reportfiltername` строки-источника 1 (кабельные маркеры): только область `Document`.
3. `reportcells`: формулы `ctlSetValue(<столбец>1; …)` служебной секции (строка-источник 1,
   столбцы 10–18) заменены пустыми — в ячейке остаётся `=`, запись заголовка в маркеры снята.
4. `reporttrigger`: `=(f)`, затем `f`, затем `reportRebuild`.

Итог в пробном чертеже: секция КИП — PT112 | Давление | Линия 1, кабели C-PT5 и C-PT112.

`tablesave` (`McTable.SaveToBase()`, с согласия пользователя, первая запись в БД):

| Элемент | Что |
|---|---|
| 2546 / MCSUID 6249562628425526513 | исходный шаблон, не изменён (2025-03-07, 4053 Б) |
| 30922 | первое сохранение из таблицы 1449 — вместе с кэшем строк данных пробного чертежа |
| **30923 / MCSUID 5266417160531154474** | «Перечень КИПиА на схеме внешних_NEW», папка `NEW_OBJECTS`, прототип 1659 Б; сохранён из пустого черновика после перестроения и **заменил** 30922 (тот же MCSUID) |

Проверка 30923 в пробном чертеже (таблица 1451): после вставки 5 строк, после `reporttrigger` — 8 строк
с данными листа. Вставка: `kip_list.py --document … --fixed` (без правки фильтров, только триггер).
MCP: инструмент `spds.native` (шаги записи — `confirm=true`, `tablesave` — ещё `confirmDatabase=true`).

Открыто:

- имя элемента `…_NEW` — переименовать в редакторе БД СПДС;
- шаг `table` отвечает «нет Origin»: таблица встаёт в точку по умолчанию, `x`/`y` не применяются;
- перестроение отчёта в генераторе СВП (`tools/svp/build_svp.py`) пока не подключено.
