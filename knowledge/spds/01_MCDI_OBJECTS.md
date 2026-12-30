# MCDI: объекты базы элементов и MCS_SCRIPT

> **См. также:** [03_ENTITIES_FORMATS_GROUPS.md](03_ENTITIES_FORMATS_GROUPS.md) — форматы (`McFormat`), параметрические объекты (`McParametricObject`), группы (`McGroup`) на чертеже и в API.

## Что такое MCDI

**MCDI** — бинарный контейнер формата `MC independent database format`, хранящий:

1. **Object script** — MCS_SCRIPT (логика параметров, связей, диалогов)
2. **Graphics script** — отдельный блок отрисовки (`MoveToA`, `DrawReference`, `UText`)

> Скрипт объекта и графика **строго разделены**. Редактировать `.mcdi` вручную нельзя — только через Мастер объектов или импорт.

## Язык MCS_SCRIPT

- C-подобный, **не** C#/JavaScript
- Нет namespaces/classes — только `function Name { }`
- Идентификаторы: лatin + `_`, регистр важен
- Строки в двойных кавычках; комментарии `//`

### Типы данных

| Тип | Пример |
|-----|--------|
| `Point(x,y,z)` | `pntOrigin = Point(0,0,0);` |
| `Vector(x,y,z)` | `vecDir = Vector(1,0,0);` |
| `Plane(pnt, normal)` | `WP1 = Plane(pntOrigin, vecDir);` |
| `real`, `string`, `int` | С приведением `real()`, `string()` |
| `UnknownVal` | Sentinel «не инициализировано» |

Координаты: `pnt:x`, `pnt:y`, `pnt:z`

## Жизненный цикл объекта

```
ActHeader          — объявление Public/Protected/Changeable параметров
OnInitialization   — первый запуск, defaults, seted flag
OnMakeParameters   — strTheName, strTheType, WP planes
OnDialog / ShowForm / UniDialog — UI редактирования
SetGripPoint       — позиции grips
OnMoveGripPoint    — реакция на перемещение grip
BeforeConnect      — подготовка к связи
OnConnect          — связь с другим объектом (ключевой!)
OnChangeParameters — реакция на изменение linked params
OnMakeGeometry     — (простые объекты) inline geometry
OnFinalOwnerCalc   — 3D sub-objects (несущие конструкции)
```

### ActHeader — секции параметров

```mcs
function ActHeader {
    NSelect = 1;
    NPart = 0;
    Public(
        pos_tag, "01.02. Позиция на схеме",
        devide1, "●●●[01. ПОЗИЦИОННОЕ ОБОЗНАЧЕНИЕ]●●●",
        ...
    );
    Protected(
        seted, linkedPos_GUID, ...
    );
    Changeable(
        valve_name, ...
    );
}
```

- **Public** — видимые свойства, экспорт в отчёты
- **Protected** — внутреннее состояние
- **Changeable** — редактируемые через панель свойств

## Идентификация объектов ```mcs
strTheName = "Арматура";
strTheType = "Технология производства";
```

Объекты узнают друг друга в `OnConnect` по `obj.strTheName` / `obj.strTheType`.

## Связи (OnConnect)

```mcs
function OnConnect {
    if (obj.strTheName == "Участок трубопровода") {
        SetParamConstraint(pipe_curdiam, obj, EXPR, "obj.pipe_curdiam", FALSE);
        allowableObject = TRUE;
    }
}
```

### API ограничений

| Функция | Назначение |
|---------|------------|
| `SetParamConstraint(param, obj, EXPR, "obj.field", bidirect)` | Параметрическая связь |
| `SetGeomConstraint(...)` | Геометрическая связь |
| `ResetAllConstraint(id)` | Сброс связей |

## Таблицы элементов

```mcs
LoadInCache(Mark);
SelectInCache("kFirst", "Mark", "~", new.Mark);
SelectInCache(2, "kFilter", "Material2", "~", Material1);
```

Типично для арматуры: `FitingType_Table`, `DN`, `ElementGroup_Table`, `ImpCode_Table`.

## Диалоги

```mcs
// Простой
ShowForm("Form1");

// Универсальный
UniDialog(DBFLD, ..., VFLD, ..., BFLD, ..., RADIO, ..., VIDS, ..., TVIDS, ..., VIEW, ...);

// Авто-подтверждение
DLGRESULT = 1;
```

## Графика (отдельный .graphics.mcs)

```mcs
MoveToA(x, y, z);
LineToA(x2, y2, z2);
DrawReference("INLETARROW_GEOM", VFRONT, inletPnt, oX, oY, 1, 0, 1);
UText(point, angle, height, ..., text, ...);
```

## Экспорт в спецификацию

```mcs
export, "04.01. Экспорт данных в отчетные таблицы"
export_table1, "04.02. Экспорт данных в Спецификацию оборудования"
```

## Импорт MCDI в runtime (.NET)

```csharp
Connection conn = new Connection();
Folder root = conn.GetRoot();
target.Import(mcdiFilePath);
```

Шаблон: [`templates/07_MCDI_Database_Import.cs`](templates/07_MCDI_Database_Import.cs)

В API загрузчика и MCP есть штатные обёртки нативных методов: `POST /api/spdsDbImportMcdi` (`Folder.Import`) и `POST /api/spdsDbExportMcdi` (`Element.Export`) в `PRPR_APISTART_NC/src/SpdsMcdiCommands.cs`; MCP-инструменты `spds__mcdi.import`/`spds__mcdi.export` ([knowledge/mcp/README.md](../mcp/README.md)). Импорт требует `confirmDatabase=true` и только локальную/изолированную БД; экспорт не перезаписывает файл без `overwrite=true`; `.mcdi` в репозиторий не коммитить. C#-сборка и host-приёмка в nanoCAD 26 выполнены 30.12.2026 на копии БД: экспорт `.mcdi` 311 588 байт → импорт восстановил MCSUID, 10 документов, 1708 ресурсов и таблицы 2/2/21/21 → повторный экспорт 311 588 байт.

Рабочий объект читается из базы элементов СПДС и из контейнера `.mcdi`.

## Алгоритм создания нового объекта

1. Взять starter из [templates/mcs](templates/mcs/MCDI_PIDR_Object_Starter.object.mcs)
2. Заполнить `ActHeader` (Public/Protected)
3. `OnInitialization` с `UnknownVal` checks
4. `OnMakeParameters` — имя/тип
5. Добавить `OnConnect` для связей с соседями
6. Вынести графику в отдельный graphics block
7. Тест в Мастере объектов → экспорт `.mcdi`
8. Импорт через импорт MCDI или UI базы элементов

## Ссылки

- Habr: [Создание пользовательских примитивов MultiCAD .NET](https://habr.com/ru/companies/nanosoft/articles/184482/)
- Forum: [Обращение к объектам базы элементов](https://forum.nanocad.ru/t/spds-obrashhenie-k-obektam-bazy-elementov/1684)
