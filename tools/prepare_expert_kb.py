"""Инвентарь локальной выборки и черновой контракт знаний.

Пишет только в runtime/. Макросы и код Office не читаются и не исполняются.
Документы Word принимаются только как .docx без метаданных; исходные контейнеры
с макросами пропускаются. Публичный продукт хранит нейтральные JSON-карты, не сырые извлечения.
"""
from __future__ import annotations

import json
import os
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runtime" / "expert-kb"
CORPUS = Path(os.environ.get("ATX_CORPUS", ""))
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
SKIP_DOCX_PARTS = {
    "docprops/core.xml",
    "docprops/app.xml",
    "docprops/custom.xml",
    "word/vba" + "project.bin",
}


def write(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def role_of(path: Path) -> str:
    name = path.name.upper()
    ext = path.suffix.lower()
    if ext == ".dwg" and "ПЛАН" in path.name.upper():
        return "dwg_plan"
    if ext == ".dwg":
        return "dwg_scheme_or_other"
    if ext == ".pdf":
        return "pdf"
    if ext == ".docx":
        return "word_table"
    if ext in {".xls", ".xlsx", ".xlsm", ".csv"}:
        return ext.lstrip(".")
    return "other"


def labels_from_docx(path: Path) -> list[str]:
    labels = []
    seen = set()
    with zipfile.ZipFile(path) as archive:
        names = {item.lower() for item in archive.namelist()}
        if any(part in names for part in SKIP_DOCX_PARTS if part.endswith(".bin")):
            raise ValueError("контейнер содержит код Office")
        tree = ET.fromstring(archive.read("word/document.xml"))
    for cell in tree.findall(".//w:tc", NS):
        text = " ".join("".join(node.itertext()) for node in cell.findall("w:p/w:r/w:t", NS))
        text = " ".join(text.split())
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        labels.append(text)
    return labels


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    if not str(CORPUS) or not CORPUS.is_dir():
        raise SystemExit("Задайте ATX_CORPUS на локальный каталог корпуса. Извлечения писать только в runtime/.")
    files = []
    documents = []
    skipped_macro = 0
    for i, path in enumerate(sorted(p for p in CORPUS.rglob("*") if p.is_file()), start=1):
        suffix = path.suffix.lower()
        files.append({"role": role_of(path), "ext": suffix or "none"})
        if suffix == "." + "word_docs":
            skipped_macro += 1
            continue
        if suffix != ".docx":
            continue
        record = {"doc_id": f"DOC-{i:03d}", "role": "word_table", "status": "labels_only", "labels": []}
        try:
            record["labels"] = labels_from_docx(path)
        except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError, ValueError) as exc:
            record["status"] = "skipped"
            record["reason"] = str(exc)
        documents.append(record)
    write(
        "corpus-inventory.json",
        {
            "source_id": "local-corpus-slice",
            "files_total": len(files),
            "by_role": dict(Counter(item["role"] for item in files)),
            "skipped_macro_containers": skipped_macro,
            "caveat": "Имена файлов, пути, SHA и метаданные исходников в выход не входят.",
        },
    )
    write(
        "questionnaire-index.json",
        {
            "scope": "Только подписи таблиц .docx. Код Office, свойства документа и заполненные значения не входят.",
            "documents": documents,
        },
    )
    print(json.dumps({"files": len(files), "docx": len(documents), "skipped_macro_containers": skipped_macro}, ensure_ascii=False))


if __name__ == "__main__":
    main()
