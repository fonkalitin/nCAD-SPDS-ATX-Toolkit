---
name: spds-native-links
description: >-
  Разбор и использование нативных связей nanoCAD СПДС на схемах АТХ: кабели McTraceObj2,
  точки подключения McConnectorObj2, коробки-таблицы, сборки McGroup, таблицы-отчёты и ссылки
  McReferenceItem. Использовать, когда нужно понять, как объекты СПДС связаны на листе, прочитать
  открытый API модуля СПДС без документации или спланировать схему из объектов СПДС со связями.
---

# Нативные связи СПДС

Результаты разбора — `knowledge/atx/docs/206_SVP_NATIVE_SPDS_LINKS.md`. Читать его первым.
Шаблоны в БД элементов и их MCSUID — `knowledge/atx/docs/207_SPDS_DB_SVP_TEMPLATES.md`.
Проба создания позиции из БД и чтение сетевой модели — `knowledge/atx/docs/208_SVP_NATIVE_PROBE.md`.

## Модель за одну минуту

- Позиция КИП = `McGroup` (ядро-маркер «КИПиА на схеме внешних», блок, кабель, кабельный маркер,
  маркеры материалов, таблица описания). С преобразователем — второе ядро и второй кабель.
- Кабель = `McTraceObj2` «Кабель КИПиА»: полилиния и свойства `PosKIP`, `cableFullName`, `wire1…6`, `cabL`.
- Коробка = `McTable` «Клеммная коробка»; кабель входит через `McConnectorObj2`.
- Связи СПДС = `McDbEntity.ReferenceItems`; запись у приёмника, три ClassID:
  `57cb55f8` сборка и FeedBack, `767affd8` таблица → объекты, `ab6aac65` вложенность.
- Таблицы схемы (шапка КИП, угловая, расключение коробок) — отчёты по маркерам через `767affd8`.
- Трасса ↔ коннектор связаны не ссылками, а сетевой моделью `McConnection`
  (`ObjNetId`, `NetNetId`, `GetInteractObjects()`, `ParamStart/End`) — ридера пока нет.

## Инструменты

| Задача | Как |
|---|---|
| Открытые типы и методы DLL без загрузки | `pwsh -File tools/dll_public_api.ps1 <dll> [regex] -Members` |
| Свойства представителей классов эталона | `runtime/test-dwg/class-samples.json`, индекс листа `active-sheet-index.json` |
| Граф ссылок учебного листа СПДС | снимок в `runtime/`; без файла ставить `not_evaluated` |
| Живое чтение | API 8734: `findObjects {classNameContains}` → id; `getObject {id, props}`, `getConnected`, `getGeometry` |
| Шаблоны БД элементов (только SELECT) | `tools/spds_db/svp_templates.py [--json OUT]`; БД `nspds260` на `localhost:5433`, роль `mclogin` |
| Свойства маркера из БД без вставки | `POST /api/probeMarkerTemplate {"mcsuid": N}` |
| Объекты из БД на лист, сетевая модель, сигнатуры типов | `tools/spds_db/svp_native.py --document NAME.dwg STEP ...` (`/api/svpNative`: group, marker, table, param, trace, connector, connect, inspect, describe, report*, tablesave); из MCP — `spds.native` |
| «Перечень КИПиА» с данными листа | `tools/spds_db/kip_list.py --document NAME.dwg --fixed` (своя копия в БД) или без `--fixed` (исправить исходный шаблон на лету) |
| Имя в условии фильтра отчёта | `tools/spds_db/sset_filter.py` (офлайн по `reportdump`), на стенде — шаг `reportfiltername` |
| Последние элементы БД | `tools/spds_db/elements.py --last` / `--after N` / `--mcsuid M` (запуск из `tools/spds_db`, только чтение) |

`getConnected` объекта показывает только его входящие ссылки; связи трассы видны у соседей —
обходить весь лист. `findObjects` возвращает список id, класс брать из `getObject`.

## Правила

- Только чтение на эталонах; живые пробы — на копиях в `runtime/test-dwg/`.
- Отражение `Assembly.LoadFrom` модулей СПДС в отдельном процессе падает переполнением стека
  (рекурсивная подгрузка ресурсов) — использовать `tools/dll_public_api.ps1` (System.Reflection.Metadata).
- Объекты СПДС не клонировать `Entity.Clone()` (получается прокси); создавать из БД СПДС
  (`LoadFromBase`, как `cornerSpecNew`) или конструктором типа с шаблоном.
- Тяжёлый эталон 87 МБ через COM не открывать при чужих несохранённых правках (уронил nanoCAD).
- Схема из одних примитивов нативных связей СПДС не содержит.

## Следующие шаги (из 206)

1. Эталон привязки: пользователь штатно протягивает «Кабель КИПиА» к «Точке подключения кабеля»
   в `runtime/test-dwg/SVP_native_probe_r1.dwg`, затем `inspect` обоих — повторить программно.
2. Убрать запрос точки при `McGroup.PlaceObject` (`AdditionalParameters` или `groupbin`).
3. Подключить `kip_list --fixed` к генератору СВП; переименовать элемент `…_NEW` в редакторе БД.

## Таблица-отчёт из БД (208, разделы 4 и 6; nCAD_Base docs/39)

Вставленная `McTable.LoadFromBase` таблица «сухая» (область `Box`, старое имя в условии фильтра).
Исправление без пресетов: `reportfiltername {source, name, area:"Document"}` → `reportcells` (снять
`ctlSetValue` со ссылкой на строку 1) → `reporttrigger` (формула `=(f)`, затем `f`, затем
`reportRebuild`). Без смены текста формулы `UpdateSystemRow` новые фильтры не применяет. Секции
адресовать номером строки-источника — номера строк сдвигаются после перестроения.

Своя копия «Перечня КИПиА на схеме внешних» уже в БД: элемент 30923, **MCSUID 5266417160531154474**
(фильтры исправлены, обратная запись снята) — после вставки нужен только `reporttrigger`.
Исходный 6249562628425526513 (элемент 2546) не трогать.

`tablesave` (`McTable.SaveToBase()`) — запись в БД, только с согласия пользователя: из чужого элемента
создаёт новый, из своего — заменяет его (тот же MCSUID). Строки данных сохраняются как кэш — сохранять
таблицу из пустого черновика после перестроения.

## Как создавать (из 208)

- Позиция КИП целиком: `new McGroup(); LoadFromBase(mcsuid); PlaceObject(PlaceFlags 7)` — части
  создаются, но nanoCAD спрашивает точку вставки. `AddToCurrentDocument` даёт пустую группу.
- Трасса/коннектор: `new McTraceObj2()`, шаблон — `LoadFromXmlTemplate(new DataServices.Connection().GetElement(mcsuid))`;
  одного `TemplateUId` мало. Геометрия: `Trace = Polyline3d`, `InsertPoint`.
- Класс БД 647 («Клеммная коробка») — `McParametricObject.Initialize(mcsuid)`, не `McTable`.

## Ловушки БД

- Имя элемента — `Resources` с `ElementRID = 1`; имя папки — `Resources.Counter = Folders.NameRID`.
- Сборки (`Parts`) и эталон называют части старыми именами: «Длины и типы кабеля и материалов» =
  «Длина кабеля», «Провода КИПиА… (на кабель)» = «Маркировка клемм в коробке (на кабель)».
- Сборку, загруженную как `McUMarker`, не видно целиком (18 общих свойств) — грузить как `McGroup`.
- psql и редактор БД СПДС одновременно не использовать.
