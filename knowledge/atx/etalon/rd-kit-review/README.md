# Схема проверки и учебный отчёт

Этот каталог хранит порядок проверки комплекта. Учебный отчёт и СУЗ по трём листам генерации лежат в `examples/atx-review/svp-sheets/`.

Находки учебного примера не становятся нормой для другого объекта.

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py tools\atx_review\kit_wording.py examples\atx-review\svp-sheets\findings.json
& $py tools\atx_review\cable_sums.py examples\atx-review\svp-sheets\cable_sums.json
& $py tools\atx_review\render_kit_report.py examples\atx-review\svp-sheets\findings.json --out-dir runtime\atx-review\svp-sheets --cables examples\atx-review\svp-sheets\cable_sums.json
```
