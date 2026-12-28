# MCDI, MCS_SCRIPT, AutoCalc и формы (наработки nCAD-SPDS-ATX)

Краткий конспект проверенных наработок из соседнего репозитория
`nCAD-SPDS-ATX` (и `nCAD_Base`), если этот checkout есть рядом. Переносимый источник
этого навыка — файлы `skills/blocks-fields-markers/references/`. Если соседнего
репозитория нет, работать по этим файлам; недостающую внешнюю ссылку помечать
`not_evaluated`. При расхождении источник истины — фактические файлы БД/DWG.

## 1. `.mcdi` и MCS_SCRIPT

Источник: `nCAD-SPDS-ATX/docs/03_SPDS_MCDI_OBJECTS.md`.

- **MCDI** (`MC independent database format`) — бинарный контейнер базы элементов СПДС:
  1. **Object script** — `MCS_SCRIPT` (логика параметров, связей, диалогов);
  2. **Graphics script** — отдельный блок отрисовки (`MoveToA`, `LineToA`, `DrawReference`,
     `UText`, ...).
  Скрипт и графика строго разделены; **вручную `.mcdi` не редактировать** — только Мастер
  объектов / редактор БД СПДС / импорт.
- Язык `MCS_SCRIPT`: C-подобный, без классов/namespace, функции `function Name { ... }`,
  строки в `"..."`, комментарии `//`, типы `real/string/int`, `Point(x,y,z)`,
  `Vector`, `Plane`, `UnknownVal`.
- Жизненный цикл объекта: `ActHeader` (объявление параметров), `OnInitialization`,
  `OnMakeParameters`, `OnDialog`/`ShowForm`/`UniDialog`, `SetGripPoint`/`OnMoveGripPoint`,
  `BeforeConnect`/`OnConnect` (связи с другими объектами), `OnChangeParameters`,
  `OnMakeGeometry`, `OnFinalOwnerCalc`.
- `ActHeader`:
  - `Public(...)` — видимые свойства, экспорт в отчёты;
  - `Protected(...)` — внутреннее состояние;
  - `Changeable(...)` — редактируемые через панель свойств.
- Связи MCS: `SetParamConstraint(param, obj, EXPR, "obj.field", bidirect)` (параметрическая
  связь), `SetGeomConstraint`, `ResetAllConstraint`.
- Таблицы/каталоги в объекте: `LoadInCache(Mark); SelectInCache("kFirst", "Mark", "~", new.Mark);`
  `SelectInCache(2, "kFilter", "Material2", "~", Material1);` и т.п.
- Диалоги: `ShowForm("Form1")`, `UniDialog(DBFLD, ..., VFLD, ..., BFLD, ..., RADIO, ...)`,
  `DLGRESULT = 1` для автоподтверждения.
- Экспорт в отчёты: `export, "04.01. ..."`, `export_table1, "..."` и др.
- Импорт MCDI в runtime (.NET):
  ```csharp
  Connection conn = new Connection();
  Folder root = conn.GetRoot();
  Folder target = root.GetSubFolder("PROMPROEKTOR") ?? root.CreateSubFolder("PROMPROEKTOR");
  target.Import(mcdiFilePath);
  ```
  Конфиг `prPr_DBConfig.ini` (`[MCDI_N]`, `[dbStructure]`, `[spdsDB]`); шаблон
  `nCAD-SPDS-ATX/templates/07_MCDI_Database_Import.cs`.
- Богатый корпус: `_MCDI_ObjectCode/00_docs/SPDS_MCDI_SCRIPT_GUIDE.md` (23 раздела),
  `02_extracted_code/*.extracted.mcs`, `03_llm_training/mcdi_spds_llm_dataset.jsonl`.

## 2. AutoCalc универсального маркера (`McUMarker`)

Источник: `nCAD-SPDS-ATX/docs/22_MCU_MARKER_AUTOCALC_SYNTAX.md` (снято с маркера
«Монтажные элементы и материалы v4»; каталог `Table0` — MCSUID 5769264079075465877).

- Формула атрибута — строка в фигурных скобках: `{ выражение }`; движок MCS при успехе
  заменяет `Value` результатом.
- Функции: `iff(условие ; тогда ; иначе)` (разделитель `;`!), `ceil(x)`, `string(x)`;
  операторы `== != && / *`, логика по непустому/ненулевому.
- Ссылки на поля — имя атрибута того же маркера: `Material1`, `saveMat`, `tableMaterialCode`.
  Конкатенация: `{MaterialPos1AndSep}{MaterialPos2AndSep}`.
- **Самоссылка в ложной ветке — защёлка (latch)**, не баг:
  `{ iff( saveMat == 3 ; tableCableTrayEnablerMat; CableTrayEnablerMat3) }`.
  Пока условие ложно, поле читает само себя → формула остаётся в `Value`; когда истинно —
  сворачивается в значение каталога.
- Типы атрибутов (по Description):
  - `AutoCalcAttrib [...]` — вычисляемые формулы `{ iff… }`;
  - `CustomFormAttrib [...]` — пишет кастомная форма (`mcFormName=Main`), например `saveMat`;
  - `* ...` — пользовательский ввод/флаги формы;
  - без префикса — метаданные/кэш каталога.
- Паттерны:
  - **P1 Catalog-latch**: `MaterialPosN ← tableMaterialGroupID`, `MaterialN ← tableMaterialName`,
    `codeMatN ← tableMaterialCode`, `MaterialUnitN ← tableMaterialUnit` и т.д.:
    `{ iff( saveMat == N ; tableX; SlotN) }`.
  - **P2 Qty-mode**: `CalculateMatN` = 3 (лоток), 2 (в сечении), 1 (шаг крепления), 0;
  - **P3 Qty-ceil**: `ceil( ... (TraceTotalQt / MountStep) * MaterialQtN_Place ... )`;
  - **P4 Display-switch**: `iff( MarkerTypeSelector == 1 && String2 == ""; prefix; ... )`;
  - **P5 Concat**: склейка позиции `PosNum`;
  - **P6 Text-under-line**: вторая строка полки (`showMatName`/`showMatQ` → самоссылка `String2`).
- Поток данных: форма `Main` пишет staging `table*`, ставит `saveMat=N` → защёлки слота N
  копируют значения; `CalculateMatN`/`MaterialQtN` считают количество; графика маркера
  показывает результат. Header (`Documents.Header`) — UI/кнопки, не эти формулы.
- Важно: live `Value` часто уже свёрнут; наличие/отсутствие `{ iff… }` в `getMarkerLogic`
  не доказывает полноту словаря формул.

## 3. Полное чтение любого McUMarker (playbook)

Канон: `nCAD-SPDS-ATX/docs/design/04_MARKER_FULL_READ_PLAYBOOK.md`;
навык `nCAD-SPDS-ATX/skills/spds-marker-fields-formulas/SKILL.md`;
экспортёр `nCAD-SPDS-ATX/tools/export_marker_logic_snapshot.py`.

```text
python tools/export_marker_logic_snapshot.py
python tools/export_marker_logic_snapshot.py --handle <id>
python tools/export_marker_logic_snapshot.py --mcsuid <templateMCSUID>
python tools/export_marker_logic_snapshot.py --grid-tsv <marker_grid_rows.tsv>
```

Каналы (все доступные): `/api/getMarkerLogic` (live), `/api/harvestFormulas`,
`/api/explainRawFormulas`, `/api/probeMarkerTemplate`, `/api/probeMarkerStream`,
PostgreSQL `Resources.Russian`/`Documents.Header`/Tables, память открытой сетки
(`--grid-tsv`, Base docs/23). Выход: `marker_<id>_logic_snapshot.json` + `*_coverage.json`
(`coverage.level`: `complete` / `partial-strong` / `partial-live-folded` / `incomplete`;
формулы `formulas[].raw`, поля, `handlers[]` тела функций Header, шаблонные документы/таблицы).

Правила: перед переписью маркера — сначала снимок; если `partial-live-folded` — добрать
template/stream/grid; `formulas[].raw` — истина по тексту, live value — результат.
Не путать с `spds-marker-fields-formulas` из nCAD-SPDS-ATX: это инструмент исследования
шаблонов БД, а наши MCP-инструменты `spds__markers.*` — создание/связывание экземпляров.

## 4. Формы и клонирование маркер↔объект

В `nCAD-SPDS-ATX` есть отдельные навыки (полезны при разработке своих шаблонов в `.mcdi`):

- `spds-marker-to-object-form-clone` — клонирование CustomForm/Table0 у маркера;
- `spds-form-editor-handler-binding` — привязка обработчиков формы/кнопок;
- `spds-native-form-codec`, `spds-native-form-lists`, `spds-native-dynamic-form-rows` —
  кодек и списки нативных форм СПДС;
- `spds-native-report-table`, `spds-tableedit-catalog` — таблицы-отчёты и каталог `Table0`;
- `spds-native-insert-leader`, `spds-native-callout-shelf` — нативные выноски/полки;
- `spds-marker-fields-formulas` — полное чтение и формулы.

## 5. Как это применять к СВП (метод 3)

- Своя мини-БД: создать в Мастере объектов/редакторе БД шаблон маркера «Выноска кабеля СВП»
  (по образцу ATX v4/v6): атрибуты `Pos`/`CableType`/`L`/`Hose`/`Fit`/`Rkn`/`Qty`,
  слоты материалов (latch `saveMat`), форма `Main` с каталогом `Table0`, формулы AutoCalc
  для позиции/количества; экспортировать `.mcdi`; импортировать в БД СПДС и получить MCSUID.
- Экземпляры создавать `spds__markers.create` (template/MCSUID), свойства задавать
  `markers.update`, связи — `markers.link` (feedback, типы 1/2) и `markers.reference`
  (ReferenceInfo/RTF, односторонняя).
- Отчёты — `McTable` с `ReportSource` по маркерам (`spds.native` шаги `report*`/
  `reporttrigger`); см. `references/02-markers-links.md` и `nCAD-SPDS-ATX/docs/28_...`.
- Если шаблон ещё не в БД: можно временно использовать `InitMarker` + `AddTag` или
  универсальный существующий шаблон (например, «Кабельный маркер» 5079389768976474628),
  но полноценные формулы/форма/скрытые поля живут именно в шаблоне `.mcdi`/БД.
