# McUMarker AutoCalc — синтаксис и правила маркера «Монтажные элементы и материалы v4»

> Словарь формул атрибутов `McUMarker` и устройство этого маркера.  
> Снято с открытой сетки атрибутов 2026-10-20 + сверка с `Table0` / формой.  
> Каталог SKU: каталог материалов элемента.  
> Как читать открытое окно: [`05_MARKER_AUTOCALC.md`](05_MARKER_AUTOCALC.md).  
> Сырые формулы `{ iff… }` в `McProperty.Value` обычно уже свёрнуты.  
> Поля маркера читаются через API и открытую сетку атрибутов.

---

## 0. Источники формул

| Источник | Что дал |
|----------|---------|
| Открытая сетка атрибутов | Сырые формулы видны в диалоге маркера. |
| **Скрины сетки** | Хвост после обрыва дампа (`MaterialQt5`…`String2`). В TSV `extra=screen`. |
| **PostgreSQL / `McProperty` / Deserialize** | Сырых формул нет. |
| **Парсер API** (`MarkerLogicReader`) | Только если формула ещё торчит в Value (обычно 3–4 слота). |

Итог: выемка из открытого диалога — рабочий канал реверса; полный рецепт в docs/23.

---

## 1. Синтаксис выражения

Формула атрибута — строка в фигурных скобках. Движок СПДС (MCS) считает её и при успехе подменяет `Value` результатом.

```
{ выражение }
```

### 1.1. Функции (встречены в этом маркере)

| Функция | Вид | Смысл |
|---------|-----|--------|
| `iff` | `iff( условие ; тогда ; иначе )` | Тернарный выбор. Разделитель аргументов — **`;`**, не запятая. |
| `ceil` | `ceil( число )` | Округление вверх (итоговое количество). |
| `string` | `string(x)` | Приведение к строке (встречается в альтернативных копиях шаблона). |

Вложенность обычная: `iff( … ; … ; iff( … ; … ; … ) )`.

### 1.2. Операторы

| Оператор | Смысл |
|----------|--------|
| `==` `!=` | Сравнение (число или строка). |
| `&&` | Логическое И. |
| `/` `*` | Арифметика (длина трассы, количество). |
| пустое условие / `0` / `""` | В `iff` ложь. Ненулевое число / непустая строка — истина (как в MCS). |

### 1.3. Ссылки на поля

- Имя поля без кавычек = текущее значение другого атрибута того же маркера: `Material1`, `saveMat`, `tableMaterialCode`.
- Подстановка в строку: `{MaterialPos1AndSep}{MaterialPos2AndSep}` — конкатенация.
- **Самоссылка в ложной ветке** — не баг, а защёлка:

```
{ iff( saveMat == 3 ; tableCableTrayEnablerMat; CableTrayEnablerMat3) }
```

Пока `saveMat ≠ 3`, поле читает само себя → формула **не сворачивается**, в Value остаётся исходный текст. Когда `saveMat == 3`, подставляется `table…`, формула сворачивается в каталожное значение.

### 1.4. Когда формула «исчезает» с экземпляра

| Состояние | Что в `McProperty.Value` |
|-----------|---------------------------|
| Условие никогда не выполнялось / самоссылка | сырой `{ iff(...) }` |
| Условие сработало, расчёт успешен | результат (`9`, `шт.`, артикул…) |
| Сетка атрибутов открыта | в буфере диалога видны **оба**: текущее Value и текст формулы |

Отсюда кажущееся отличие слотов: на чертеже `CableTrayEnablerMat1=1`, а `Mat3` всё ещё формула — потому что `saveMat=1`, слот 3 не защёлкивался.

### 1.5. Известные опечатки шаблона (байт-в-байт)

Их надо учитывать при портировании, не «исправлять молча» при чтении:

| Поле | Что в буфере | Как выглядит на экране |
|------|--------------|-------------------------|
| `MatStepCalculateN` | `{ iff ( MatLenghtAndStepN==1  )1; 0  }` — `)` вместо `;` после условия | часто читается как `; 1; 0` |
| `MaterialQt2` / `MaterialQt3` | в ветке `CalculateMat==3` множитель `MaterialQt1_Place`, не свой | копипаст шаблона |
| описание `MaterialQt2` | `Вычисление кол-ва мат. 2[` | обрезанная `]` |

Смысл режимов ниже описан **по задумке** (как на скрине / соседних слотах), с пометкой где байты кривые.

---

## 2. Типы атрибутов (по Description)

| Префикс Description | Роль |
|---------------------|------|
| `AutoCalcAttrib […]` | Вычисляемое / формульное поле. Именно здесь живут `{ iff… }`. |
| `CustomFormAttrib […]` | Пишет **кастомная форма** (`mcFormName=Main`), не чистый AutoCalc. Пример: `saveMat` — номер слота, в который форма кладёт выбор из БД. |
| `* …` | Пользовательский/служебный ввод формы: трасса, шаг, «в сечении», флаги UI. |
| без префикса | Метаданные маркера (`MarkerType`) или кэш строки каталога (`tableMaterialName`). |

`mcFormName = Main` → грузится `CustomForm` элемента. Форма заполняет `table*` и дёргает `saveMat`. Тела `OnEditMat` / `OnSaveMat` в `Documents.Header` — MCS-скрипт UI (диалоги, кнопки), **не** эти `iff`. Количество и защёлки — атрибутные формулы.

---

## 3. Паттерны формул (словарь правил)

### P1. Catalog-latch (защёлка каталога)

```
{ iff( saveMat == N ; tableX; SlotN) }
```

| Часть | Смысл |
|-------|--------|
| `saveMat` | Какой слот 1…5 сейчас пишет форма из БД |
| `tableX` | Staging: последняя выбранная строка `Table0` |
| `SlotN` | Постоянное хранилище слота N |

Семейства N=1…5:

| Slot | table-источник |
|------|----------------|
| `MaterialPosN` | `tableMaterialGroupID` |
| `MaterialN` | `tableMaterialName` |
| `MaterialUnitN` | `tableMaterialUnit` |
| `codeMatN` | `tableMaterialCode` |
| `typeMatN` | `tableMaterialType` |
| `groupMatN` | `tableMaterialGroup` |
| `CableTrayEnablerMatN` | `tableCableTrayEnablerMat` |

Правило: один выбор в форме → `saveMat=N` → все защёлки слота N одновременно копируют `table*`. Остальные слоты не трогаются.

### P2. Qty-mode (режим расчёта количества)

`CalculateMatN` выбирает режим 1 / 2 / 3:

```
{ iff( CableTrayEnablerMatN == 1; 3;
     iff( MatStepCalculateN != 1; 2;
          MatStepCalculateN == 1; 1; 0 ) ) }
```

| Режим | Когда | Смысл |
|-------|--------|--------|
| **3** | `CableTrayEnablerMatN == 1` (прямой лоток) | трасса / длина сегмента × «в сечении» |
| **2** | не лоток и не «по шагу» | взять «в сечении» как есть |
| **1** | `MatLenghtAndStepN == 1` (шаг крепления) | трасса / шаг × «в сечении» |
| **0** | иначе | запасной / не считать |

`MatStepCalculateN` задумано как:

```
{ iff( MatLenghtAndStepN == 1 ; 1 ; 0 ) }
```

### P3. Qty-ceil (итоговое количество)

```
{ ceil( iff( CalculateMatN == 1; (TraceTotalQt / MountStep) * MaterialQtN_Place;
        iff( CalculateMatN == 2; MaterialQtN_Place;
        iff( CalculateMatN == 3; (TraceTotalQt / TraceSegmentLenght) * MaterialQtN_Place;
             MaterialQtN_Place ) ) ) ) }
```

| Поле | Роль |
|------|------|
| `TraceTotalQt` | Длина трассы / объём («\* Трасса») |
| `MountStep` | Шаг крепления |
| `TraceSegmentLenght` | ← `{tableTraceSegmentLenght}` длина лотка из каталога |
| `MaterialQtN_Place` | «в сечении» (часто ввод; у слота 1 ещё `iff(qByLines; extLines; …)`) |

Эталон с чертежа: трасса `1`, длина лотка `3`, в сечении `27`, режим `3` → `ceil(1/3*27) = 9`.

### P4. Display-switch (внешний вид выноски)

```
{ iff( MarkerTypeSelector == 1 && String2 == ""; MaterialPos1Prefix;
  iff( MarkerTypeSelector == 2 && String2 == ""; "Позиционный маркер без выноски";
  iff( String2 != ""; "Текст по второй строке"))) }
```

| `MarkerTypeSelector` | `String2` | Вид |
|----------------------|----------|-----|
| 1 | пусто | префикс позиции ( circul / полка ) |
| 2 | пусто | позиционный без выноски |
| любое | непусто | вторая строка под чертой |

### P5. Concat (склейка позиции)

```
{MaterialPos1AndSep}{MaterialPos2AndSep}…{MaterialPos5AndSep}  → PosNum
```

Полка: префикс `MaterialPosNPrefix` + точка + `MaterialPosN` → на эталоне `2` + `1` → `2.1` в `MaterialPos1AndSep` / `MatPos1`.

### P6. Text-under-line (вторая строка)

```
{ iff( showMatName && showMatQ ; matQtAndMatName;
  iff( showMatQ ; matQt;
  iff( showMatName ; Material1 ; String2))) }
```

Заготовки:

- `matQt` = `{MaterialQt1} {MaterialUnit1}`
- `matQtAndMatName` = `{matQt} {Material1}`

При `showMatName=0` и `showMatQ=0` формула падает в самоссылку `String2` → на выноске пусто.

---

## 4. Устройство маркера целиком

Маркер — не «один объект с формулами», а **три слоя + форма**:

```
┌─────────────────────────────────────────────────────────────┐
│  CustomForm Main (окно редактирования)                      │
│  · выбор строки Table0 → пишет table*                       │
│  · saveMat = номер слота 1…5                                │
│  · ввод TraceTotalQt, MountStep, MaterialQtN_Place          │
│  · флаги editMat, showMatName, showMatQ, qByLines…          │
└───────────────────────────┬─────────────────────────────────┘
                            │ saveMat + table*
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  AutoCalc атрибуты (формулы)                                │
│  P1 latch → MaterialN / codeMatN / CableTrayEnablerMatN     │
│  P2/P3    → CalculateMatN → MaterialQtN                     │
│  P4/P5/P6 → PosNum / mcImplementation / String2             │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Графика маркера (исполнения из БД)                         │
│  полка с номером 2.1, опционально вторая строка             │
└─────────────────────────────────────────────────────────────┘

Каталог: PostgreSQL Table0 элемента текущей базы. MCSUID примера относится к одной поставке и не является константой API.
Header:  MCS UI OnEdit/OnSave — кнопки/диалоги, не iff количества
```

### 4.1. Поток данных при выборе материала из БД

1. В форме нажимается «База» для слота N.
2. Форма кладёт строку `Table0` в `tableMaterialName`, `tableMaterialCode`, …, `tableCableTrayEnablerMat`, `tableTraceSegmentLenght`.
3. Форма ставит `saveMat = N`.
4. Все latch-поля слота N пересчитываются и **сворачиваются** в значения.
5. `saveMat` может остаться `N` или сброситься формой; для незатронутых слотов формулы с самоссылкой остаются текстом.

### 4.2. Поток количества (эталон лотка)

```
tableCableTrayEnablerMat=1 ──latch──► CableTrayEnablerMat1=1
                                              │
                                              ▼
                                      CalculateMat1 = 3
                                              │
TraceTotalQt=1, TraceSegmentLenght=3,         │
MaterialQt1_Place=27 ─────────────────────────┤
                                              ▼
                              MaterialQt1 = ceil(1/3*27) = 9
```

### 4.3. Пять слотов — лимит формы, не каталога

`Header` / CustomForm / формулы зашиты на **Mat1…Mat5**. `Table0` — 453 строки. Наша `объект состава материалов` разжимает слоты до 1…100, а формулы количества пока не перенесены в C# (см. docs/19 §4).

### 4.4. Что читать с экземпляра vs с шаблона

| Нужно | Где |
|-------|-----|
| Текущие артикулы, qty, позиция `2.1` | `McProperty` экземпляра / HTTP `getMarkerLogic` |
| Полный текст всех `{ iff… }` | открытая сетка атрибутов (память диалога) или скрин; в БД plaintext нет |
| Строка каталога | `table*` на экземпляре **или** `Table0` по коду |
| Логика кнопок формы | `Documents.Header` (MCS), не AutoCalc |

---

## 5. Карта полей (кратко)

| Группа | Поля | Паттерн |
|--------|------|---------|
| Мета | `MarkerType`, `mcFormName`, `mcDefLayer`, `MarkerTypeSelector` | литерал / UI |
| Триггер БД | `saveMat` | CustomForm |
| Staging каталога | `tableMaterial*` , `tableTraceSegmentLenght`, `tableCableTrayEnablerMat` | кэш строки Table0 |
| Слот материала | `MaterialN`, `MaterialPosN`, `MaterialUnitN`, `codeMatN`, `typeMatN`, `groupMatN` | P1 |
| Позиция на полке | `MaterialPosNPrefix`, `MaterialPosNAndSep`, `MatPosN`, `PosNum` | P5 + литерал |
| Вид | `mcImplementation`, `String2`, `matQt`, `matQtAndMatName`, `showMat*` | P4, P6 |
| Кол-во | `MatLenghtAndStepN`, `MatStepCalculateN`, `CalculateMatN`, `MaterialQtN_Place`, `MaterialQtN`, `TraceTotalQt`, `MountStep`, `TraceSegmentLenght`, `CableTrayEnablerMatN` | P2, P3 |
| Форма | `editMatN`, `mcShowFormOnInsert`, `expertMode`, `qByLines`, `extLines`, `catUrl1`, `H_otm` | UI / ввод |

Полный набор формул снимается с открытой сетки атрибутов и сверяется с `Table0`.

---

## 6. Правила для порта в C# (АТХ)

1. **Не хранить `iff` как строки** — выразить паттерны P1–P6 методами.
2. Каталог — ссылка на `Table0` по коду, не пять жёстких полей.
3. Количество: три режима из `CalculateMat` + `ceil`; эталон `1/3*27→9` — тест.
4. Защёлка = «применить выбранную строку каталога к слоту N», без самоссылочных формул.
5. Вторая строка выноски — явные флаги `showMatName` / `showMatQ`, не самоссылка `String2`.
6. Опечатки шаблона (`MaterialQt2/3` → `Place1`, битый `MatStepCalculate`) при порте **не копировать**.
