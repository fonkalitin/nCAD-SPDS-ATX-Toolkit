# nCAD-SPDS-ATX-Toolkit

Комплект агента для работы с документацией АТХ в nanoCAD СПДС: генерация схем соединений внешних проводок по P&ID или таблице данных, проверка чертежей, поиск ошибок, выделение ошибок в DWG и экспертиза комплекта с отчётом и СУЗ.

На новой машине агент начинает с [FIRST_START.md](FIRST_START.md) и скрипта `first-start.ps1`.

## Кейс 1. Генерация схем соединений внешних проводок

Листы ниже получены реальной генерацией. У каждого есть исходный состав, DXF A2 и PNG. Штамп учебный: `XXXX-XX-АТХ2`.

| Лист | Состав |
|---|---|
| [SVP_3PT_2LS](examples/svp/svp_3pt_2ls/README.md) | PT101…PT103 через JBAI101, LS201/LS202 напрямую |
| [SVP_2TT_PT_LS](examples/svp/svp_2tt_pt_ls/README.md) | TE101/TE102 → TT101/TT102 через JBAI101; PT201 и LS301 напрямую |
| [SVP_2FT_LT_TT](examples/svp/svp_2ft_lt_tt/README.md) | FT101/FT102 через JBAI101; TE101 → TT101 и LT201 напрямую |

![SVP_3PT_2LS](examples/svp/svp_3pt_2ls/SVP_3PT_2LS.png)

Рабочее задание агенту: [сгенерировать схемы внешних по P&ID или таблице данных](examples/prompts/01-generate-svp.md).

## Кейс 2. Проверка чертежей схем соединений

По опубликованным листам выполнена сверка состава, маршрутов, кабелей, длин и перечней. Найденные расхождения записаны в отчёт и СУЗ.

- [Отчёт проверки](examples/atx-review/svp-sheets/Отчет_проверки_учебных_листов_СВП.html)
- [СУЗ](examples/atx-review/svp-sheets/SUZ_svp-sheets.csv)
- Рабочее задание: [проверить чертежи схем соединений и найти ошибки](examples/prompts/02-review-svp-drawings.md)
- Рабочее задание: [выделить найденные ошибки в DWG](examples/prompts/03-highlight-dwg-errors.md)

## Кейс 3. Проверка комплекта документации АТХ

Тот же контур для полного комплекта: схемы, опросные листы, таблицы подключений, СО, планы, исходные данные и адресация. Результат — цветной отчёт и СУЗ.

Рабочее задание: [проверить комплект документации АТХ](examples/prompts/04-review-atx-kit.md).

Все формулировки заданий: [examples/prompts](examples/prompts/README.md).

## Стек после первого запуска

Загрузчик поднимает API СПДС `8734`, CAD-мост `5080` и MCP `http://127.0.0.1:8765/mcp`. nanoCAD и его SDK ставятся отдельно. Сторонние лицензии — [THIRD_PARTY.md](THIRD_PARTY.md). PDF-разметка — отдельный шаг по [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md).

Состав файлов: [PUBLIC_CONTENTS.json](PUBLIC_CONTENTS.json).
