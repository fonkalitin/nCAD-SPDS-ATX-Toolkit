# Перенумерация десяти слотов материала

На nanoCAD 26 подтверждены чтение десяти слотов и агрегация плоских строк состава. Нативная форма инженера и отчёт `ReportSource` из базы принимаются отдельно.

## Уровни доказательства

- Группировка строк отчёта задаётся правилами «Группировка и объединение». `Summ` складывает непустые ячейки и сам группировку не создаёт. Изложение: [06](06_MCTABLE_FORMULAS_GROUPING.md).
- Логические тесты проверяют сумму дублей, независимые группы и единицы, запасное имя при пустом коде, плотные индексы после удаления, десять индексов и видимый десятый индекс `1O`.
- Автоматическая нативная группировка и сумма `McTable` для десятислотового эталона не приняты. Успешная перенумерация слотов это не доказывает.

## Slot contract

For `ATX CornerMatLine`, inspect all ten slots. A material slot is occupied when
either `codeMatN` or `MaterialN` is nonempty. Use root `Prefix`; use `groupMatN`
for the material group. Quantity and unit come from `MaterialQtN` and
`MaterialUnitN`.

The tested aggregate key is:

```text
normalized(Prefix) | normalized(groupMatN) | normalized(codeMatN or MaterialN) | normalized(Unit)
```

When `codeMatN` exists, it is the SKU identity; use `MaterialN` only as fallback.
Sum `MaterialQtN` for duplicate keys. Keep the same SKU in a different group or
unit as a separate aggregate. Display labels are selected deterministically,
independent of source enumeration order.

Dense positions are assigned in lexical material-key order within
`(Prefix, groupMatN)`. Store the numeric value in `MaterialPosN`; store the
visible `Prefix.Index` value in `MatPosN`. The tenth visible position is
`Prefix.1O`, matching the callout convention.

## Safe NC26 host test

Run only against the dedicated fixture and an isolated output DWG:

```powershell
pwsh -NoProfile -File tools/tests/Test-NC26Fix40Host.ps1
```

The script copies `nc26-10slot-renumber-before-delete-2026-12-08.dwg`, opens the
copy through the developer HTTP API, fills the six empty slots in the test copy,
checks all ten slots in dry-run and apply, deletes the two duplicate test
objects, reruns fix40, verifies compaction and the rebuilt report, saves the copy
and writes a JSON snapshot.
Port `8737` is the tested fix40 alias. Port `8734` can be a different loaded
assembly; always confirm the expected endpoint before accepting a test.

Never run the deletion path on a production drawing. The fixture's handles are
specific to the checked-in source DWG.

## McTable grouping boundary

Do not treat `CornerSpecLogic.Aggregate` or `summ(Object.MaterialQtN)` as proof
that the native report displays one row per SKU. The fixture's current native
report still emits per-slot ReportData. Configure and verify native grouping in
the supported SPDS table workflow; the inspected managed `McTable.Regroup`
methods ungroup cell ranges and do not expose report grouping rules. Do not
change template 2591 or the `nspds240` database while closing this gate.

## Flat-Line B2 workflow (NC26 fix43, приёмка)

On an isolated DWG, the repeatable host test created five native flat Lines:
same `(Scope, Prefix, Group, SKU, Unit)` duplicates summed 3+5 m into one 8 m
row; identical SKU values in another group or Scope remained separate. Dense
positions and shelf text were checked through the native geometry API. Starting
the opt-in `specWatch` refreshed native McTable totals on Qty edits 2→4→2
without a direct `specBuild` call. Deleting the duplicate key compacted the
remaining position and shelf label 1.2→1.1; the table then rebuilt to three
rows. The isolated drawing was saved.

Replay against NC26 fix43:

```powershell
pwsh -NoProfile -File tools/tests/Test-NC26FlatLineRenumberHost.ps1 `
  -ApiBase 'http://127.0.0.1:8776/api' `
  -ExpectedRuntimePattern 'PRPR_APISTART_NC' `
```

This verifies tooling-assisted workflow, not material entry from the native
callout form, automatic watcher ownership, close/reopen persistence or native
database-backed ReportSource grouping.

## Save / fresh-document reload gate (NC26 приёмка)

Never accept a save-only test as persistence of B2 numbering. On NC26/fix43,
the isolated workflow saved and opened a byte-for-byte DWG copy as a new
document. Material fields, the materialized McTable rows/quantities,
`MatPos=1.1`, and shelf text `1.1` survived, but every native public `Index`
reloaded as `0`. A narrower direct `paramSet Index=1` → `SaveAs` → fresh-copy

Until the durable index field is identified and host-tested, report the
save/reload gate as **FAIL** and do not claim deterministic numbering across
DWG reload. The acceptance script now asserts this gate in
проверка перенумерации на стенде.

Session 181 also host-tested a parser placed in MCS `OnInitialization`: after a
fresh DWG load it did not run, and `Index` stayed 0. Treat `OnInitialization`
as a first-run hook, not a document-reopen callback. Candidate B stores the
number in a separate hidden Public `StableIndex` and is pending host acceptance
Candidate B host testing found that NC26 restores transient `Index` as 1 in the
reopened clone, so a mirror that trusts Index overwrites all StableIndex values
with 1. Candidate B2 now treats StableIndex as authoritative; it is pending a
fresh NC26 restart and repeat host test in приёмка.
