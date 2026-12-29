# Навигатор комплекта

Назначение: назначить единственный канон для установки, зрелости, предметной базы, процедур и сопровождения. Заглавная страница продукта — [README.md](../README.md).

## Канон

Назначение раздела: закрепить один документ на каждый класс вопросов.

| Вопрос | Канон | Назначение канона |
|---|---|---|
| Как установить и запустить стек | [FIRST_START.md](../FIRST_START.md) | установка на новой машине |
| Какие операции реализованы и чем подтверждены | [CAPABILITIES.md](CAPABILITIES.md) | зрелость: реализация, offline, native, документация |
| Что известно о CAD, СПДС и АТХ | [knowledge/README.md](../knowledge/README.md) | предметная база |
| Как выполнить задачу | [skills/README.md](../skills/README.md) | процедуры |
| Как устроен комплект и как его сопровождать | [ARCHITECTURE.md](ARCHITECTURE.md), [AGENT_SYSTEM.md](AGENT_SYSTEM.md), [DATA_HYGIENE.md](DATA_HYGIENE.md) | архитектура и сопровождение |

Фактический путь матрицы зрелости: `docs/CAPABILITIES.md`.

Правила агента репозитория: [AGENTS.md](../AGENTS.md). Указатели `.cursor/skills/*/SKILL.md` ведут в канон `skills/` и отдельных процедур не содержат.

## Вход новичка

Назначение: провести нового читателя от заглавной страницы к первой задаче.

Входы: клон репозитория и эта страница либо [README.md](../README.md).

Процедура:

1. Прочитать [README.md](../README.md): состав, слои CAD/СПДС/АТХ и четыре сценария.
2. На новой машине выполнить [FIRST_START.md](../FIRST_START.md). Требования к установленному продукту — [NANOCAD_PREREQUISITES.md](../NANOCAD_PREREQUISITES.md).
3. Выбрать сценарий на заглавной странице.
4. Для задач АТХ/АК открыть [knowledge/atx/START_HERE.md](../knowledge/atx/START_HERE.md).
5. Перед утверждением о готовности функции сверить [CAPABILITIES.md](CAPABILITIES.md).

Проверка: читатель называет канон установки, канон зрелости и предметный вход своей задачи.

Ограничение: эта страница назначает канон и не заменяет текст канонических документов.

## Предметная база

Назначение: направить к знаниям слоя, не создавая второй обзор.

| Слой | Канонический вход |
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

Назначение: закрепить `skills/` как единственный канон процедур.

Каталог: [skills/README.md](../skills/README.md).

Основные маршруты README:

- генерация схем внешних — [svp-wiring-scheme](../skills/svp-wiring-scheme/SKILL.md), [svp-from-source-data](../skills/svp-from-source-data/SKILL.md), [svp-cable-materials](../skills/svp-cable-materials/SKILL.md);
- проверка комплекта — [atx-rd-kit-review](../skills/atx-rd-kit-review/SKILL.md), [atx-semantic-review](../skills/atx-semantic-review/SKILL.md), [atx-review-audit](../skills/atx-review-audit/SKILL.md);
- данные и связи — [blocks-fields-markers](../skills/blocks-fields-markers/SKILL.md), [spds-native-links](../skills/spds-native-links/SKILL.md);
- исследование и стенд — [nanocad-live-stand](../skills/nanocad-live-stand/SKILL.md), база [knowledge/spds](../knowledge/spds/README.md).

Дополнительные процедуры каталога: эскиз, 3D и планы трасс. Учебные формулировки заданий: [examples/prompts/README.md](../examples/prompts/README.md).

## Архитектура и сопровождение

Назначение: собрать документы устройства комплекта и правил сопровождения.

| Документ | Назначение |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | компоненты, процессы, порты и жизненный цикл |
| [AGENT_SYSTEM.md](AGENT_SYSTEM.md) | комплект как единая инженерная система |
| [DATA_HYGIENE.md](DATA_HYGIENE.md) | граница продукта и данных проекта |
| [PUBLIC_STATUS.md](PUBLIC_STATUS.md) | краткое состояние поставки |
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
| [review-2026-12-28/ROADMAP.md](review-2026-12-28/ROADMAP.md) | только открытые задачи с приёмкой |

[CAPABILITIES.md](CAPABILITIES.md) остаётся каноном зрелости. [PUBLIC_STATUS.md](PUBLIC_STATUS.md) описывает состав поставки. План открытых задач не заменяет матрицу операций.

## Проверка навигации

Назначение: дать короткий критерий, что навигатор выполняет свою роль.

- Установка читается в `FIRST_START.md`.
- Зрелость читается в `docs/CAPABILITIES.md`.
- Предметный вопрос АТХ начинается с `knowledge/atx/START_HERE.md`.
- Процедура читается в `skills/<имя>/SKILL.md`.

## Ограничения

Назначение раздела: зафиксировать, чего навигатор не подменяет.

- Навигатор указывает канон установки, зрелости и предметных правил.
- Наличие ссылки подтверждает путь к документу. Содержание канона проверяется в самом документе.
- `docs/ARCHITECTURE.md` назначен каноном архитектуры комплекта.
- Прежние пути `docs/SESSION_*.md`, `docs/ARCHITECTURE_STATUS.md` и файлы `docs/review-2026-12-28/*_AUDIT.md` сохранены как совместимые указатели на канон.

## Связанные документы

Назначение раздела: вернуть читателя к заглавной странице и канонам.

- [README.md](../README.md)
- [FIRST_START.md](../FIRST_START.md)
- [CAPABILITIES.md](CAPABILITIES.md)
- [knowledge/README.md](../knowledge/README.md)
- [skills/README.md](../skills/README.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
