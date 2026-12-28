"""Одна команда: инвентарь, проверка формулировок, отчёт, СУЗ и копии PDF."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cable_sums import compare_cable_sums
from kit_inventory import inventory_dir
from kit_wording import assert_findings
from pdf_markup import apply_job
from render_kit_report import render_bundle
from xlsx_simple import check_xlsx


def run_kit(
    project_dir: Path,
    out_dir: Path,
    source_dir: Path | None = None,
    publish_dir: Path | None = None,
) -> dict:
    findings_path = project_dir / "findings.json"
    cables_path = project_dir / "cable_sums.json"
    markup_path = project_dir / "markup.json"
    findings = json.loads(findings_path.read_text(encoding="utf-8"))
    assert_findings(findings)
    cable_compare = None
    if cables_path.is_file():
        cable_compare = compare_cable_sums(json.loads(cables_path.read_text(encoding="utf-8")))
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = render_bundle(findings_path, out_dir, cables_path if cables_path.is_file() else None)
    xlsx_errors = check_xlsx(paths["xlsx"])
    if xlsx_errors:
        raise SystemExit("СУЗ XLSX не прошёл проверку пакета: " + "; ".join(xlsx_errors))
    inventory = []
    if source_dir is not None:
        inventory = inventory_dir(source_dir)
        (out_dir / "inventory.json").write_text(
            json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    markup_reports = []
    if markup_path.is_file():
        markup_reports = apply_job(markup_path, out_dir, source_dir)
        missing = [
            mark
            for report in markup_reports
            for mark in report["marks"]
            if mark.get("status") != "marked"
        ]
        if missing:
            raise SystemExit("Не все пометки PDF нанесены: " + json.dumps(missing, ensure_ascii=False))
    if publish_dir is not None:
        publish_dir.mkdir(parents=True, exist_ok=True)
        for key in ("html", "csv", "xlsx"):
            target = publish_dir / paths[key].name
            target.write_bytes(paths[key].read_bytes())
    manifest = {
        "project_dir": str(project_dir),
        "out_dir": str(out_dir),
        "html": str(paths["html"]),
        "csv": str(paths["csv"]),
        "xlsx": str(paths["xlsx"]),
        "cable_mismatches": (cable_compare or {}).get("mismatches", []),
        "inventory_files": len(inventory),
        "markup": markup_reports,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Собрать отчёт, СУЗ и размеченные копии PDF комплекта АТХ")
    parser.add_argument("--project-dir", required=True, help="Каталог с findings.json, cable_sums.json и markup.json")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--source-dir", help="Каталог исходных PDF и ИД")
    parser.add_argument("--publish-dir", help="Куда положить эталонные HTML, CSV и XLSX")
    args = parser.parse_args(argv)
    manifest = run_kit(
        Path(args.project_dir),
        Path(args.out_dir),
        Path(args.source_dir) if args.source_dir else None,
        Path(args.publish_dir) if args.publish_dir else None,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
