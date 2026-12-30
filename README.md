# nCAD-SPDS-ATX-Toolkit

Комплект для работы с чертежами nanoCAD, объектами СПДС и документацией АТХ: загрузчик, MCP-шлюз, навыки, предметные знания и учебные примеры.

Поиск: `nanoCAD` `nCadS` `СПДС` `SPDS` `MultiCAD` `MCDI` `MCP` `DWG` `DXF` `АТХ` `АК` `КИПиА` `КИП` `АСУТП` `ПАЗ` `РСУ` `СВП` `P&ID` `опросный лист` `кабельные трассы` `экспертиза РД`

Карта документов — [docs/INDEX.md](docs/INDEX.md). Правила агента — [AGENTS.md](AGENTS.md). На новой машине — [FIRST_START.md](FIRST_START.md). Ключевые слова комплекта — [ниже](#ключевые-слова).

## Для кого

Комплект рассчитан на инженеров и агентов, которым нужны воспроизводимые процедуры генерации и проверки схем соединений внешних проводок, чтения связей СПДС и исследования объектов чертежа.

Клиент агента предоставляет доступ к репозиторию и MCP. Подключение одного шлюза открывает инструменты; навыки и знания читаются из этого репозитория.

## Три слоя

| Слой | Содержание | Вход |
|---|---|---|
| CAD | документы, слои, примитивы и CAD-мост | [knowledge/mcp/README.md](knowledge/mcp/README.md) |
| СПДС | форматка, таблицы, маркеры, группы и связи | [knowledge/spds/README.md](knowledge/spds/README.md) |
| АТХ | правила листа, модель 7.3, генерация и проверка | [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md) |

Предметная база всех слоёв собрана в [knowledge/README.md](knowledge/README.md). Процедуры — в [skills/README.md](skills/README.md). Файлы `.cursor/skills/*/SKILL.md` указывают на тот же каталог навыков.

## Что поставляется

В репозитории есть:

- исходники загрузчика `PRPR_APISTART_NC`, шлюз MCP и адаптеры CAD/СПДС;
- скрипты первого запуска, навыки, знания и учебные примеры;
- учебные листы схем внешних со составом, DXF A2 и PNG;
- учебные отчёты проверки, JSON-шаблоны и черновики документов марки;
- JSON-снимки 16 шаблонов БД СПДС ([spds_db_templates](examples/svp/svp_length_autospec/spds_db_templates/README.md)), CLI `tools/spds_db/snapshot_export.py` / `snapshot_restore.py` и MCP `spds__snapshot.catalog|inspect|validate|export|restore` ([knowledge/mcp/README.md](knowledge/mcp/README.md)) для переноса БД → JSON → БД (Elements, Documents, Resources, Tables/TableColumns/TableRows/TableValues; проверены SQL round-trip и MCP на отдельной чистой БД, host-приёмка не заявлена);
- нативные маршруты `POST /api/spdsDbImportMcdi` / `spdsDbExportMcdi` и MCP `spds__mcdi.import|export` для `.mcdi` через `Folder.Import`/`Element.Export` (C#-сборка и unit-тесты MCP; host-приёмка в nanoCAD 26 выполнена на копии БД 30.12.2026; `.mcdi` не публикуются).

Отдельно ставятся nanoCAD 26 x64 и модуль СПДС. SDK и host-библиотеки берутся из установленного продукта. Исходники заказчика и комплекты с шифром объекта в поставку не входят.

Состав файлов: [PUBLIC_CONTENTS.json](PUBLIC_CONTENTS.json). Краткое состояние поставки: [docs/PUBLIC_STATUS.md](docs/PUBLIC_STATUS.md). Зрелость операций: [docs/CAPABILITIES.md](docs/CAPABILITIES.md).

## Первый запуск

На новой машине читать [FIRST_START.md](FIRST_START.md). Требования к nanoCAD и SDK — [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md).

После запуска стек поднимает API СПДС `8734`, HTTP-слушатель `5080` и MCP `http://127.0.0.1:8765/mcp`. CAD-адаптер `cad__` работает через именованный канал. Проверка готовности — MCP handshake и `combine__status`. Каталог инструментов — [knowledge/mcp/README.md](knowledge/mcp/README.md). Архитектура запуска — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Учебные листы `examples/svp` читаются как DXF и PNG без nanoCAD. Полный лист с нативной форматкой `McFormat` и таблицами СПДС собирается на живом стенде.

## Генерация схем соединений внешних проводок

Исходные данные: P&ID и/или таблица данных, места установки, контур ПАЗ/РСУ.

Маршрут: [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md) → [svp-from-source-data](skills/svp-from-source-data/SKILL.md) или [svp-wiring-scheme](skills/svp-wiring-scheme/SKILL.md) → [материалы перечня](skills/svp-cable-materials/SKILL.md). Типовой промпт: [PROMPT_SVP_FROM_SOURCE.md](knowledge/atx/PROMPT_SVP_FROM_SOURCE.md). Ключевая фраза: `СВП из исходных данных`. Порядок генерации: [215](knowledge/atx/docs/215_ATX_WIRING_GENERATION_CANON.md).

На учебном листе читаются состав, схема, перечень и суммы кабеля. Книга комплекта лежит в одном DWG.

Учебный лист и книга конкретного состава подтверждают этот состав. Генерация произвольного набора приборов требует исходных данных текущего задания.

Учебные листы используют штамп `XXXX-XX-АТХ2`. У каждого примера есть исходный состав, DXF A2 и PNG.

| Лист | Состав |
|---|---|
| [SVP_3PT_2LS](examples/svp/svp_3pt_2ls/README.md) | PT101…PT103 через JBAI101, LS201/LS202 напрямую |
| [SVP_2TT_PT_LS](examples/svp/svp_2tt_pt_ls/README.md) | TE101/TE102 → TT101/TT102 через JBAI101; PT201 и LS301 напрямую |
| [SVP_2FT_LT_TT](examples/svp/svp_2ft_lt_tt/README.md) | FT101/FT102 через JBAI101; TE101 → TT101 и LT201 напрямую |
| [Учебная книга, 22 листа](examples/svp/svp_book/README.md) | площадка А, парк ёмкостей, резервуары, эстакады |
| [Сгенерированная книга DWG](examples/svp/generated_book/README.md) | книга схем внешних и листов марки в одном DWG |
| [SVP_LENGTH_AUTOSPEC_r3](examples/svp/svp_length_autospec/README.md) | «Насосная №1. Давление бачков»: канонический лист + 4 маркера «Длина кабеля» → штатная угловая спецификация (автосуммы); объектные выноски кабелей — опция (пока не включены); [JSON-снимки шаблонов БД СПДС](examples/svp/svp_length_autospec/spds_db_templates/README.md) |

![Лист схемы соединений внешних проводок](examples/svp/generated_book/SVP_KIP_BAZA_r12_NS_PT.png)

Интерактивный вариант того же листа: [svp_length_autospec](examples/svp/svp_length_autospec/README.md) — нативные маркеры «Длина кабеля» и штатная угловая спецификация СПДС (длины и материалы пересчитываются автоматически; объектные выноски кабелей в эталон пока не включены — это опция, полная схема будет с ними и со связанными с ними засечками на кабелях). Шаблоны БД для этого листа приложены JSON-снимками в [spds_db_templates](examples/svp/svp_length_autospec/spds_db_templates/README.md) и переносятся CLI `tools/spds_db/snapshot_export.py` / `snapshot_restore.py` и MCP `spds__snapshot.*`.

Задание: [сгенерировать схемы внешних по P&ID или таблице данных](examples/prompts/01-generate-svp.md). Обзор примеров: [examples/svp/README.md](examples/svp/README.md).

## Проверка чертежей и комплекта АТХ

Исходные данные: чертежи, PDF, исходные данные и состав комплекта текущего задания.

Маршрут: [проверить чертежи схем соединений](examples/prompts/02-review-svp-drawings.md), [выделить найденные ошибки в DWG](examples/prompts/03-highlight-dwg-errors.md), [проверить комплект АТХ](examples/prompts/04-review-atx-kit.md). Навыки: [atx-rd-kit-review](skills/atx-rd-kit-review/SKILL.md), [atx-semantic-review](skills/atx-semantic-review/SKILL.md), [atx-review-audit](skills/atx-review-audit/SKILL.md). Инструменты отчёта: [tools/atx_review/README.md](tools/atx_review/README.md).

Замечание содержит место, оба значения, причину и действие. Сводка — цветной отчёт и СУЗ.

Сборка отчёта из списка замечаний оформляет уже полученные findings. Чеклист шире реализованных правил; неисполненный пункт получает статус `not_evaluated`. Границы автоматизации — [knowledge/atx/COVERAGE.md](knowledge/atx/COVERAGE.md).

Учебная сверка трёх листов:

- [Отчёт проверки](examples/atx-review/svp-sheets/Отчет_проверки_учебных_листов_СВП.html)
- [СУЗ](examples/atx-review/svp-sheets/SUZ_svp-sheets.csv)
- [Описание учебной сверки](examples/atx-review/svp-sheets/README.md)

Обезличенный эталон комплекта: [examples/atx-review/demo-kit](examples/atx-review/demo-kit/README.md).

Черновики документов марки и JSON-шаблоны: [examples/atx-docs](examples/atx-docs/README.md), [knowledge/atx/templates](knowledge/atx/templates/README.md).

## Данные и связи

Исходные данные: открытый чертёж или учебный лист, каталог MCP, правила модели 7.3.

Маршрут: [blocks-fields-markers](skills/blocks-fields-markers/SKILL.md), [spds-native-links](skills/spds-native-links/SKILL.md). Модель данных: [онтология 7.3](knowledge/atx/model/ontology-7.3/README.md). Нативные связи схем внешних: [206](knowledge/atx/docs/206_SVP_NATIVE_SPDS_LINKS.md). Структуры СПДС: [knowledge/spds/README.md](knowledge/spds/README.md).

Свойства, feedback, `ReferenceItems` и содержимое таблиц читаются повторно после операции. Совпадение текста подтверждает подпись; связь и физическое соединение проверяются отдельно.

Handle локален документу. Чтение связи маркера описывает ссылку. Топология клемм проверяется отдельно. Статусы операций — [docs/CAPABILITIES.md](docs/CAPABILITIES.md).

## Исследование СПДС

Для живых проб нужен установленный nanoCAD СПДС. Тексты базы знаний читаются и без стенда.

Маршрут: [knowledge/spds/README.md](knowledge/spds/README.md) → [00_PLATFORM.md](knowledge/spds/00_PLATFORM.md) → [38_NATIVE_OBJECT_WORKFLOW.md](knowledge/spds/38_NATIVE_OBJECT_WORKFLOW.md). Шаблоны C# и MCS: [knowledge/spds/templates](knowledge/spds/templates/README.md). Живой стенд: [nanocad-live-stand](skills/nanocad-live-stand/SKILL.md).

Наблюдение отделяется от ограничения стенда. Нет данных — `not_evaluated`. Эталонный элемент базы и эталонный DWG остаются без правок; опыт ставится на копии.

MCSUID и handles примеров относятся к конкретной базе и документу. Исследовательские маршруты `host__*` дают технический доступ и требуют отдельной приёмки сценария.

## Другие процедуры

| Задача | Навык |
|---|---|
| Чертёж по эскизу или фото | [sketch-to-dwg](skills/sketch-to-dwg/SKILL.md) |
| 3D-модель здания по плану | [plan-to-3d](skills/plan-to-3d/SKILL.md) |
| Планы кабельных трасс | [atx-route-plan](skills/atx-route-plan/SKILL.md), [приёмы чтения плана](knowledge/atx/docs/214_ATX_ROUTE_PLAN_PATTERNS.md) |
| Правила листа СВП | [knowledge/svp-sheet-rules.md](knowledge/svp-sheet-rules.md) |
| Канон внешних проводок | [docs/39_ATX_EXTERNAL_WIRING_CANON.md](docs/39_ATX_EXTERNAL_WIRING_CANON.md) |

Полный каталог навыков: [skills/README.md](skills/README.md). Задания агенту: [examples/prompts/README.md](examples/prompts/README.md).

## Ограничения и лицензии

- Наличие маршрута MCP подтверждает интерфейс. Результат операции проверяется на рабочей копии DWG.
- Экспертная база находится в статусе черновика. Записи `expert_review` поддерживают разбор и ждут отдельной приёмки как правила автоматической экспертизы.
- Учебник обобщает корпус примеров и опирается на исходники текущего комплекта как на источник значений.
- Живой стенд координируется через `runtime/COORDINATION.md`. Запись идёт в рабочую копию чертежа.
- Собственный код пакета — [LICENSE](LICENSE) (MIT). Сторонние компоненты — [THIRD_PARTY.md](THIRD_PARTY.md). Лицензионная инвентаризация — [docs/LICENSE_AUDIT.md](docs/LICENSE_AUDIT.md). Разметка PDF — [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md). MIT пакета не заменяет условия nanoCAD, SDK и PyMuPDF.

## Ключевые слова

Эти слова описывают состав комплекта для поиска по репозиторию, GitHub и внешним каталогам.

**CAD и стенд.** nanoCAD, nanoCAD 26, nCadS, СПДС, SPDS, Nanosoft, MultiCAD, MCDI, MCS, MCS_SCRIPT, DWG, DXF, чертёж, слои, блоки, атрибуты, поля ACAD, форматка `McFormat`, таблицы `McTable`, маркеры `McUMarker`, выноски, угловая спецификация, база элементов, живой стенд, CAD-мост, загрузчик DLL.

**MCP и агент.** MCP, Model Context Protocol, AI-агент, LLM, Cursor, шлюз MCP, `cad__`, `cad2__`, `spds__`, `host__`, `atx__`, `svp__`, `combine__status`, навыки, skills, база знаний, FIRST_START.

**АТХ, АК, КИПиА, АСУТП.** АТХ, АТХ1, АТХ2, АК, КИПиА, КИП, АСУТП, ПАЗ, РСУ, ПЛК, PLC, SCADA, Ex, SIL, позиция КИП, датчик, преобразователь, сигнализатор, манометр, термометр, расходомер, уровнемер, клапан.

**Документы марки.** рабочая документация, РД, комплект АТХ, схема соединений внешних проводок, СВП, схема подключений, таблица соединений, кабельный журнал, опросный лист, ОЛ, спецификация, ведомость, план расположения, план кабельных трасс, СУЗ, цветной отчёт, экспертиза, аудит комплекта, P&ID, ПИД, таблица данных.

**Кабели и монтаж.** кабель, жила, клемма, коробка, шкаф, соединительная коробка, оконцевание, маркировка, заземление, экран, броня, лоток, кабельная трасса, закладные, материалы монтажа, ГОСТ 21.408, ГОСТ Р 21.101, СП 77.13330.

**Прочие процедуры.** чертёж по эскизу, sketch-to-DWG, 3D по плану, plan-to-3D, учебные примеры, JSON-шаблоны, онтология 7.3.

English: nanoCAD, SPDS, CAD, DWG, DXF, MCP, AI agent, instrumentation, I&C, process automation, P&ID, loop diagram, wiring diagram, external wiring, junction box, cable tray, questionnaire, datasheet, PLC, SCADA, SIS, ATX, KIP, engineering documentation, design review.

## Документы

- [docs/INDEX.md](docs/INDEX.md) — карта комплекта
- [FIRST_START.md](FIRST_START.md) — установка
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — компоненты, процессы и порты
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md) — зрелость операций
- [knowledge/README.md](knowledge/README.md) — предметная база
- [skills/README.md](skills/README.md) — процедуры
- [docs/AGENT_SYSTEM.md](docs/AGENT_SYSTEM.md) — комплект как единая система
- [docs/DATA_HYGIENE.md](docs/DATA_HYGIENE.md) — граница продукта и данных проекта
