# Черновики документов марки АТХ

Сборщик читает состав учебной книги `knowledge/atx/etalon/svp_book` и пишет черновики ИД, ПОЛ, ОЛ, СМО, СО, КЖ и ПЗК в `runtime/`. Учебные копии без метаданных лежат в `examples/atx-docs/`. Код Office и контейнеры с макросами не используются.

Опросные листы и обычные документы выпускаются на A4. Паспортные значения, Ex и модели не подставляются.

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py tools\atx_docs\build_atx_docs.py --out-dir runtime\atx\docs_r1
```
