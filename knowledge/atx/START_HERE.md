# Единый вход агента: АТХ / АК / КИПиА / АСУТП / ПАЗ

До чтения и генерации применять [гигиену данных](../../docs/DATA_HYGIENE.md). Результаты писать в `runtime/`. В продукт входят только проверенные обобщения и учебные примеры.

Общий принцип — [единый комплект агента](../../docs/AGENT_SYSTEM.md). После задачи оставить [запись опыта](../../docs/templates/LEARNING_RECORD.md).

На новой машине сначала [FIRST_START.md](../../FIRST_START.md). MCP: `http://127.0.0.1:8765/mcp`, каталог — [knowledge/mcp/README.md](../mcp/README.md).

## 1. Прочитать перед работой

1. [AGENTS.md](../../AGENTS.md) и [каталог навыков](../../skills/README.md).
2. [Онтологию АТХ 7.3](model/ontology-7.3/README.md) и [соответствие источников](docs/ATX_MODEL_SOURCE_CROSSWALK.md).
3. [Экспертную базу](expert-kb/README.md), [карту знаний](expert-kb/knowledge-map.json) и [схему записей](expert-kb/kb.schema.json).

Экспертная база — черновик. Записи `expert_review` и темы `planned` не являются утверждёнными правилами автоматической приёмки. Генерация СВП опирается на правила `205` и `210`.

## 2. Выбрать маршрут

| Задача | Маршрут |
|---|---|
| Проверить комплект АТХ/АК | [экспертиза комплекта](../../skills/atx-rd-kit-review/SKILL.md) → [предметная сверка](../../skills/atx-semantic-review/SKILL.md) → [аудит](../../skills/atx-review-audit/SKILL.md) → [инструменты](../../tools/atx_review/README.md) → [чеклист](checklists/atx-rd-expanded.json) |
| Сгенерировать схемы внешних | [svp-wiring-scheme](../../skills/svp-wiring-scheme/SKILL.md) и [материалы перечня](../../skills/svp-cable-materials/SKILL.md) |
| Сгенерировать из задания КИП | фраза `СВП из исходных данных` → [промпт](PROMPT_SVP_FROM_SOURCE.md) → [навык](../../skills/svp-from-source-data/SKILL.md) |
| Форматы листов | [213](docs/213_ATX_SHEET_FORMATS.md): схемы A2, опросные листы и обычные документы A4 |
| Блоки, поля, маркеры | [blocks-fields-markers](../../skills/blocks-fields-markers/SKILL.md) |
| Нативные связи СПДС | [spds-native-links](../../skills/spds-native-links/SKILL.md) |
| Живой чертёж | [nanocad-live-stand](../../skills/nanocad-live-stand/SKILL.md) |

Учебные листы: [examples/svp](../../examples/svp/README.md). Учебная проверка: [examples/atx-review/svp-sheets](../../examples/atx-review/svp-sheets/README.md).

## 3. Инженерный контроль

Для каждой цепи: функция → прибор → питание и сигнал → барьер → канал системы → клеммы → жилы и кабель → коробка → экраны, FE/PE → спецификация и ОЛ.

Нет данных — `not_evaluated`, не `pass`. Паспортные выводы, барьеры, Ex и номера клемм конкретной модели не выдумывать.

## 4. Результат

Сохранить охват, доказательства, статусы `pass / fail / needs_review / not_evaluated / not_applicable`, открытые вопросы и созданные файлы. Для комплекта — цветной отчёт и компактная СУЗ с полной формулировкой замечания.

Стабильная инструкция: **«Начни с `knowledge/atx/START_HERE.md`, выбери маршрут по задаче и выполни его с доказательствами».**
