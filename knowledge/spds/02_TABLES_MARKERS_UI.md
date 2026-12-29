# Таблицы, маркеры, UI в nanoCAD

> **См. также:** [03_ENTITIES_FORMATS_GROUPS.md](03_ENTITIES_FORMATS_GROUPS.md) — **группы СПДС** (`McGroup` наследует `McUMarker`), форматы, параметрические объекты; отличия от универсальных маркеров и CustomEntity .

## McTable — таблицы СПДС

> **Формулы ячеек / группировка отчёта** (fx, `Summ`/`Count`, диалог «Группировка и объединение», CHM `tables_14…19`):  
> [06_MCTABLE_FORMULAS_GROUPING.md](06_MCTABLE_FORMULAS_GROUPING.md).  
> Не путать с AutoCalc маркера `{ iff… }` — [22](05_MARKER_AUTOCALC.md).

### Вставка из базы элементов

```csharp
static McTable InsertTableFromBase(string hexUid)
{
    long tableUid = Convert.ToInt64(hexUid, 16);
    McTable table = new McTable();
    table.LoadFromBase(tableUid);
    table.PlaceObject(); // интерактивное размещение
    return table;
}
```

Примеры UID таблиц СПДС:

| Команда | Hex UID | Назначение |
|---------|---------|------------|
| EQUIPEXP | 44A92297331E8348 | Спецификация оборудования |
| TUBEEXP | 49741E74DFA15FD9 | Трубопроводы |
| KIPID | 554A06EE45FF5254 | Идентификаторы КИП |

Шаблон: [`templates/06_McTable_Operations.cs`](templates/06_McTable_Operations.cs)

### Пользовательская таблица CustomEntity

### Экспорт McTable

| Направление | класс |
|-------------|------------|
| → Word (OpenXML) | `McTableToXmlParser` |
| → Excel | `EXCEL_TABLE_PARSER` |
| Команды | `TABLEEXPORT`, `TABLETODOCX` |

### GlobalEvents + таблицы

```csharp
GlobalEvents.ObjectChanged += (_, e) => McTableHighlighter.Rehighlight(e);
GlobalEvents.EditObject += (_, e) => McTableHelper.ObjectLinker.OnEditObject(e);
```

Клик по ячейке с формулой → открытие filter window.

## McUMarker — маркеры / условные обозначения

### Вставка программно

```csharp
var marker = new McUMarker();
marker.LoadFromBase(templateUid); // long hex UID из базы
marker.DbEntity.AddToCurrentDocument();
// позиционирование через geometry helpers
marker.DbEntity.ObjectProperties["TAGID"] = "ESC-001";
```

### Чтение UID с экземпляра (без LoadFromBase)

Для массового сканирования — только `DbEntity` properties / reflection (`SpdsMarkerUidSafeReader`).

### ESC auto-insert (ImportMCObjData)

- `EscSpdsMarkerInserter.TryInsertAt(x, y)`
- `EscAutoInsertOrchestrator` — сетка маркеров
- Spatial index: `EscMarkerSpatialIndex`

Шаблоны: [`08_McUMarker_Operations.cs`](templates/08_McUMarker_Operations.cs), [`19_McUMarker_FeedBackLink.cs`](templates/19_McUMarker_FeedBackLink.cs), [`20_MarkerPropertyReference_RtfLink.cs`](templates/20_MarkerPropertyReference_RtfLink.cs), [`21_MarkerBidirectionalPair_Scenario.cs`](templates/21_MarkerBidirectionalPair_Scenario.cs)

---

## §1. Нативная связь маркера с объектом (СПДС UI / McUMarker)

> **Область:** атрибут **McUMarker** ↔ свойство **любого объекта чертежа** (параметрический объект, другой маркер, таблица).  
> **Не путать с:** `SetParamConstraint` (MCDI), `ReferenceItems` (граф P&ID), логическим `PID_PrimeKIP_ID` ().

### 1.1. Концепция

**Универсальный маркер** (`Multicad.Symbols.McUMarker`) — объект СПДС, шаблон которого хранится в **базе элементов** (MCDI). Атрибуты маркера могут:

- хранить локальное значение;
- **заимствовать** значение с другого объекта («Добавить свойство с объекта»);
- участвовать в **вычисляемых полях** (формулы между атрибутами одного маркера).

Доступ к runtime-значениям: `marker.DbEntity.ObjectProperties["имя_атрибута"]`.  
Доступ к API привязки: `McUMarker.SetFeedBackAtribute(...)`.

**Требование среды:** модуль **СПДС** загружен в процессе nanoCAD.

### 1.2. Четыре типа связи (UI Мастера маркеров)

Источники: [Habr — Универсальный маркер](https://habr.com/ru/companies/nanosoft/articles/585608/), [nanoCAD 25 Universal marker](https://www.nanocad.in/2D-design-3D-modeling-solution/25/en/topic/universal-marker).

| Тип (UI) | Направление | Поведение |
|----------|-------------|-----------|
| **Односторонняя** | Объект → маркер | Изменение свойства источника обновляет атрибут маркера |
| **Двусторонняя** | Объект ↔ маркер | Изменение в маркере propagates в объект, и наоборот |
| **Базовая** | Маркер → объект | Свойство объекта меняется **только** из маркера |
| **Односторонняя (жёсткая)** | Объект → маркер | Значение только из объекта; тип связи нельзя сменить в UI |

Настройка в UI:

1. Мастер объектов → редактирование шаблона маркера → таблица атрибутов.
2. Тип атрибута: **«Добавить свойство с объекта»**.
3. При вставке маркера — указать объект-источник и свойство.
4. Выбрать тип связи (одно-/двусторонняя / базовая).

Проверка: двойной клик по маркеру → **«Подсветить исходный объект»** (`HighLightObjects`).

### 1.3. API MultiCAD .NET (SDK 26.0, `mapimgd.xml`)

| Метод | Назначение |
|-------|------------|
| `LoadFromBase(Int64 dbUID)` | Загрузка шаблона маркера из БД элементов |
| `AddTag(name, value, bCreateText)` | Добавить атрибут; `bCreateText=true` — текст в графике |
| `RemoveTag(name)` | Удалить атрибут |
| `SetFeedBackAtribute(attr, sourceId, sourceProp, int1, int2)` | **Привязка атрибута к объекту** |
| `HighLightObjects(bool, Color)` | Подсветить связанные объекты |
| `InitMarker(szType)` | Ручная инициализация без БД |

Сигнатура `SetFeedBackAtribute`:

```csharp
void SetFeedBackAtribute(
    string markerAttributeTag,    // тег атрибута маркера (szTag)
    McObjectId sourceObjectId,
    string sourcePropertyName,    // имя свойства источника (szProp)
    int iPtyType,                 // тип свойства источника: mcPropsObject=0x2000, mcPropsField=0x10000, mcPropsProject=0x80000
    int iFeedType                   // тип связи в UI СПДС: 1 двусторонняя, 2 односторонняя («Базовая»)
);
```

**`iFeedType`** (проверено на СПДС 24.1 — индекс combo в мастере маркера, не McReferenceDirection):

| Значение | UI |
|----------|-----|
| 1 | Двусторонняя (источник ↔ маркер) |
| 2 | Односторонняя («Базовая» в SDK: источник → маркер) |

> `McReferenceDirection` в IMcObjects.h (1/2/3) — для ReferenceInfo, не для `SetFeedBackAtribute`.

**`iPtyType`** — не тип связи, а `mcsPropertyType` свойства источника (`mcPropsObject` и т.д.).

> В production-коде метод **пока не вызывается** — зафиксирован в `ESC_AUTO_INSERT_PLAN.md` как POC. Логические связи идут через запись `ObjectProperties` (см. §1.6).

### 1.4. Программная привязка (шаблон)

```csharp
// Маркер B: атрибут linked_pos ← свойство pos маркера A (двусторонняя)
McUMarkerFeedBackLinker.TryBindAttribute(
    markerB,
    markerAttributeTag: "linked_pos",
    sourceObjectId: markerA.DbEntity.ID,
    sourcePropertyName: "pos",
    sourcePropertyKind: SourcePropertyKind.Object,
    feedType: MarkerFeedBackLinkType.TwoWay);
```

Шаблон: [`templates/19_McUMarker_FeedBackLink.cs`](templates/19_McUMarker_FeedBackLink.cs)

### 1.5. Маркер ↔ маркер

Нативно **McUMarker может быть источником** для другого маркера: `sourceObjectId = otherMarker.DbEntity.ID`, `sourcePropertyName = "pos"`.

Для **двусторонней** связи двух маркеров:

1. **Рекомендуемый путь:** одна `SetFeedBackAtribute` с `TwoWay` (B.linked_pos ↔ A.pos).
2. **Альтернатива:** две симметричные TwoWay-связи (B←A и A←B) — см. сценарий §3.
3. **Не native TwoWay:** вычисляемое поле в шаблоне MCDI, ссылающееся на атрибут другого маркера (только в рамках одного маркера — ссылки между экземплярами через FeedBack или ReferenceInfo).

### 1.6. логическая односторонняя связь (без SetFeedBackAtribute)

`ImportMCObjData` связывает P&ID с маркером назначения **записью ID-полей**, не parametric constraint:

| Атрибут | Назначение |
|---------|------------|
| `PID_PrimeKIP_ID` | ID объекта-источника P&ID |
| `TAGID` | Порядковый номер на листе (1…9999) |
| `pos` | Позиционное обозначение |

Правила (`LinkIntegrityGuard`):

- **Не перезаписывать** непустой `PID_PrimeKIP_ID`.
- Сопоставление строк грида: PID → pos → TAGID.
- Запись через `TryWriteProperty(marker, name, value)`.

Это **односторонняя логическая** связь (данные P&ID → маркер), без auto-sync при изменении источника на другом чертеже.

---

## §4. Ссылки свойств (ReferenceInfo / AddReference) — RTF-поля

> **Область:** автоматическое **обновление строкового свойства-приёмника** при изменении свойства-источника.  
> **Направление:** всегда **источник → приёмник** (односторонняя на уровне SDK).

### 4.1. Концепция (SDK)

Классы: `Multicad.DatabaseServices.ReferenceInfo`, `McDbObject.AddReference`.

**Ссылка** — связь двух **строковых** свойств:

- **Объект-приёмник** владеет ссылкой (`AddReference` вызывается на нём).
- **Свойство-источник** на объекте-источнике (или на том же объекте).
- При изменении источника значение **автоматически** обновляется в RTF-приёмнике.

`McReferenceItem` / `ReferenceItems` — **другой** механизм (граф parametric P&ID, server-client), не путать с `ReferenceInfo`.

### 4.2. Обязательные условия (из SDK remarks)

1. Свойство-приёмник — **только строковое** (часто RTF).
2. Вызвать `receiverDbEntity.AddReference(info, out uint refId)`.
3. Вписать в свойство-приёмник RTF с служебной конструкцией:

```text
<ref id="(refId)">(текущее_значение_источника)</ref>
```

`AddReference` **не** добавляет RTF автоматически — это отдельный шаг.

4. Если `<ref id="...">` удалён из RTF — ссылка «висящая», SDK удалит её при первой возможности. Явное удаление: `RemoveReference(refId)`.

### 4.3. Структура ReferenceInfo

```csharp
var info = new ReferenceInfo(
    sourceObjectId: sourceMarker.DbEntity.ID,
    sourcePropertyName: "pos",
    sourcePropertyType: ReferenceInfo.PropertyType.Object,
    targetPropertyName: "linked_pos"   // свойство-приёмник на ТЕКУЩЕМ объекте
);
info.Formula = "$";  // подстановка значения источника (уточнить POC)

uint refId;
receiverDbEntity.AddReference(info, out refId);

string rtf = MarkerPropertyReferenceLinker.BuildRefRtf(refId, sourceValue);
receiverDbEntity.ObjectProperties["linked_pos"] = rtf;
```

| PropertyType | Когда |
|--------------|-------|
| `Object` | Свойство другого объекта чертежа |
| `Field` | Поле |
| `Project` | Свойство проекта |

### 4.4. API управления ссылками

| Метод | Назначение |
|-------|------------|
| `AddReference(ReferenceInfo, out uint refId)` | Создать ссылку |
| `GetReferenceInfo(uint id, out ReferenceInfo)` | Прочитать |
| `SetReferenceInfo(uint id, ReferenceInfo)` | Изменить |
| `RemoveReference(uint id)` | Удалить |
| `GetReferences()` | Все ссылки объекта |
| `ReferenceInfoCollection.CopyToClipboard` | Обмен ссылками через буфер (UI-паттерн) |

### 4.5. Маркер → маркер через ReferenceInfo

```csharp
MarkerPropertyReferenceLinker.TryLinkMarkerToMarker(
    receiverMarker: markerB,
    receiverAttribute: "linked_pos",
    sourceMarker: markerA,
    sourceAttribute: "pos",
    out uint refId);
```

**Ограничение:** обратное направление (B → A) требует **второй** `AddReference` на маркере A. Это **не** эквивалент UI «двусторонней» связи FeedBack — для true 2-way между маркерами предпочтительнее `SetFeedBackAtribute` с `TwoWay`.

### 4.6. Связь с McEmbed ()

`McEmbedHelper.MakeGeometryRef` — встраивание **геометрии** объекта в RTF (подписи ), не property reference. Другой use case.

Шаблон: [`templates/20_MarkerPropertyReference_RtfLink.cs`](templates/20_MarkerPropertyReference_RtfLink.cs)

---

## §2. Сравнение механизмов связи атрибутов

| Механизм | Объекты | Направление | API | usage |
|----------|---------|-------------|-----|------------|
| **SetFeedBackAtribute** | Маркер ↔ любой McObject | 1-way / 2-way / basic | `McUMarker.*` | POC (ESC plan) |
| **ReferenceInfo** | Строковые свойства | 1-way (source→receiver) | `McDbObject.AddReference` | Не используется |
| **ObjectProperties write** | Логический ID | 1-way manual | `DbEntity.ObjectProperties` | `PID_PrimeKIP_ID` |
| **SetParamConstraint** | MCDI parametric | `bBidirect` TRUE/FALSE | MCS_SCRIPT | P&ID objects |
| **ReferenceItems** | Parametric graph | OnConnect topology | `DbEntity.ReferenceItems` | KIP wires |

---

## §3. Сценарий: два маркера + двусторонняя связь

### 3.1. Цель

Разместить на чертеже **маркер A** (мастер позиции) и **маркер B** (отображение/копия), связать `A.pos` ↔ `B.linked_pos` так, чтобы изменение в любом из них обновляло другое.

### 3.2. Предусловия

| # | Условие |
|---|---------|
| 1 | nanoCAD + модуль СПДС активны |
| 2 | В БД элементов есть шаблон маркера с атрибутами `pos`, `linked_pos` (или переименуйте в коде) |
| 3 | Известен hex UID шаблона (Мастер объектов → Идентификатор), напр. `5340D7F4C95B38EE` для ESC |
| 4 | Плагин с `[CommandMethod("MY_MARKER_PAIR_2WAY")]` загружен |

### 3.3. Пошаговый алгоритм

```
1. uid = Convert.ToInt64("5340D7F4C95B38EE", 16)
2. markerA = new McUMarker(); markerA.LoadFromBase(uid); markerA.DbEntity.AddToCurrentDocument()
3. markerA.DbEntity.Origin = (100, 200, 0)   // или EscCadGeometryHelper.TryMoveMarkerAnchorTo
4. markerA.ObjectProperties["pos"] = "TI-101"

5. markerB = new McUMarker(); markerB.LoadFromBase(uid); markerB.DbEntity.AddToCurrentDocument()
6. markerB.DbEntity.Origin = (250, 200, 0)

7. markerB.SetFeedBackAtribute("linked_pos", markerA.DbEntity.ID, "pos",
      iPtyType: 0x2000 /* mcPropsObject */, iFeedType: 1 /* двусторонняя */)

8. [опционально] симметричная обратная связь A.pos ← B.linked_pos

9. markerB.HighLightObjects(true, Yellow)  — проверка
10. markerA.ObjectProperties["pos"] = "TI-102"  — B.linked_pos должен обновиться
```

### 3.4. Готовая реализация

Полный код команды: [`templates/21_MarkerBidirectionalPair_Scenario.cs`](templates/21_MarkerBidirectionalPair_Scenario.cs)

Команды:

- `MY_MARKER_PAIR_2WAY` — native FeedBack TwoWay
- `MY_MARKER_PAIR_RTF` — альтернатива через ReferenceInfo (1-way)

### 3.5. Диагностика ошибок

| Симптом | Причина | Действие |
|---------|---------|----------|
| `LoadFromBase` false | Неверный UID / СПДС не загружен | Проверить модуль, UID в Мастере |
| `SetFeedBackAtribute` exception | Имя атрибута отсутствует в шаблоне | Сверить MCDI шаблон |
| TwoWay не propagates | Неверный `iFeedType` / `iPtyType` | iPtyType=0x2000/0x10000/0x80000; iFeedType=1 (2-way) или 2 (1-way) |
| B не обновляется | Односторонняя связь | Установить `TwoWay` или вторую связь |
| Origin не меняется | API версии | Использовать `EscCadGeometryHelper` из |

### 3.6. Комментарии к архитектуре

- **Два маркера с одним UID шаблона** — нормальная практика; экземпляры независимы, связь на runtime.
- **Одной TwoWay-связи** может хватить; второй вызов — для симметрии и отладки.
- Для **production (ESC)** пока используется `ObjectProperties` + `TAGID`, не FeedBack — см. §1.6.
- **ReferenceInfo** для пары маркеров — fallback, если FeedBack недоступен; только A→B авто-update.

---

## §5. Типовые сценарии взаимодействия с маркерами

### S1. Маркер ← параметрический объект СПДС (1-way)

Объект `ПЕРВИЧНЫЙ КИП` → маркер позиции на листе КИП.

```csharp
ParObjResolver.TryGetParametricObject(kipObj, out var par);
string pos = par.Public.GetOrCreate("pos").Value.ToString();
McUMarkerFeedBackLinker.TryBindAttribute(marker, "pos", kipObj.Id, "pos", MarkerFeedBackLinkType.OneWay);
```

### S2. P&ID → маркер назначения (логическая 1-way, )

Автовставка ESC: `EscSpdsMarkerInserter` + `LinkIntegrityGuard.TryWriteProperty(marker, "PID_PrimeKIP_ID", sourceId)`.

### S3. Плитка маркеров с TAGID (индексация листа)

`EscMarkerSpatialIndex.BuildFromSheet` → `GetNextTagIdNumber` → `TryAssignTagId`. Без FeedBack — только порядок.

### S4. Маркер ↔ маркер (2-way позиция)

§3 — `MY_MARKER_PAIR_2WAY`.

### S5. Маркер → таблица спецификации (через отчёт СПДС)

Шаблон маркера с атрибутами экспорта; данные попадают в McTable через стандартные отчёты СПДС (не .NET API напрямую).

### S6. Группа маркеров (McGroup)

`McGroup.ObjectInGroup` — объединение маркеров; перемещение группы. Связи атрибутов — per-marker FeedBack.

### S7. Сканирование листа + обновление по конфигу

`ObjectFilter` + `McUMarker.TypeID` → `LinkIntegrityGuard.ReadProperty` → batch `DataGridToObjects`.

### S8. RTF-подстановка pos в текстовое поле маркера (1-way)

`MarkerPropertyReferenceLinker.TryLinkMarkerToMarker` — когда FeedBack недоступен.

### S9. Отвязка и перепривязка

```csharp
marker.RemoveTag("linked_pos");           // удалить атрибут
MarkerPropertyReferenceLinker.TryRemoveReference(db, refId);  // RTF-ссылка
// FeedBack: пересоздать маркер или редактировать через UI Мастера
```

### S10. Валидация целостности перед записью ()

`LinkIntegrityGuard.ValidatePairForWrite` — не перезаписывать чужой PID, проверить `pos`.

---

## §6. Карта шаблонов по теме «связи»

| Файл | Что делает |
|------|------------|
| `08_McUMarker_Operations.cs` | Insert, TAGID, read/write ObjectProperties |
| `19_McUMarker_FeedBackLink.cs` | SetFeedBackAtribute, enum link types, Highlight |
| `20_MarkerPropertyReference_RtfLink.cs` | AddReference + RTF ref |
| `21_MarkerBidirectionalPair_Scenario.cs` | Полный сценарий 2 маркера + 2-way |
| `17_AttributeMapping_ConfigDriven.cs` | JSON mapping grid ↔ properties |
| `18_ParObjResolver_Pattern.cs` | Resolve McParametricObject для источника |

## GSMarker — интерактивная графика

В `OnDraw(GeometryBuilder dc)` каждый примитив:

```csharp
dc.SetGSMarker(SYSTEM_VARIABLES.InteractionPointGSMarker);
dc.Circle(center, radius);
```

Диапазоны (`SYSTEM_VARIABLES.cs`):

```
DefaultStart = 120598
UserGeometry:      120598 – 170598
WireStatus:        +50000 range
ServiceGeometry:   +50000
EmbeddedField:     +50000
OsnapMarker:       +50000
AuxiliaryGraphics: +50000
InteractionPoint:  320598 (single)
DataTable manipulator: 120050980+
```

Шаблон: [`templates/12_GSMarker_Constants.cs`](templates/12_GSMarker_Constants.cs)

## WPF UI внутри nanoCAD

### Child window pattern

```csharp
public static void ShowNanoCadChildWindow(Window window)
{
    var helper = new WindowInteropHelper(window)
    {
        Owner = App.Application.MainWindow.Handle
    };
    window.ShowDialog();
}
```

### Палитры (dockable)

`PALETTES\*_PALETTE` — Assistant, Command, Diagram, Document, Field, Note, Profiler, Valve.

### Dark MessageBox

`DARK_MESSAGEBOX` — замена стандартного MessageBox для тёмной темы .

### Ancestor windows

`ANCESTOR_WINDOW` / `ANCESTOR_APP_WINDOW` — базовые классы форм объектов.

Шаблон: [`templates/10_WPF_UI_NanoCadChild.cs`](templates/10_WPF_UI_NanoCadChild.cs)

## McFormat — форматы листов

```csharp
List<McFormat>? formats = McFormat.GetAllFormats(includeModelSpace: false, sheet);
```

Печать собирает нативные форматы и пользовательские форматы CustomEntity.

Шаблон: [`templates/15_McFormat_PlotOperations.cs`](templates/15_McFormat_PlotOperations.cs)

## Document CustomProperties

```csharp
McDocument doc = ...;
doc.CustomProperties["PLUGIN_VERSION"] = "2.65";
string? ver = doc.CustomProperties["PLUGIN_VERSION"]?.ToString();
```

Шаблон: [`templates/13_DocumentCustomProperties.cs`](templates/13_DocumentCustomProperties.cs)

## Property grid / dynamic properties

```csharp
public class MyDynamicProperty : McDynamicProperty
{
    public override string Name => "MyProp";
    public override object Value { get; set; }
}
```

На `BaseExtObject` — `ExtObjectProperty` для inspector.

## Exception safety в UI

```csharp
PluginRuntime.RegisterGlobalExceptionHooks();
PluginRuntime.RunSafe(() => { /* UI callback */ }, "ContextName");
```

Шаблон: [`templates/16_PluginExceptionHandling.cs`](templates/16_PluginExceptionHandling.cs)

## Config-driven attribute mapping

JSON-карта связывает колонки сетки со свойствами объекта.

Шаблон: [`templates/17_AttributeMapping_ConfigDriven.cs`](templates/17_AttributeMapping_ConfigDriven.cs)

## Интерфейс плагина

| Задача | API / Pattern |
|--------|---------------|
| Модальное окно | WPF ShowDialog + WindowInteropHelper |
| Командная строка | `ed.WriteMessage`, `ed.GetString` |
| Выбор объектов | `McObjectManager.SelectObject(s)` |
| Палитра | WPF UserControl в dock (mapiwpf) |
| Property inspector | McDynamicProperty |
| Progress | WPF ProgressWindow (InsertionProgressWindow) |
