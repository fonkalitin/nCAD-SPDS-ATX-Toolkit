# Обезличенный эталон экспертизы комплекта

Этот каталог хранит учебные замечания комплекта DEMO: места, оба значения, суть, причину и рекомендацию.

Находки учебного комплекта не становятся нормой для другого объекта. Исходные PDF, шифр и заполненные имена документов сюда не входят.

Рядом лежат обезличенные `findings.json`, `cable_sums.json`, `SUZ_DEMO.csv`, `SUZ_DEMO.xlsx` и цветной отчёт. Метаданные книги сняты.

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py tools\atx_review\kit_wording.py knowledge\atx\etalon\rd-kit-review\demo\findings.json
& $py tools\atx_review\cable_sums.py knowledge\atx\etalon\rd-kit-review\demo\cable_sums.json
& $py tools\atx_review\render_kit_report.py knowledge\atx\etalon\rd-kit-review\demo\findings.json --out-dir runtime\atx-review\demo --cables knowledge\atx\etalon\rd-kit-review\demo\cable_sums.json
```
