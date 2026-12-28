"""Спокойная разметка копии PDF: тонкая рамка и короткая выноска."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

STROKE = (0.58, 0.38, 0.36)
NOTE_FILL = (0.992, 0.988, 0.984)
NOTE_TEXT = (0.32, 0.24, 0.23)
NOTE_W = 122.0
NOTE_H = 22.0
MAX_HIT_W = 0.22
MAX_HIT_H = 0.08
MAX_HITS = 4


def _import_pymupdf():
    try:
        import pymupdf
    except ImportError as exc:
        raise SystemExit(
            "Нужен пакет pymupdf. Установите его в runtime\\nc2-venv или запустите системным Python с PyMuPDF."
        ) from exc
    return pymupdf


def _display_rect(page, frac: list[float]):
    pymupdf = _import_pymupdf()
    x0, y0, x1, y1 = frac
    box = page.rect
    rect = pymupdf.Rect(
        box.width * x0,
        box.height * y0,
        box.width * x1,
        box.height * y1,
    )
    if page.rotation:
        rect = rect * page.derotation_matrix
        rect.normalize()
    return rect


def _display_point(page, x: float, y: float):
    pymupdf = _import_pymupdf()
    point = pymupdf.Point(page.rect.width * x, page.rect.height * y)
    if page.rotation:
        point = point * page.derotation_matrix
    return point


def _search(page, needles: list[str], limit_per_needle: int = 1):
    found = []
    limit_w = page.rect.width * MAX_HIT_W
    limit_h = page.rect.height * MAX_HIT_H
    for needle in needles:
        taken = 0
        for rect in page.search_for(needle):
            if rect.width <= limit_w and rect.height <= limit_h:
                found.append(rect)
                taken += 1
            if taken >= limit_per_needle or len(found) >= MAX_HITS:
                break
        if len(found) >= MAX_HITS:
            return found
    return found


def _mark_rect(page, rect) -> None:
    annot = page.add_rect_annot(rect)
    annot.set_colors(stroke=STROKE)
    annot.set_border(width=0.4)
    annot.set_opacity(0.72)
    annot.update()


def _note_box(page, slot: int, note_at: list[float] | None = None):
    pymupdf = _import_pymupdf()
    width = min(NOTE_W, page.rect.width * 0.16)
    height = NOTE_H
    if note_at:
        x0 = page.rect.width * note_at[0]
        y0 = page.rect.height * note_at[1]
    else:
        x0 = page.rect.width * 0.36
        y0 = page.rect.height * 0.78 + slot * (height + 5.0)
        if y0 + height > page.rect.height * 0.96:
            y0 = page.rect.height * 0.78
    display = pymupdf.Rect(x0, y0, x0 + width, y0 + height)
    if page.rotation:
        box = display * page.derotation_matrix
        box.normalize()
        return box
    return display


def _to_display_point(page, point):
    if page.rotation:
        return point * page.rotation_matrix
    return point


def _from_display_point(page, point):
    if page.rotation:
        return point * page.derotation_matrix
    return point


def _display_box(page, rect):
    box = rect * page.rotation_matrix if page.rotation else rect
    box.normalize()
    return box


def _border_toward(box, x: float, y: float):
    pymupdf = _import_pymupdf()
    cx = (box.x0 + box.x1) / 2
    cy = (box.y0 + box.y1) / 2
    dx = x - cx
    dy = y - cy
    if abs(dx) < 0.1 and abs(dy) < 0.1:
        return pymupdf.Point(cx, box.y0)
    scale_x = ((box.x1 - box.x0) / 2) / abs(dx) if abs(dx) > 0.1 else 1e9
    scale_y = ((box.y1 - box.y0) / 2) / abs(dy) if abs(dy) > 0.1 else 1e9
    scale = min(scale_x, scale_y)
    return pymupdf.Point(cx + dx * scale, cy + dy * scale)


def _draw_leader(page, target, note_box) -> None:
    pymupdf = _import_pymupdf()
    target_d = _display_box(page, target)
    note_d = _display_box(page, note_box)
    if target_d.intersects(note_d):
        return
    tcx = (target_d.x0 + target_d.x1) / 2
    tcy = (target_d.y0 + target_d.y1) / 2
    ncx = (note_d.x0 + note_d.x1) / 2
    ncy = (note_d.y0 + note_d.y1) / 2
    start = _border_toward(target_d, ncx, ncy)
    end = _border_toward(note_d, tcx, tcy)
    line = page.add_line_annot(_from_display_point(page, start), _from_display_point(page, end))
    line.set_colors(stroke=STROKE)
    line.set_border(width=0.35)
    line.set_opacity(0.62)
    line.update()


def _place_note(page, target, text: str, slot: int, note_at: list[float] | None = None) -> None:
    box = _note_box(page, slot, note_at)
    free = page.add_freetext_annot(
        box,
        text,
        fontsize=6.0,
        text_color=NOTE_TEXT,
        fill_color=NOTE_FILL,
        rotate=page.rotation,
    )
    free.set_border(width=0.25)
    free.set_opacity(0.94)
    free.update()
    try:
        page.parent.xref_set_key(free.xref, "C", "[0.62 0.48 0.46]")
    except Exception:
        pass
    _draw_leader(page, target, box)


def apply_marks(pdf_path: Path, marks: list[dict[str, Any]], out_path: Path) -> dict[str, Any]:
    pymupdf = _import_pymupdf()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pdf_path, out_path)
    doc = pymupdf.open(out_path)
    report = {"file": str(out_path), "marks": []}
    slots: dict[int, int] = {}
    for mark in marks:
        page_no = int(mark["page"])
        page = doc[page_no - 1]
        text_rects = (
            _search(page, list(mark["needles"]), int(mark.get("hit_limit", 1)))
            if mark.get("needles")
            else []
        )
        frac_rects = [_display_rect(page, list(item)) for item in mark.get("boxes") or []]
        if mark.get("frac") and not frac_rects:
            frac_rects = [_display_rect(page, list(mark["frac"]))]
        rects = text_rects + frac_rects
        if not rects:
            report["marks"].append({"id": mark.get("id"), "page": page_no, "status": "not_found"})
            continue
        pad = 0.3
        seen = slots.setdefault("_seen", {}).setdefault(page_no, set())
        for rect in rects:
            marked = pymupdf.Rect(rect.x0 - pad, rect.y0 - pad, rect.x1 + pad, rect.y1 + pad)
            key = (round(marked.x0, 1), round(marked.y0, 1), round(marked.x1, 1), round(marked.y1, 1))
            if key in seen:
                continue
            seen.add(key)
            _mark_rect(page, marked)
        slot = slots.get(page_no, 0)
        slots[page_no] = slot + 1
        note = mark.get("note") or mark.get("id") or ""
        _place_note(page, rects[0], note, slot, mark.get("note_at"))
        report["marks"].append(
            {
                "id": mark.get("id"),
                "page": page_no,
                "status": "marked",
                "hits": len(rects),
            }
        )
    doc.saveIncr()
    doc.close()
    return report


def resolve_source(source: str, source_dir: Path | None = None) -> Path:
    path = Path(source)
    if path.is_file():
        return path
    if source_dir is not None:
        candidate = source_dir / path.name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Не найден исходный PDF: {source}")


def apply_job(job_path: Path, out_dir: Path, source_dir: Path | None = None) -> list[dict[str, Any]]:
    job = json.loads(job_path.read_text(encoding="utf-8"))
    reports = []
    for item in job["files"]:
        src = resolve_source(item["source"], source_dir)
        dest = out_dir / item["output"]
        reports.append(apply_marks(src, item["marks"], dest))
    summary = out_dir / "markup_report.json"
    summary.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    return reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Нанести спокойные пометки и выноски на копию PDF")
    parser.add_argument("job")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--source-dir", help="Каталог исходных PDF, если путь в markup.json недоступен")
    args = parser.parse_args(argv)
    reports = apply_job(Path(args.job), Path(args.out_dir), Path(args.source_dir) if args.source_dir else None)
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
