# КИП-ОЛ v2 — донор UI + SelectInCache (и фикс зацикливания)

| | |
|--|--|
| Имя | **КИП-ОЛ v2** |
| MCSUID | `6265648151194551093` (`0x56F40DCBF388C335`) |
| Element | `30744` |
| Форма | `ShowForm("form")` + `kipConnectForm` / `processDataForm` |
| Каталог | `Tables.KIPdataTable` (78 cols, 767 rows); пустой `Table1` |
| Header | ~48 KB MCS после фикса |

---

## 1. Зачем нам этот объект

Донор **стиля и механик UI** для будущей выноски материалов (не копировать домен КИП 1:1):

1. **Каталог через `SelectInCache` + колонки `table_*`** — выборка строк шаблона/значений из объектной таблицы.
2. **До 25 пар полей** (`par_edBox[i]` / `val_comBox[i]` / `header[i]`) с **`Visible` + перекладкой Top/Bottom** — не «5 слотов навсегда», а пул слотов и показ по необходимости.
3. Группировка секций заголовками + `reDrawGUI` (схлопывание пустых зон).

Для выноски материалов тот же приём: пул N строк «материал», кнопка **+Материал** → `Visible=1` следующей свободной; пустые скрыты (`hideEmptyRows`-паттерн).

---

## 2. Паттерн show/hide (брать)

```
hideEmptyRows:
  for i in 1..25:
    if par_edBox[i] empty → Visible=0 на label+value
    else Visible=1
    header[i] Visible по непустому тексту

reSetGUI / reDrawGUI:
  выставить Top/Bottom относительно видимых соседей
  подогнать GroupBox.Bottom
```

Правила для продукта выноски:

- Заранее завести в форме **пул** (например 12–20) строк материала, не 5.
- По умолчанию видны 1 (или 0) строк; `+Материал` включает следующую.
- Не плодить Mat1…Mat5 как модель данных — UI-слоты ≠ Line-объекты (см. design/01 B2). Либо слот пишет в Line через create/merge.

---

## 3. SelectInCache — как устроено (брать осторожно)

Типичный вызов:

```
SelectInCache(0, "kFirst",
  "table_kipType", "=", func_kip,
  "table_kipTemplate", "=", kipTemplate);
```

- Фильтр по колонкам объектной `KIPdataTable`.
- Staging-поля `table_*` наполняются выбранной строкой.
- Списки значений: `loadList` шагает `table_index`, читает `table_val[i]` до сенсора `"!"`.

Сенсор `"!"` в данных есть (13 строк по типам), но **индекс сенсора** (102…108) лежит в том же диапазоне, что и шаблоны — цикл «пока != !» без потолка опасен при miss.

**Не путать** с маркером v4 TableEdit host-filter (`saveMat` AutoCalc) — другой механизм.

---

## 4. Баг зацикливания (исправлено 2026-12-04)

| Место | Было | Стало |
|-------|------|-------|
| `loadDataToTempList` | `while(table_kipTemplate != "!")` без cap; при miss/stale — hang | `while(ii <= 130)` + `break` на `"!"` или `""` |
| `selectParams` | `while(table_par[n] != table_par[i]) i++` без границы | `i <= 25`; skip пустой `table_par[n]` |
| `loadDataToList1…25` | `while(table_val[i] != "!")` без cap | `&& ii < 80` |

**Запрет при заимствовании:** не копировать unbounded `while` вокруг `SelectInCache`. Всегда: max итераций + явный break на sentinel/empty.

---

## 5. Что не тащить в выноску

- 25× однотипных `loadDataToListN` как единственный стиль — в новом коде предпочесть одну функцию с индексом, если MCS позволяет (у них уже `loadDataToList[n]()`).
- Доменные поля ОЛ / ASU / EditLock — только как UX-референс экрана.
- Пустой `Table1` рядом с `KIPdataTable` — не образец.

---

## 6. Связь с выноской материалов

| Идея КИП-ОЛ | Применение CornerMatLine |
|-------------|---------------------------|
| **Insert jig `NSelect=1`+`OnConnect(NoVectorSelect)`+`NPart=2`** | **проверено на стенде приёмка** — design/06 · skill `spds-native-insert-leader` |
| `OnSelectParam` → `x`/`y` | → `LeadX`/`LeadY` (те же оси, что knee grip) |
| Visible pool строк | `+Материал` / скрыть пустые (ещё не product) |
| SelectInCache каталог | опционально; либо TableEdit_0 + Table0 (маркер) без radio-слота |
| setHeaders / template | шаблон состава не нужен; merge SKU в объекте |
| GroupBox высота | подстраивать под видимые строки |

Playbook маркера: design/04 · целевая модель: design/01 · insert: design/06 · anti-1:1 маркер: design/03.
