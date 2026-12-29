# Вставка выноски с резиновой линией

При вставке объекта «АТХ Материал полки» после указания острия курсор тянет ножку и полку. Копирование одного `OnSelectParam` или установка `NoVectorSelect` только в `BeforeConnect` резину не запускает.

Операционная процедура: [17](17_INSERT_LEADER_SKILL.md).

## Контракт

| Слой | Правило |
|---|---|
| `ActHeader` | `NSelect=1`, `NPart=2`, `OnDlgBeforeSelectParam=0`, `ShowWhenSelPnt=1` |
| `BeforeConnect` | `dynamic_selection=TRUE`, `LeadX=LeadY=0` |
| `OnConnect` | `NoVectorSelect=1`, `Handled=OBJ_HANDLED` |
| `OnSelectParam` | `rXcoord→LeadX`, `rYcoord→LeadY`; `rPart==1` → `BreakAll` |
| графика и grips | те же локальные оси, что при вставке |

`NoVectorSelect` задаётся внутри `OnConnect`.

## Ограничения

- MainForm во время перетаскивания не открывается.
- Привязка к чужому объекту КИП для этой выноски не требуется.
- Grip колена после вставки использует те же `LeadX`/`LeadY` и не является вставкой.

SQL со скриптом Header пишется без преобразования концов строк Windows. Последовательность `\r\r\n` в тексте MCS останавливает вставку.
