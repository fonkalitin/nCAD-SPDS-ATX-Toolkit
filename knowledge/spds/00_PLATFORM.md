# Платформа nanoCAD СПДС

Единый вход в общие сведения о nanoCAD и СПДС. Предметные задачи АТХ начинаются с [knowledge/atx/START_HERE.md](../atx/START_HERE.md).

## Слои

| Слой | Назначение |
|---|---|
| nanoCAD Platform | DWG-совместимая САПР |
| СПДС | база элементов, параметрические объекты, таблицы, маркеры, форматы |
| MultiCAD .NET | команды, объекты СПДС, маркеры, таблицы |
| HostMgd | документы, редактор, команды оболочки |
| MCS_SCRIPT | логика параметров и графики в контейнере `.mcdi` |
| PostgreSQL | каталог элементов СПДС |

Кастомные объекты используют `Multicad.Runtime`. `Teigha.Runtime` применяется для `CommandMethod` и `IExtensionApplication`. Смешение этих пространств имён на кастомном `McCustomNativeBase` ломает объекты.

## Карта документов

| Тема | Документ |
|---|---|
| Обзор API | [27](27_PLATFORM_API.md) |
| Плагин MultiCAD .NET | [28](28_MULTICAD_NET_PLUGIN.md) |
| MCDI и MCS_SCRIPT | [01](01_MCDI_OBJECTS.md) |
| Таблицы и маркеры | [02](02_TABLES_MARKERS_UI.md) |
| Форматы, ParamObj, группы | [03](03_ENTITIES_FORMATS_GROUPS.md) |
| Операции с объектами чертежа | [29](29_DRAWING_OBJECTS.md) |
| База элементов | [04](04_ELEMENT_DB_TABLES.md) |
| AutoCalc маркера | [05](05_MARKER_AUTOCALC.md) |
| Формулы `McTable` | [06](06_MCTABLE_FORMULAS_GROUPING.md) |
| Нативные формы | [07](07_NATIVE_FORMS.md), [31](31_NATIVE_FORMS_PLAYBOOK.md) |
| Редактор объекта | [32](32_OBJECT_EDITOR.md) |
| CustomEntity | [30](30_CUSTOMENTITY.md) |
| Шаблоны C# и MCS | [templates](templates/README.md) |

Нативный комплект АТХ — выноска с полкой и угловая спецификация — описан документами [08](08_CALLOUT_SHELF.md)–[26](26_PAIR_ACCEPTANCE.md).
