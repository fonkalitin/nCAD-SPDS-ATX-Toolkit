# СПДС-сущности: форматы, параметрические объекты, группы

> **Связанные документы:** [02_TABLES_MARKERS_UI.md](02_TABLES_MARKERS_UI.md) (маркеры), [01_MCDI_OBJECTS.md](01_MCDI_OBJECTS.md) (MCS_SCRIPT), операции ParamObj

---

## Карта типов (кратко)

| Сущность | Класс API | Источник в БД | Скрипт MCDI | CustomEntity .NET |
|----------|-----------|---------------|-------------|-------------------|
| **Формат СПДС** | `McFormat` | Шаблон «Форматы СПДС» / MCDI | Да (`FORMAT.mcdi`) | `CustomEntity` формата |
| **Параметрический объект** | `McParametricObject` | MCDI / Мастер объектов | Да (MCS_SCRIPT) | `McCustomNativeBase` + `ParamObj` |
| **Группа СПДС** | `McGroup` (: `McUMarker`) | MCDI «Группа» | Да | `CustomEntity` группы (эксп.) |
| **Универсальный маркер** | `McUMarker` | MCDI маркера | Да (атрибуты) | — |
| **Таблица** | `McTable` | MCDI | Да | таблица CustomEntity |

---

## 1. Форматы СПДС (`McFormat`)

### 1.1. Что это

**Формат СПДС** — рамка листа по ГОСТ/СПДС с основной надписью, зонами, нумерацией листов, полями шифра/стадии/заказчика. На чертеже представлен объектом `Multicad.Symbols.McFormat` (внутренний тип `mcsDbObjectFormat`).

Два пути появления на чертеже:

1. **Нативный SPDS-формат** — шаблон из БД элементов (MCDI `FORMAT.mcdi`, UI «Форматы СПДС»), объект `McFormat`.
2. **Пользовательский формат** — `[CustomEntity] пользовательский формат` с `ParamObj`, инициализация через `ElementId` + скрипт объекта.

### 1.2. MCDI / MCS_SCRIPT (FORMAT)

Из `FORMAT.mcdi` («Автозаполняемые форматы»):

- `strTheName = "Форматы"`, `strTheType = "Общее"`
- Public-параметры: `format`, `orientation`, `cipher_tag`, `num`, `amo`, `auto_list`, `TableMagnetPoint`, …
- `OnConnect` к шаблону «Форматы СПДС» — копирование полей с эталонного формата

### 1.3. API `McFormat` (SDK)

| Метод / свойство | Назначение |
|------------------|------------|
| `GetAllFormats(bool onlyAutonumbered, McDocument sheet)` | Все форматы на листе |
| `GetFormatAtPoint(Point3d)` | Формат в точке |
| `GetScaleAtPoint(Point3d)` | Масштаб в точке |
| `CreateNextFormat()` | Следующий лист цепочки |
| `GetNextSheet` / `GetPrevSheet` / `GetFirstSheet` / `GetLastSheet` | Навигация по листам |
| `PointInFormat(Point3d)` | Точка внутри рамки? |
| `SetStandard(Standarts)` | ГОСТ/стандарт |
| `Name`, `Width`, `Height`, `Sheet`, `SheetCount`, `Autonum`, `Origin`, `Direction` | Свойства рамки |
| `AdditionalFields`, `Zones`, `CentringMarks` | Поля и зоны |

### 1.4. Программная работа (/ Printor)

**Сбор форматов на листе:**

```csharp
McDocument sheet = McDocument.WorkingDocument.ActiveDocSheet;
List<McFormat> formats = McFormat.GetAllFormats(onlyAutonumbered: false, sheet);
```

**Цепочка форматов + таблица** (`MAINCOMANDS`):

```csharp
McParametricObject nextFormat = new McParametricObject();
nextFormat.Initialize(formatElementId);           // ElementID из БД
nextFormat.SetImplementationAndProcess(prev.Implementation);
nextFormat.Origin = new Point3d(prev.Origin.X + workspaceWidth + margins, prev.Origin.Y, prev.Origin.Z);
nextFormat.DbEntity.AddToCurrentDocument();
nextFormat.ConnectToObjects(new[] { prevFormatId }, false, null);  // OnConnect в MCDI
```

**custom format:** `FormatExt` → `ParamObj.Initialize(FormatExt.ElementId)`.

Шаблон: [`templates/22_McFormat_SpdsOperations.cs`](templates/22_McFormat_SpdsOperations.cs), [`15_McFormat_PlotOperations.cs`](templates/15_McFormat_PlotOperations.cs)

### 1.5. Отличие McFormat vs пользовательский формат

| | `McFormat` | `CustomEntity` формата (CustomEntity) |
|---|-----------|---------------------------|
| Тип | Нативный SPDS symbol | McCustomNativeBase + ParamObj |
| Печать | `McFormat.GetAllFormats`, COM Plot | GUID + native fallback |
| Связи | `ConnectToObjects` (MCDI OnConnect) | `ReferenceItems`, ExValue |
| PlotAreas | Нативные SPDS | Кастомные области |

---

## 2. Параметрические объекты СПДС (`McParametricObject`)

### 2.1. Что это

**Параметрический объект** — runtime-представление элемента базы СПДС с **MCS_SCRIPT** в MCDI: параметры, связи, диалоги, пересчёт, отрисовка. Класс SDK:

> «Параметрический объект, реализующий модель поведения, отрисовку и прочее, сохранённое в БД.» — `McParametricObject`

Создание в UI: **Мастер объектов** → сохранение в `.mcdi` → импорт в БД элементов.

### 2.2. Два слоя реализации

| Слой | Технология | Когда |
|------|------------|-------|
| **Native SPDS** | MCDI + MCS_SCRIPT | Арматура, участки, форматы из базы Nanosoft/|

Оба на чертеже доступны как `McParametricObject` (напрямую или через `ExtObjConvert`).

### 2.3. Жизненный цикл (программно)

```
Initialize(elementId)     — создать экземпляр по ID элемента БД
SetImplementationAndProcess(name) — исполнение (вариант из БД)
Origin = Point3d(...)   — точка вставки
DbEntity.AddToCurrentDocument()
ConnectToObjects(ids, updateRelated, extraParams) — вызов OnConnect в скрипте
Change(exValues, updateRelated) — OnChangeParameters
CallMethod("MethodName") — пользовательский метод скрипта
Disconnect()            — сброс всех связей
```

### 2.4. Параметры

| API | Назначение |
|-----|------------|
| `Public` / `Protected` | `ExValueCollection` — как ActHeader в MCDI |
| `GetOrCreate(name)` | Получить/создать ExValue |
| `Change(...)` | Вызов OnChange + каскадный пересчёт |
| `ElementID` | ID элемента в БД элементов |
| `Implementation` | Имя исполнения (простая установка) |
| `Origin` | Точка вставки («положение первого штриха») |

### 2.5. Связи параметров

**MCDI:** `SetParamConstraint(param, obj, EXPR, "obj.field", bBidirect)` в `OnConnect`.

**.NET programmatic:**

```csharp
parObj.ConnectToObjects(new List<McObjectId> { otherId }, updateRelatedImmediately: false, extraParams: null);
```

**Граф связей на чертеже:** `parObj.DbEntity.ReferenceItems` (`McReferenceItem`).

### 2.6. ElementID vs hex UID

| Идентификатор | Использование |
|---------------|---------------|
| `ElementID` (long) | `McParametricObject.Initialize(elementId)` |
| Hex UID | `McTable.LoadFromBase`, `McGroup.LoadFromBase`, `McUMarker.LoadFromBase` |

хранит `ElementId` как `static long` в каждом CustomEntity (напр. `FormatExt.ElementId`).

Шаблон: [`templates/23_McParametricObject_Operations.cs`](templates/23_McParametricObject_Operations.cs)

---

## 3. Группы СПДС (`McGroup`)

### 3.1. Что это

**Группа СПДС** — элемент БД, объединяющий **набор объектов чертежа** в один размещаемый блок. В SDK:

- Класс: `Multicad.Symbols.McGroup`
- **Наследует `McUMarker`** (`McGroup : McUMarker` — по nav SDK)
- Сохраняется в БД элементов как MCDI (типовые схемы, фильтры, оборудование)

UI: сборка объектов → сохранение как «Группа» в базе → вставка на чертеж одной командой.

### 3.2. Отличия от других типов

| Критерий | `McGroup` | `McParametricObject` | `McUMarker` | `McCustomNativeBase` |
|----------|-----------|---------------------|-------------|---------------------|
| Базовый класс | McUMarker → McEntity | McParametricObject | McUMarker | McCustomNativeBase |
| MCDI-скрипт поведения | Ограничен / состав группы | Полный MCS_SCRIPT | Атрибуты маркера | C# OnDraw/OnEdit |
| Состав объектов | **SetObjects / GetObjects** | ReferenceItems, OnConnect | — | ReferenceItems |
| LoadFromBase(hex) | **Да** | Initialize(ElementId) | Да | — |
| PlaceObject() | **Да** | AddToCurrentDocument | AddToCurrentDocument | AddToCurrentDocument |
| FeedBack атрибуты | Наследует McUMarker | ObjectProperties / ExValue | Да | ParamObj |
| Типичное use | Типовая схема, фильтр | Арматура, труба, формат | Позиция ESC/КИП | P&ID objects |

**Ключевое:** группа — **контейнер экземпляров**, маркер — **шаблон с атрибутами**, параметрический объект — **скриптовая модель с связями**.

### 3.3. API `McGroup` (SDK nav + mapimgd)

| Метод | Назначение |
|-------|------------|
| `LoadFromBase(Int64 dbUID)` | Загрузить группу из БД элементов (наследуется от McUMarker) |
| `PlaceObject()` | Интерактивное размещение на чертеже |
| `CreateGroup(string name)` | Создать пустую группу программно |
| `SetObjects(List<McObjectId>)` | Задать состав группы |
| `GetObjects(out List<McObjectId>)` | Получить объекты группы |
| `RemoveObjects(List<McObjectId>)` | Удалить объекты из группы |
| `ObjectInGroup(McObjectId, out int type)` | Проверка принадлежности; type: 0=simple, 1=reflection |
| `GetOriginalGroup()` | Исходная группа (при копиях) |
| `GroupName` | Имя группы |
| `SaveGroupInArray` / `LoadGroupFromArray` | Сериализация состава в byte[] |
| `SetFeedBackAtribute`, `AddTag`, … | От McUMarker — атрибуты и связи |

### 3.4. вставка групп из словаря

```csharp
// GROUPS.cs
long uid = Convert.ToInt64(hexBaseId, 16);
McGroup group = new McGroup();
group.LoadFromBase(uid);
group.PlaceObject();
```

Словарь UID: `SYSTEM_DICTIONARIES.GroupIDs` — фильтры, арматура, насосы, типовые схемы (`FILTER1`, `PUMP1`, …).

### 3.5. кастомная сущность «Группы»

`пользовательская группа : McCustomNativeBase` (TypeID = McParametricObject) — **не** то же самое, что `McGroup` из БД. Это .NET-обёртка для логики ; native группы — через `McGroup.LoadFromBase`.

### 3.6. Типовые операции с группой

| Задача | Подход |
|--------|--------|
| Вставить типовую схему | `LoadFromBase(hex)` → `PlaceObject()` |
| Собрать группу из выделения | `CreateGroup` → `SetObjects(selectedIds)` → сохранить в БД (UI) |
| Проверить входит ли объект | `ObjectInGroup(id, out type)` |
| Проброс атрибута на элементы | Через атрибуты McUMarker (FeedBack) или post-placement `ObjectProperties` |
| Разгруппировать | SDK/UI; programmatic — `GetObjects` + работа с каждым Id |

Шаблон: [`templates/24_McGroup_SpdsOperations.cs`](templates/24_McGroup_SpdsOperations.cs)

---

## 4. Сводка: добавление на чертеж

| Сущность | Типовой код |
|----------|-------------|
| Формат native | `McFormat.GetAllFormats` / UI; цепочка через `McParametricObject.Initialize` |
| Параметрический | `new McParametricObject(); Initialize(id); Origin=...; AddToCurrentDocument()` |
| Группа | `new McGroup(); LoadFromBase(uid); PlaceObject()` |
| Маркер | `new McUMarker(); LoadFromBase(uid); AddToCurrentDocument()` |
| Таблица | `new McTable(); LoadFromBase(uid); PlaceObject()` |
| CustomEntity | `new ValveExt(); DbEntity.AddToCurrentDocument()` |

---

## 5. Шаблоны

| Файл | Содержание |
|------|------------|
| `22_McFormat_SpdsOperations.cs` | GetAllFormats, GetFormatAtPoint, chain |
| `23_McParametricObject_Operations.cs` | Initialize, Connect, Change, Disconnect |
| `24_McGroup_SpdsOperations.cs` | LoadFromBase, PlaceObject, SetObjects, ObjectInGroup |

---

## Источники

- SDK 26.0 `mapimgd.xml`, `multicad_nav.json`
- `GROUPS.cs`, `MAINCOMANDS.cs`, `OBJECTS.cs`, `печать форматов/SpdsFormatHelper.cs`
- MCDI: `FORMAT.mcdi.extracted.mcs`
- Habr: [MultiCAD custom primitives](https://habr.com/ru/companies/nanosoft/articles/184482/)
