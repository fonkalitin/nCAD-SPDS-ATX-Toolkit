# Таблицы данных в БД элементов СПДС

> Навык: как устроены табличные данные объектов базы nanoCAD СПДС (PostgreSQL), не путать с `McTable` на листе.  
> Эталон разбора: каталог выноски материалов — каталог материалов элемента.  
> Чертёжные таблицы и FeedBack: [`02_TABLES_MARKERS_UI.md`](02_TABLES_MARKERS_UI.md).  
> Подключение кластера: умолчание установленного nanoCAD 26 — `localhost:5433`, база `nspds260`. Это параметры конкретной установки, не константы комплекта.

Дата фиксации схемы: 2026-10-20. Имя базы на другой машине сверять с установленным продуктом.

---

## 1. Что это и чем не является

Библиотека элементов СПДС (маркеры, формы, стандартные изделия) лежит в **PostgreSQL**, не в DWG. Файл `.mcdi` — импорт/экспорт той же библиотеки.

| Это | Не это |
|-----|--------|
| `Tables` / `TableColumns` / `TableRows` / `TableValues` элемента | `McTable` на листе (отчёт, спецификация) |
| Строка каталога (артикул, группа) | Слот уже вставленного маркера в DWG |
| `Documents.Text` = скрипт MCS | Геометрия исполнения (`ViewType = 131072`) |

---

## 2. Схема (`public`)

```text
Folders
  └─ Elements                         объект библиотеки
        ├─ Documents                  скрипт, форма, исполнения
        └─ Tables                     именованная таблица данных элемента
              ├─ TableColumns         колонки (SystemName + NameRID)
              ├─ TableRows            строки (TableID, порядковый Row)
              └─ TableValues          ячейка: String и/или Double
Resources                             локализация (Russian, …) по Element + ElementRID
```

Связи по целочисленным `Counter` (не по MCSUID):

| От | Поле | К |
|----|------|---|
| `Documents` | `Element` | `Elements.Counter` |
| `Tables` | `Element` | `Elements.Counter` |
| `TableColumns` | `TableID` | `Tables.Counter` |
| `TableRows` | `TableID` | `Tables.Counter` |
| `TableValues` | `ColumnID` | `TableColumns.Counter` |
| `TableValues` | `RowID` | `TableRows.Counter` |
| `Resources` | `Element` + `ElementRID` | подпись колонки (`TableColumns.NameRID`) или имя элемента |

Один элемент может иметь **несколько** `Tables` (`SystemName`: `Table0`, `Table1`, …). У выноски материалов таблица одна.

Колонки `Tables`: `Counter`, `Element`, `TableID` (номер внутри элемента, часто 0), `Type`, `SystemName`, `ReferenceUID`, `ReferenceID`.  
Колонки `TableColumns`: `Counter`, `TableID`, `SystemName`, `NameRID`.  
Колонки `TableRows`: `Counter`, `TableID`, `Row`.  
Колонки `TableValues`: `Counter`, `ColumnID`, `RowID`, `String`, `Double`.

Группы, типы, артикулы **не отдельные таблицы**. Если в UI редактора есть «группа», ищи колонку вроде `tableMaterialGroup` и группируй `TableValues.String`.

---

## 3. Документы рядом с таблицей

`Documents` того же `Element` — не строки каталога:

| SystemName / ViewType | Что внутри |
|-----------------------|------------|
| `Header`, ViewType 256 | MCS-скрипт: `ActHeader`, обработчики формы |
| `Marker`, ViewType 0 | определение маркера |
| `CustomForm`, Type 1 | форма; большой `Data` (bytea) бывает зашитой копией UI/справочника |
| ViewType 131072 | исполнение графики (текст скрипта отрисовки) |
| `DataStorage` | служебное |

Скрипт может быть жёстко завязан на N слотов формы (у выноски — Mat1…Mat5), хотя `Table0` содержит сотни строк. Лимит формы ≠ размер справочника.

---

## 4. Как читать (рецепт)

1. Найти элемент: `Elements.MCSUID` или `Resources.Russian` (имя). Не кэшировать `Counter`.
2. Список таблиц: `Tables` где `Element = Counter`.
3. Колонки: `TableColumns` + `Resources` по `NameRID` → русская подпись.
4. Строка каталога: все `TableValues` с одним `RowID`.
5. Поиск по артикулу: `TableValues.String` колонки с `SystemName`, содержащим `Code`.

Подключение (дефолт nanoCAD 26, не секрет сборки): хост `localhost`, порт `5433`, БД `nspds260`, роль `mclogin`. Клиент: `C:\Program Files\Nanosoft\nanoCAD x64 26.0\PGSQL\psql.exe`. Кодировка клиента — UTF8.

Параллельная правка psql и открытого редактора СПДС затирает скрипт: один канал за раз.

### Перенос строк таблиц

Строки `Tables` / `TableColumns` / `TableRows` / `TableValues` вместе с `Elements`, `Documents` и `Resources` переносятся JSON-снимками: `tools/spds_db/snapshot_export.py` (БД → снимок, только SELECT) и `tools/spds_db/snapshot_restore.py` (снимок → БД, новые Counter и переназначение TableID/ColumnID/RowID). Те же операции доступны в MCP: `spds__snapshot.export`, `spds__snapshot.restore`, `spds__snapshot.inspect`, `spds__snapshot.validate`, `spds__snapshot.catalog` — см. [knowledge/mcp/README.md](../mcp/README.md). Пример — [spds_db_templates](../../examples/svp/svp_length_autospec/spds_db_templates/README.md): у 3 из 16 шаблонов есть таблицы данных (6 таблиц, 16 колонок, 144 строки, 437 значений). Восстанавливать только в новую/изолированную БД или копией под новым MCSUID.

---

## 5. Как это ложится на CustomEntity

| В БД | На объекте чертежа |
|------|--------------------|
| Строка `TableRows` | один выбранный материал (слот) |
| Колонки `Table0` | поля слота: группа, тип, имя, код, ед., длина, признак |
| Число строк каталога | верхняя граница справочника, не число позиций на выноске |
| Слоты формы маркера (1…5) | у порта можно расширить (у `объект состава материалов` — 1…100) |

В объект пишется **снимок** выбранной строки (код + текст полей). Повторный lookup по коду обновляет снимок, пока кластер поднят. Копировать всю таблицу в DWG не нужно.

Пример разбора одной таблицы: каталог материалов элемента.
