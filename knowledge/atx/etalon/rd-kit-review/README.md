# Схема проверки и учебный отчёт

Этот каталог хранит порядок проверки комплекта. Обезличенный эталон формулировок лежит в `demo/`. Учебный отчёт и СУЗ по трём листам генерации лежат в `examples/atx-review/svp-sheets/`. Отчёт учебного комплекта — `examples/atx-review/demo-kit/`.

Находки учебного примера не становятся нормой для другого объекта.

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py tools\atx_review\kit_wording.py knowledge\atx\etalon\rd-kit-review\demo\findings.json
& $py tools\atx_review\cable_sums.py knowledge\atx\etalon\rd-kit-review\demo\cable_sums.json
& $py tools\atx_review\render_kit_report.py examples\atx-review\demo-kit\findings.json --out-dir examples\atx-review\demo-kit --cables examples\atx-review\demo-kit\cable_sums.json
```
