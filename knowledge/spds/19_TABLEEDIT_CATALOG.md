# Каталог TableEdit на Table0 объекта

Эталон: каталог материалов из девяти колонок и 453 строк на изолированном клоне.

## Модель данных

| Table | Key columns | Role |
|---|---|---|
| `Tables` | `Counter`, `Element`, `TableID`, `Type`, `SystemName='Table0'` | table definition |
| `TableColumns` | `Counter`, `TableID`, `Type`, `NameRID`, `SystemName` | columns; `SystemName` = staging param name |
| `TableRows` | `Counter`, `TableID`, `Row` | rows; `Row` is an order field, **not** the display order |
| `TableValues` | `Counter`, `ColumnID`, `RowID`, `Double`, `String` | cell values; `RowID` → `TableRows.Counter` |

Observed ATX: `TableID=13689`, 9 columns `tableMaterialVendor/Group/Type/Name/Code/Unit/…`,
`Type=3` (list/string), `NameRID` → `Resources` captions, `TableRows.Row` 0…468 with gaps.

The host form `TableEdit_0` binds the columns by `SystemName`; when the user picks a row,
the values are written into the object params with the same names (`tableMaterial*`).

## Порядок показа и строка по умолчанию

- The table opens on the **first row**, which follows **`TableRows.Counter`** (lowest first).
- Shifting `Row` alone does **not** change the first visible row (verified: placeholder
  Row=0 with a larger Counter still lost to the min-Counter row).
- The row order is table data, shared by all instances of the element — this is the
  per-element default, not a per-object state.
- The form editor cannot change the current table selection; runtime selections are not
  written back to the form blob (md5 unchanged after selections).

### Make `<ПУСТО>` the default (placeholder-first recipe)

```sql
-- <first> = TableRows.Counter of the current first row
-- <placeholder> = row whose vendor is '<ПУСТО>' and other cells are empty
BEGIN;
UPDATE "TableValues" SET "RowID" =
  CASE WHEN "RowID"=<first> THEN <placeholder>
       WHEN "RowID"=<placeholder> THEN <first> END
WHERE "RowID" IN (<first>, <placeholder>);

UPDATE "TableRows" SET "Row" =
  CASE WHEN "Counter"=<first> THEN 1
       WHEN "Counter"=<placeholder> THEN 0 END
WHERE "Counter" IN (<first>, <placeholder>);
COMMIT;
```

Swapping values keeps `Counter` keys and references intact (no FK break), moves the old
first row to the placeholder's Counter, and makes both orders agree. Backup `TableRows`
and `TableValues` to CSV first. Bounce the DB after the change.

## Каскадный фильтр

The control is a cascade: vendor → group → type → name → code. Each column is a list
filtered by the previous one. Column variables (`tableMaterial*`) are **outputs** of the
selection, not filter inputs: writing them (including the literal `<ПУСТО>`) does not move
the UI. `SelectInCache` is the only code-level query.

## `SelectInCache`

```text
SelectInCache(0, "kFirst", "tableMaterialVendor", "=", "<value>", "tableMaterialCode", "=", "...");
```

- arguments: table index (0 = Table0), mode `"kFirst"`, then `column, operator, value` pairs;
- columns are `TableColumns.SystemName` (`tableMaterial*`);
- the matched row is laid out into the staging params (`table_*`);
- **it also affects the visible TableEdit**: in ATX a call whose condition did not match
  collapsed the table to one row (the first row), which looked like a broken filter;
- `kFirst` picks the first match; a miss leaves the first row selected;
- do not use it as a "reset the table to empty" tool. For an empty default, reorder the
  rows (recipe above), not `SelectInCache`.

## Вычисляемые поля показа

The visible name/code/group of a slot are **computed `_VALUE` resources**, not plain bindings:

```text
3580F429_MATBOX1_VALUE = { iff( saveMat == 1 ; tableMaterialName; Material1 ) }
3580F429_CODEBOX1_VALUE = { iff( saveMat == 1 ; tableMaterialCode; codeMat1 ) }
3580F429_GROUPBOX_1_VALUE = { iff( saveMat == 1 ; tableMaterialGroup; groupMat1 ) }
```

- slot N shows the live table row only while `saveMat == N`; otherwise its stored `MaterialN`;
- **never** assign `.Field` on such a control — it overrides/blanks the computed value
  (this produced "Material1 is filled but the field is empty", приёмка);
- `saveMat = N` is the trigger for re-evaluation; reset `saveMat = 0` after Apply so the
  next open does not read an already cleared `tableMaterial*`.

## `-0,12345` = `UnknownVal`

A param added to the Header after an instance was created stays `UnknownVal`
(`OnInitialization` is guarded by `if(initialized == UnknownVal)` and does not re-run).
Normalize idempotently on every dialog open:

```text
if(Material1 == UnknownVal) { Material1=""; };
if(tableMaterialName == UnknownVal) { tableMaterialName=""; };
if(saveMat == UnknownVal) { saveMat=0; };
```

This also clears expert static fields bound to `tableMaterial*`.

## Чтение значений

`/api/getObject` and `/api/getProperties` return `ObjectProperties/Name` (the entity name),
not the object's param. Use `/api/getParams` for params.

## Проверка

1. Table has `TableColumns.SystemName` == staging param names.
2. The placeholder row has empty cells and the **lowest `Counter`** (after the swap).
3. `Row=0` aligned with it.
4. Bounce after the DB change.
5. Form opens on `<ПУСТО>`, other columns empty.
6. Selection writes `tableMaterial*`; `>>` copies them into a slot.
7. `saveMat`/computed fields behave as above; no `.Field` on computed controls.
