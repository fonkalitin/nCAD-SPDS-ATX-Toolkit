# Каркас проверки АТХ

Экспертиза комплекта идёт навыком `skills/atx-rd-kit-review/SKILL.md`. Учебный отчёт: `examples/atx-review/svp-sheets/`.

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py tools\atx_review\kit_wording.py examples\atx-review\svp-sheets\findings.json
& $py tools\atx_review\cable_sums.py examples\atx-review\svp-sheets\cable_sums.json
& $py tools\atx_review\render_kit_report.py examples\atx-review\svp-sheets\findings.json --out-dir runtime\atx-review\svp-sheets --cables examples\atx-review\svp-sheets\cable_sums.json
```

Снимок DWG:

```powershell
& $py tools\atx_review\analyze_snapshot.py runtime\validation-probe\marker.jsonl runtime\validation-probe\generated_issues.json --index runtime\validation-probe\index.json
& $py tools\atx_review\build_model.py runtime\validation-probe\marker.jsonl runtime\validation-probe\atx_model_observations.json --index runtime\validation-probe\index.json
& $py tools\atx_review\audit_issues.py runtime\validation-probe\marker.jsonl runtime\validation-probe\generated_issues.json --index runtime\validation-probe\index.json
```

Учебный список замечаний без шифра объекта: `tools/atx_review/examples/probe_issues.json`.

Анализатор реализует `Q07`, `C02`, `C03`. `build_model.py` использует онтологию 7.3 из `knowledge/atx/model/ontology-7.3/`.

Подсветка ошибок в DWG: MCP `spds.review.overlay.sync/focus/clear`. Цвет в файл не записывается.
