"""Сборка цветного отчёта комплекта АТХ и таблицы СУЗ из структурированных замечаний."""
from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from pathlib import Path

from cable_sums import compare_cable_sums
from doc_refs import CSS as DOC_CSS
from doc_refs import legend_html, mark_html
from kit_wording import assert_findings
from xlsx_simple import write_xlsx

SUZ_HEADERS = [
    "№",
    "Статус",
    "Где смотреть",
    "Суть замечания",
    "Что сделать",
    "Учёт",
]
SUZ_WIDTHS = [12, 16, 28, 62, 36, 14]


def load_findings(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def suz_rows(findings: dict) -> list[list[str]]:
    rows = []
    for issue in findings["issues"]:
        suz = issue.get("suz") or {}
        rows.append(
            [
                issue["id"],
                issue["status"],
                suz.get("where") or "; ".join(issue["places"]),
                suz.get("text") or issue["essence"],
                suz.get("action") or issue["recommendation"],
                issue.get("tracking", "открыто"),
            ]
        )
    return rows


def write_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(SUZ_HEADERS)
        writer.writerows(rows)


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def render_html(findings: dict, cable_compare: dict | None) -> str:
    counts = {}
    for issue in findings["issues"]:
        counts[issue["status"]] = counts.get(issue["status"], 0) + 1
    parts = [
        "<!DOCTYPE html>",
        '<html lang="ru"><head><meta charset="utf-8">',
        f"<title>{_e(findings['title'])}</title>",
        "<style>",
        ':root { --ink:#1b1f24; --muted:#5c6770; --line:#d5dbe1; --bg:#f6f7f9; }',
        'body { font-family: "Segoe UI", Arial, sans-serif; color: var(--ink); margin: 0; background: var(--bg); }',
        "main { max-width: 1180px; margin: 0 auto; padding: 28px 32px 64px; background: #fff; }",
        "h1 { font-size: 26px; margin: 0 0 8px; } h2 { font-size: 20px; margin: 32px 0 10px; border-bottom: 2px solid #243447; padding-bottom: 4px; }",
        "h3 { font-size: 16px; margin: 22px 0 8px; } p, li { line-height: 1.45; }",
        ".meta { color: var(--muted); margin-bottom: 18px; }",
        ".banner { padding: 12px 14px; border-radius: 6px; margin: 14px 0 18px; }",
        ".banner.fail { background: #fde8e8; border-left: 6px solid #c62828; }",
        "table { border-collapse: collapse; width: 100%; margin: 10px 0 18px; font-size: 13.5px; table-layout: fixed; }",
        "th, td { border: 1px solid var(--line); padding: 7px 8px; vertical-align: top; text-align: left; white-space: normal; overflow-wrap: anywhere; word-wrap: break-word; hyphens: auto; }",
        "th { background: #243447; color: #fff; font-weight: 600; }",
        "table.suz { font-size: 13px; }",
        "table.suz col.c-id { width: 8%; } table.suz col.c-st { width: 11%; } table.suz col.c-wh { width: 20%; }",
        "table.suz col.c-tx { width: 36%; } table.suz col.c-ac { width: 18%; } table.suz col.c-tr { width: 7%; }",
        ".fail { background: #f8d0d0; } .needs_review { background: #ffe2b8; } .pass { background: #d7efd4; }",
        ".not_evaluated { background: #e6e8eb; } .not_applicable { background: #d6e6f7; }",
        ".legend span { display: inline-block; padding: 3px 8px; margin: 0 6px 6px 0; border: 1px solid var(--line); border-radius: 4px; font-size: 12.5px; }",
        "code { font-family: Consolas, monospace; font-size: 12.5px; } .small { font-size: 12.5px; color: var(--muted); }",
        DOC_CSS,
        "@media print { body { background: #fff; } main { padding: 0; } .doc { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }",
        "</style></head><body><main>",
        f"<h1>{_e(findings['title'])}</h1>",
        f"<p class=\"meta\">{mark_html(findings['subtitle'])}</p>",
        f"<div class=\"banner fail\"><strong>Вердикт.</strong> {mark_html(findings['verdict'])}</div>",
        legend_html(),
        '<div class="legend">',
        '<span class="fail">fail — подтверждённое противоречие</span>',
        '<span class="needs_review">needs_review — нужен эксперт</span>',
        '<span class="pass">pass — сверка сошлась</span>',
        '<span class="not_evaluated">not_evaluated — данных недостаточно</span>',
        '<span class="not_applicable">not_applicable — правило не применимо</span>',
        "</div>",
        "<p>Открытые статусы замечаний: "
        + ", ".join(f"{key} {value}" for key, value in sorted(counts.items()))
        + ".</p>",
    ]
    def add_section(section: dict) -> None:
        parts.append(f"<h2>{_e(section['title'])}</h2>")
        for paragraph in section.get("paragraphs") or []:
            parts.append(f"<p>{mark_html(paragraph)}</p>")
        if section.get("table"):
            table = section["table"]
            parts.append("<table><tr>" + "".join(f"<th>{_e(col)}</th>" for col in table["headers"]) + "</tr>")
            for row in table["rows"]:
                status = row[-1] if table.get("status_column") else ""
                css = f' class="{_e(status)}"' if status in {"fail", "needs_review", "pass", "not_evaluated", "not_applicable"} else ""
                parts.append(f"<tr{css}>" + "".join(f"<td>{mark_html(cell)}</td>" for cell in row) + "</tr>")
            parts.append("</table>")

    sections = findings.get("sections") or []
    early = [section for section in sections if str(section.get("title", "")).startswith(("1.", "2."))]
    late = [section for section in sections if section not in early]
    for section in early:
        add_section(section)

    parts.append("<h2>3. Подтверждённые и открытые замечания</h2>")
    for issue in findings["issues"]:
        parts.append(f"<h3>{_e(issue['id'])}. {mark_html(issue['title'])}</h3>")
        parts.append("<p>Где смотреть: " + mark_html("; ".join(issue["places"])) + ".</p>")
        parts.append("<table><tr><th>Источник</th><th>Что записано</th></tr>")
        for item in issue["observed"]:
            parts.append(
                f"<tr class=\"{_e(issue['status'])}\"><td>{mark_html(item['source'])}</td><td>{mark_html(item['value'])}</td></tr>"
            )
        parts.append("</table>")
        parts.append(f"<p>{mark_html(issue['essence'])}</p>")
        parts.append(f"<p><strong>Почему это важно.</strong> {mark_html(issue['why'])}</p>")
        parts.append(f"<p><strong>Рекомендация.</strong> {mark_html(issue['recommendation'])}</p>")
        parts.append(
            f"<p class=\"small\">Правила: {_e(', '.join(issue['rule_ids']))}. Статус: <strong>{_e(issue['status'])}</strong>.</p>"
        )

    late_before = [section for section in late if not str(section.get("title", "")).startswith("8.")]
    late_after = [section for section in late if str(section.get("title", "")).startswith("8.")]
    for section in late_before:
        add_section(section)

    if cable_compare:
        parts.append("<h2>7. Тройная сверка длин кабеля</h2>")
        parts.append(
            f"<p>{mark_html('Длины сложены отдельно по схемам и по перечням листов, затем оба ряда сравнены со сводной спецификацией. Совпадение спецификации со схемами не закрывает ошибку перечня листа.')}</p>"
        )
        parts.append("<table><tr><th>Марка</th><th>Схемы, м</th><th>Перечни листов, м</th><th>СО, м</th><th>Статус</th></tr>")
        for row in cable_compare["rows"]:
            ok = row["scheme_eq_soi"] and row["bom_eq_soi"] and row["scheme_eq_bom"]
            status = "pass" if ok else "fail"
            parts.append(
                "<tr class=\"{status}\"><td>{mark}</td><td>{scheme}</td><td>{bom}</td><td>{soi}</td><td>{status}</td></tr>".format(
                    status=status,
                    mark=mark_html(row["mark"]),
                    scheme=_e(row["scheme_m"]),
                    bom=_e(row["bom_m"]),
                    soi=_e(row["soi_m"]),
                )
            )
        parts.append("</table>")

    for section in late_after:
        add_section(section)

    parts.append("<h2>9. Справка учёта замечаний (СУЗ)</h2>")
    parts.append(
        f"<p>{mark_html('Таблица сжата для чтения: место, суть и действие. Подробные пары значений остаются в разделе 3. Красные пометки на копиях PDF повторяют те же номера СУЗ.')}</p>"
    )
    parts.append('<table class="suz"><colgroup><col class="c-id"><col class="c-st"><col class="c-wh"><col class="c-tx"><col class="c-ac"><col class="c-tr"></colgroup>')
    parts.append("<tr>" + "".join(f"<th>{_e(col)}</th>" for col in SUZ_HEADERS) + "</tr>")
    for issue, row in zip(findings["issues"], suz_rows(findings)):
        parts.append(
            f"<tr class=\"{_e(issue['status'])}\">"
            + "".join(
                f"<td>{mark_html(cell) if idx in {2, 3, 4} else _e(cell)}</td>"
                for idx, cell in enumerate(row)
            )
            + "</tr>"
        )
    parts.append("</table>")

    if findings.get("remediation"):
        parts.append("<h2>10. Рекомендуемый порядок устранения</h2><ol>")
        for step in findings["remediation"]:
            parts.append(f"<li>{mark_html(step)}</li>")
        parts.append("</ol>")
    parts.append(
        '<p class="small">Отчёт не является разрешением на монтаж и не заменяет решение ГИПа. Цвет строк — разметка заключения, в исходные PDF и DWG не записывался. Каждое замечание сформулировано полным текстом: место, оба значения, причина и действие.</p>'
    )
    parts.append("</main></body></html>")
    return "\n".join(parts)


def render_bundle(findings_path: Path, out_dir: Path, cable_path: Path | None = None) -> dict[str, Path]:
    findings = load_findings(findings_path)
    assert_findings(findings)
    cable_compare = None
    if cable_path:
        cable_compare = compare_cable_sums(json.loads(cable_path.read_text(encoding="utf-8")))
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = findings.get("output_stem") or "kit_review"
    html_path = out_dir / f"{stem}.html"
    csv_path = out_dir / f"SUZ_{findings.get('project_id', 'kit')}.csv"
    xlsx_path = out_dir / f"SUZ_{findings.get('project_id', 'kit')}.xlsx"
    html_path.write_text(render_html(findings, cable_compare), encoding="utf-8")
    rows = suz_rows(findings)
    write_csv(csv_path, rows)
    write_xlsx(xlsx_path, SUZ_HEADERS, rows, [issue["status"] for issue in findings["issues"]], SUZ_WIDTHS)
    return {"html": html_path, "csv": csv_path, "xlsx": xlsx_path}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Собрать цветной отчёт комплекта и СУЗ")
    parser.add_argument("findings")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--cables")
    args = parser.parse_args(argv)
    paths = render_bundle(Path(args.findings), Path(args.out_dir), Path(args.cables) if args.cables else None)
    print(json.dumps({key: str(path) for key, path in paths.items()}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
