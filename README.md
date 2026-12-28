# nCAD-SPDS-ATX-Toolkit

Комплект агента для документации АТХ в nanoCAD СПДС: база знаний, модель данных 7.3, навыки, MCP и живой стенд.

На новой машине агент начинает с [FIRST_START.md](FIRST_START.md). Единый вход в предметные задачи: [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md).

## База знаний, модель и MCP

| Слой | Куда смотреть |
|---|---|
| База знаний АТХ | [knowledge/atx](knowledge/atx/START_HERE.md): правила листа, форматы, связи СПДС, чеклист, экспертная база, [учебный датасет](knowledge/atx/textbook/atx_agent_textbook.json) |
| Модель данных 7.3 | [онтология](knowledge/atx/model/ontology-7.3/README.md): каркас, атрибуты, примеры, иерархия комплекта |
| Структуры СПДС | шаблоны БД, нативная проба, обезличенная геометрия листа внешних проводок |
| Навыки | [skills/README.md](skills/README.md): СВП, материалы, блоки, стенд, эскиз, 3D, планы трасс, экспертиза |
| Документы продукта | [CAPABILITIES.md](docs/CAPABILITIES.md), [канон внешних проводок](docs/39_ATX_EXTERNAL_WIRING_CANON.md), [планы трасс](knowledge/atx/docs/214_ATX_ROUTE_PLAN_PATTERNS.md) |
| MCP | [knowledge/mcp/README.md](knowledge/mcp/README.md), шлюз `http://127.0.0.1:8765/mcp` |

## Кейс 1. Генерация схем соединений внешних проводок

Учебные листы ниже получены реальной генерацией. У каждого есть исходный состав, DXF A2 и PNG. Штамп учебный: `XXXX-XX-АТХ2`. На заглавной — цветной лист из сгенерированной книги DWG.

| Лист | Состав |
|---|---|
| [SVP_3PT_2LS](examples/svp/svp_3pt_2ls/README.md) | PT101…PT103 через JBAI101, LS201/LS202 напрямую |
| [SVP_2TT_PT_LS](examples/svp/svp_2tt_pt_ls/README.md) | TE101/TE102 → TT101/TT102 через JBAI101; PT201 и LS301 напрямую |
| [SVP_2FT_LT_TT](examples/svp/svp_2ft_lt_tt/README.md) | FT101/FT102 через JBAI101; TE101 → TT101 и LT201 напрямую |
| [Учебная книга, 22 листа](examples/svp/svp_book/README.md) | площадка А, парк ёмкостей, резервуары, эстакады |
| [Сгенерированная книга DWG](examples/svp/generated_book/README.md) | эталон генерации в одном DWG |

![SVP_KIP_BAZA_r12](examples/svp/generated_book/SVP_KIP_BAZA_r12_NS_PT.png)

Задание: [сгенерировать схемы внешних по P&ID или таблице данных](examples/prompts/01-generate-svp.md).

## Кейс 2. Проверка чертежей схем соединений

- [Отчёт проверки](examples/atx-review/svp-sheets/Отчет_проверки_учебных_листов_СВП.html)
- [СУЗ](examples/atx-review/svp-sheets/SUZ_svp-sheets.csv)
- [Проверить чертежи и найти ошибки](examples/prompts/02-review-svp-drawings.md)
- [Выделить найденные ошибки в DWG](examples/prompts/03-highlight-dwg-errors.md)

## Кейс 3. Проверка комплекта документации АТХ

[Проверить комплект документации АТХ](examples/prompts/04-review-atx-kit.md).

Обезличенный эталон комплекта: [examples/atx-review/demo-kit](examples/atx-review/demo-kit/README.md).

Черновики документов марки без метаданных и JSON-шаблоны: [examples/atx-docs](examples/atx-docs/README.md), [knowledge/atx/templates](knowledge/atx/templates/README.md).

## Стек после первого запуска

Загрузчик поднимает API СПДС `8734`, CAD-мост `5080` и MCP `http://127.0.0.1:8765/mcp`. nanoCAD и его SDK ставятся отдельно. Сторонние лицензии — [THIRD_PARTY.md](THIRD_PARTY.md). PDF-разметка — [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md).

Состав файлов: [PUBLIC_CONTENTS.json](PUBLIC_CONTENTS.json).
