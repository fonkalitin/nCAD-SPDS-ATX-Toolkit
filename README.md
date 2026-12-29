# nCAD-SPDS-ATX-Toolkit

Комплект агента для работы с чертежами nanoCAD, объектами СПДС и документацией АТХ: загрузчик, MCP-шлюз, навыки, предметные знания и учебные примеры.

Назначение этой страницы: дать вход в продукт, состав поставки и четыре рабочих сценария. Карта канонов — [docs/INDEX.md](docs/INDEX.md). Правила агента — [AGENTS.md](AGENTS.md).

## Для кого

Назначение раздела: назвать читателя комплекта.

Комплект рассчитан на инженеров и агентов, которым нужны воспроизводимые процедуры генерации и проверки схем соединений внешних проводок, чтения связей СПДС и исследования объектов чертежа.

Клиент агента предоставляет доступ к репозиторию и MCP. Подключение одного шлюза открывает инструменты и оставляет чтение навыков и знаний отдельной обязанностью клиента.

## Три слоя

Назначение раздела: разделить CAD, СПДС и АТХ и указать вход каждого слоя.

| Слой | Назначение | Вход |
|---|---|---|
| CAD | документы, слои, примитивы и CAD-мост | [knowledge/mcp/README.md](knowledge/mcp/README.md) |
| СПДС | форматка, таблицы, маркеры, группы и связи | [knowledge/spds/README.md](knowledge/spds/README.md) |
| АТХ | правила листа, модель 7.3, генерация и проверка | [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md) |

Предметная база всех слоёв собрана в [knowledge/README.md](knowledge/README.md). Процедуры — в [skills/README.md](skills/README.md). Файлы `.cursor/skills/*/SKILL.md` указывают на тот же канон.

## Что поставляется

Назначение раздела: отделить состав репозитория от внешних установок.

В репозитории есть:

- исходники загрузчика `PRPR_APISTART_NC`, шлюз MCP и адаптеры CAD/СПДС;
- скрипты первого запуска, навыки, знания и учебные примеры;
- учебные листы схем внешних со составом, DXF A2 и PNG;
- учебные отчёты проверки, JSON-шаблоны и черновики документов марки.

Отдельно ставятся nanoCAD 26 x64 и модуль СПДС. SDK и host-библиотеки берутся из установленного продукта и в репозиторий не входят. Исходники заказчика и комплекты с шифром объекта в поставку не входят.

Состав файлов: [PUBLIC_CONTENTS.json](PUBLIC_CONTENTS.json). Краткое состояние поставки: [docs/PUBLIC_STATUS.md](docs/PUBLIC_STATUS.md). Зрелость операций: [docs/CAPABILITIES.md](docs/CAPABILITIES.md).

## Первый запуск

Назначение раздела: указать канон установки.

На новой машине читать [FIRST_START.md](FIRST_START.md). Требования к nanoCAD и SDK — [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md).

После запуска стек поднимает API СПДС `8734`, HTTP-слушатель `5080` и MCP `http://127.0.0.1:8765/mcp`. CAD-адаптер `cad__` работает через именованный канал. Проверка готовности — MCP handshake и `combine__status`. Каталог инструментов — [knowledge/mcp/README.md](knowledge/mcp/README.md). Архитектура запуска — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Учебные листы `examples/svp` читаются как DXF и PNG без nanoCAD. Полный лист с нативной форматкой `McFormat` и таблицами СПДС собирается на живом стенде.

## Сценарий 1. Генерация схем соединений внешних проводок

Назначение: построить схемы внешних по исходным данным КИП.

Входы: P&ID и/или таблица данных, места установки, контур ПАЗ/РСУ.

Процедура: [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md) → [svp-from-source-data](skills/svp-from-source-data/SKILL.md) или [svp-wiring-scheme](skills/svp-wiring-scheme/SKILL.md) → [материалы перечня](skills/svp-cable-materials/SKILL.md). Типовой промпт: [PROMPT_SVP_FROM_SOURCE.md](knowledge/atx/PROMPT_SVP_FROM_SOURCE.md). Ключевая фраза: `СВП из исходных данных`. Канон генерации: [215](knowledge/atx/docs/215_ATX_WIRING_GENERATION_CANON.md).

Проверка: состав, схема, перечень и суммы кабеля читаются на учебном листе; книга комплекта лежит в одном DWG.

Ограничение: учебный лист и книга конкретного состава подтверждают этот состав. Генерация произвольного набора приборов требует исходных данных текущего задания.

Учебные листы используют штамп `XXXX-XX-АТХ2`. У каждого примера есть исходный состав, DXF A2 и PNG.

| Лист | Состав |
|---|---|
| [SVP_3PT_2LS](examples/svp/svp_3pt_2ls/README.md) | PT101…PT103 через JBAI101, LS201/LS202 напрямую |
| [SVP_2TT_PT_LS](examples/svp/svp_2tt_pt_ls/README.md) | TE101/TE102 → TT101/TT102 через JBAI101; PT201 и LS301 напрямую |
| [SVP_2FT_LT_TT](examples/svp/svp_2ft_lt_tt/README.md) | FT101/FT102 через JBAI101; TE101 → TT101 и LT201 напрямую |
| [Учебная книга, 22 листа](examples/svp/svp_book/README.md) | площадка А, парк ёмкостей, резервуары, эстакады |
| [Сгенерированная книга DWG](examples/svp/generated_book/README.md) | книга схем внешних и листов марки в одном DWG |

![Лист схемы соединений внешних проводок](examples/svp/generated_book/SVP_KIP_BAZA_r12_NS_PT.png)

Задание: [сгенерировать схемы внешних по P&ID или таблице данных](examples/prompts/01-generate-svp.md). Обзор примеров: [examples/svp/README.md](examples/svp/README.md).

## Сценарий 2. Проверка чертежей и комплекта АТХ

Назначение: найти расхождения на схемах и в комплекте документации по доказательствам.

Входы: чертежи, PDF, исходные данные и состав комплекта текущего задания.

Процедура: [проверить чертежи схем соединений](examples/prompts/02-review-svp-drawings.md), [выделить найденные ошибки в DWG](examples/prompts/03-highlight-dwg-errors.md), [проверить комплект АТХ](examples/prompts/04-review-atx-kit.md). Навыки: [atx-rd-kit-review](skills/atx-rd-kit-review/SKILL.md), [atx-semantic-review](skills/atx-semantic-review/SKILL.md), [atx-review-audit](skills/atx-review-audit/SKILL.md). Инструменты отчёта: [tools/atx_review/README.md](tools/atx_review/README.md).

Проверка: замечание содержит место, оба значения, причину и действие; сводка — цветной отчёт и СУЗ.

Ограничение: сборка отчёта из списка замечаний оформляет уже полученные findings. Чеклист шире реализованных правил; неисполненный пункт получает статус `not_evaluated`. Границы автоматизации — [knowledge/atx/COVERAGE.md](knowledge/atx/COVERAGE.md).

Учебная сверка трёх листов:

- [Отчёт проверки](examples/atx-review/svp-sheets/Отчет_проверки_учебных_листов_СВП.html)
- [СУЗ](examples/atx-review/svp-sheets/SUZ_svp-sheets.csv)
- [Описание учебной сверки](examples/atx-review/svp-sheets/README.md)

Обезличенный эталон комплекта: [examples/atx-review/demo-kit](examples/atx-review/demo-kit/README.md).

Черновики документов марки и JSON-шаблоны: [examples/atx-docs](examples/atx-docs/README.md), [knowledge/atx/templates](knowledge/atx/templates/README.md).

## Сценарий 3. Данные и связи

Назначение: прочитать и связать данные объектов чертежа, блоков, маркеров и таблиц.

Входы: открытый чертёж или учебный лист, каталог MCP, правила модели 7.3.

Процедура: [blocks-fields-markers](skills/blocks-fields-markers/SKILL.md), [spds-native-links](skills/spds-native-links/SKILL.md). Модель данных: [онтология 7.3](knowledge/atx/model/ontology-7.3/README.md). Нативные связи схем внешних: [206](knowledge/atx/docs/206_SVP_NATIVE_SPDS_LINKS.md). Структуры СПДС: [knowledge/spds/README.md](knowledge/spds/README.md).

Проверка: свойства, feedback, `ReferenceItems` и содержимое таблиц читаются повторно после операции. Совпадение текста подтверждает подпись, а связь и физическое соединение проверяются отдельно.

Ограничение: handle локален документу. Чтение связи маркера описывает ссылку и оставляет топологию клемм предметом отдельной проверки. Статусы операций — [docs/CAPABILITIES.md](docs/CAPABILITIES.md).

## Сценарий 4. Исследование СПДС

Назначение: изучить платформу, MCDI, формы, базу элементов и нативные объекты.

Входы: установленный nanoCAD СПДС для живых проб; тексты базы знаний для чтения без стенда.

Процедура: [knowledge/spds/README.md](knowledge/spds/README.md) → [00_PLATFORM.md](knowledge/spds/00_PLATFORM.md) → [38_NATIVE_OBJECT_WORKFLOW.md](knowledge/spds/38_NATIVE_OBJECT_WORKFLOW.md). Шаблоны C# и MCS: [knowledge/spds/templates](knowledge/spds/templates/README.md). Живой стенд: [nanocad-live-stand](skills/nanocad-live-stand/SKILL.md).

Проверка: наблюдение отделяется от ограничения стенда; нет данных — `not_evaluated`. Эталонный элемент базы и эталонный DWG остаются без правок; опыт ставится на копии.

Ограничение: MCSUID и handles примеров относятся к конкретной базе и документу. Исследовательские маршруты `host__*` дают технический доступ и требуют отдельной приёмки сценария.

## Другие процедуры

Назначение раздела: сохранить маршруты, которые не входят в четыре основных сценария.

| Задача | Навык |
|---|---|
| Чертёж по эскизу или фото | [sketch-to-dwg](skills/sketch-to-dwg/SKILL.md) |
| 3D-модель здания по плану | [plan-to-3d](skills/plan-to-3d/SKILL.md) |
| Планы кабельных трасс | [atx-route-plan](skills/atx-route-plan/SKILL.md), [приёмы чтения плана](knowledge/atx/docs/214_ATX_ROUTE_PLAN_PATTERNS.md) |
| Правила листа СВП | [knowledge/svp-sheet-rules.md](knowledge/svp-sheet-rules.md) |
| Канон внешних проводок | [docs/39_ATX_EXTERNAL_WIRING_CANON.md](docs/39_ATX_EXTERNAL_WIRING_CANON.md) |

Полный каталог навыков: [skills/README.md](skills/README.md). Задания агенту: [examples/prompts/README.md](examples/prompts/README.md).

## Ограничения и лицензии

Назначение раздела: зафиксировать внешние зависимости, лицензии и границы готовности.

- Наличие маршрута MCP подтверждает интерфейс. Результат операции проверяется на рабочей копии DWG.
- Экспертная база находится в статусе черновика. Записи `expert_review` поддерживают разбор и ждут отдельной приёмки как правила автоматической экспертизы.
- Учебник обобщает корпус примеров и опирается на исходники текущего комплекта как на источник значений.
- Живой стенд координируется через `runtime/COORDINATION.md`. Запись идёт в рабочую копию чертежа.
- Собственный код пакета — [LICENSE](LICENSE) (MIT). Сторонние компоненты — [THIRD_PARTY.md](THIRD_PARTY.md). Лицензионная инвентаризация — [docs/LICENSE_AUDIT.md](docs/LICENSE_AUDIT.md). Разметка PDF — [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md). MIT пакета не заменяет условия nanoCAD, SDK и PyMuPDF.

## Связанные документы

Назначение раздела: указать каноны после чтения заглавной страницы.

- [docs/INDEX.md](docs/INDEX.md) — единственный навигатор канонов
- [FIRST_START.md](FIRST_START.md) — установка
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — компоненты, процессы и порты
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md) — зрелость операций
- [knowledge/README.md](knowledge/README.md) — предметная база
- [skills/README.md](skills/README.md) — процедуры
- [docs/AGENT_SYSTEM.md](docs/AGENT_SYSTEM.md) — комплект как единая система
- [docs/DATA_HYGIENE.md](docs/DATA_HYGIENE.md) — граница продукта и данных проекта
