# Карта комплекта

Заглавная страница продукта — [README.md](../README.md). Правила агента — [AGENTS.md](../AGENTS.md).

## С чего начать

1. [README.md](../README.md) — состав, слои CAD/СПДС/АТХ и рабочие сценарии.
2. [FIRST_START.md](../FIRST_START.md) — установка на новой машине. Требования к продукту — [NANOCAD_PREREQUISITES.md](../NANOCAD_PREREQUISITES.md).
3. Выбрать сценарий на заглавной странице.
4. Для задач АТХ/АК открыть [knowledge/atx/START_HERE.md](../knowledge/atx/START_HERE.md).
5. Перед утверждением о готовности функции сверить [CAPABILITIES.md](CAPABILITIES.md).

| Вопрос | Документ |
|---|---|
| По каким словам искать комплект | [README.md](../README.md#ключевые-слова) |
| Как установить и запустить стек | [FIRST_START.md](../FIRST_START.md) |
| Какие операции реализованы и чем подтверждены | [CAPABILITIES.md](CAPABILITIES.md) |
| Что известно о CAD, СПДС и АТХ | [knowledge/README.md](../knowledge/README.md) |
| Как выполнить задачу | [skills/README.md](../skills/README.md) |
| Как устроен комплект и как его сопровождать | [ARCHITECTURE.md](ARCHITECTURE.md), [AGENT_SYSTEM.md](AGENT_SYSTEM.md), [DATA_HYGIENE.md](DATA_HYGIENE.md) |

Матрица зрелости: `docs/CAPABILITIES.md`. Указатели `.cursor/skills/*/SKILL.md` ведут в `skills/` и отдельных процедур не содержат.

## Предметная база

| Слой | Вход |
|---|---|
| Обзор базы знаний | [knowledge/README.md](../knowledge/README.md) |
| CAD и MCP | [knowledge/mcp/README.md](../knowledge/mcp/README.md) |
| СПДС | [knowledge/spds/README.md](../knowledge/spds/README.md) |
| АТХ / КИПиА / схемы внешних | [knowledge/atx/START_HERE.md](../knowledge/atx/START_HERE.md) |
| Границы автоматизации АТХ | [knowledge/atx/COVERAGE.md](../knowledge/atx/COVERAGE.md) |
| Модель данных 7.3 | [knowledge/atx/model/ontology-7.3/README.md](../knowledge/atx/model/ontology-7.3/README.md); полнота — [чекпоинт](../knowledge/atx/docs/ATX_ONTOLOGY_7_3_CHECKPOINT.md) |
| Карта контракта данных | [DATA_CONTRACT.md](DATA_CONTRACT.md) |
| Реестр нормативных источников | [knowledge/atx/nmd/REGISTRY.md](../knowledge/atx/nmd/REGISTRY.md) |
| Каталог шаблонов АТХ | [knowledge/atx/templates/CATALOG.md](../knowledge/atx/templates/CATALOG.md) |
| Правила листа СВП | [knowledge/svp-sheet-rules.md](../knowledge/svp-sheet-rules.md) |

## Процедуры

Каталог: [skills/README.md](../skills/README.md).

Основные маршруты README:

- генерация схем внешних — [svp-wiring-scheme](../skills/svp-wiring-scheme/SKILL.md), [svp-from-source-data](../skills/svp-from-source-data/SKILL.md), [svp-cable-materials](../skills/svp-cable-materials/SKILL.md);
- проверка комплекта — [atx-rd-kit-review](../skills/atx-rd-kit-review/SKILL.md), [atx-semantic-review](../skills/atx-semantic-review/SKILL.md), [atx-review-audit](../skills/atx-review-audit/SKILL.md);
- данные и связи — [blocks-fields-markers](../skills/blocks-fields-markers/SKILL.md), [spds-native-links](../skills/spds-native-links/SKILL.md);
- исследование и стенд — [nanocad-live-stand](../skills/nanocad-live-stand/SKILL.md), база [knowledge/spds](../knowledge/spds/README.md).

Дополнительные процедуры каталога: эскиз, 3D и планы трасс. Учебные формулировки заданий: [examples/prompts/README.md](../examples/prompts/README.md).

## Архитектура и сопровождение

| Документ | Содержание |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | компоненты, процессы, порты и жизненный цикл |
| [AGENT_SYSTEM.md](AGENT_SYSTEM.md) | комплект как единая инженерная система |
| [DATA_HYGIENE.md](DATA_HYGIENE.md) | граница продукта и данных проекта |
| [PUBLIC_STATUS.md](PUBLIC_STATUS.md) | краткое состояние поставки |
| [PUBLIC_RELEASE.md](PUBLIC_RELEASE.md) | состав публичной поставки |
| [CAPABILITIES.md](CAPABILITIES.md) | матрица зрелости операций |
| [SPDS_TEMPLATE_MANIFEST.md](SPDS_TEMPLATE_MANIFEST.md) | контракт метаданных шаблона СПДС без бинарных файлов |
| [DATA_CONTRACT.md](DATA_CONTRACT.md) | карта существующей модели данных, идентичности и владельца количества |
| [NATIVE_HOST_MCP.md](NATIVE_HOST_MCP.md) | покрытие нативного API через MCP |
| [LICENSE_AUDIT.md](LICENSE_AUDIT.md) | инвентаризация лицензий |
| [../THIRD_PARTY.md](../THIRD_PARTY.md) | сторонние компоненты |
| [../LICENSE](../LICENSE) | лицензия собственного кода |
| [../PDF_DEPENDENCY.md](../PDF_DEPENDENCY.md) | условия разметки PDF |
| [../PUBLIC_CONTENTS.json](../PUBLIC_CONTENTS.json) | состав файлов поставки |
| [templates/LEARNING_RECORD.md](templates/LEARNING_RECORD.md) | шаблон записи опыта |
| [OPEN_TASKS.md](OPEN_TASKS.md) | открытые задачи с приёмкой |

[CAPABILITIES.md](CAPABILITIES.md) описывает зрелость операций. [PUBLIC_STATUS.md](PUBLIC_STATUS.md) описывает состав поставки. План открытых задач не заменяет матрицу операций.

## Куда идти по задаче

- Установка читается в `FIRST_START.md`.
- Зрелость читается в `docs/CAPABILITIES.md`.
- Предметный вопрос АТХ начинается с `knowledge/atx/START_HERE.md`.
- Процедура читается в `skills/<имя>/SKILL.md`.

## Ограничения

- Карта указывает путь к документу. Содержание читается в самом документе.
- Архитектура комплекта описана в [ARCHITECTURE.md](ARCHITECTURE.md).

## Связанные документы

- [README.md](../README.md)
- [FIRST_START.md](../FIRST_START.md)
- [CAPABILITIES.md](CAPABILITIES.md)
- [knowledge/README.md](../knowledge/README.md)
- [skills/README.md](../skills/README.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
