# -*- coding: utf-8 -*-
import os
import re
import unittest
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(
    r"ПКБ|PKB|Газпром|ГПН|Технопарк|Gazprom|ОНПЗ|KIPExpert|"
    r"2012-01900|222994|20237|"
    r"Резервуар №|Гидрозатвор Г-1|ПНМ[12]|Н-218|\b0301\b|"
    r"C:\\\\Users|C:/Users|D:\\\\_WORK|D:/_WORK|vbaProject|20285|20431|20543|"
    r"служебная_книга|"
    r"_MAIN_FullStack_|PROM_PROEKTOR|ПромПроектор|PROMPROEKTOR|PromProektor",
    re.I,
)
SCAN_DIRS = ("knowledge", "docs", "skills", "examples", "tools")
TEXT_EXT = {".md", ".json", ".py", ".txt", ".csv", ".xml", ".yml", ".dxf", ".html"}
SKIP_PARTS = {"upstream", "vendor", ".git", "__pycache__", "runtime"}


def relative_parts(path: Path) -> tuple[str, ...]:
    resolved = path.resolve()
    root = ROOT.resolve()
    try:
        return resolved.relative_to(root).parts
    except ValueError:
        return Path(os.path.relpath(resolved, root)).parts


class PublicHygieneTest(unittest.TestCase):
    def test_hygiene_scan_is_relative_to_repository_root(self):
        scanned = 0
        for path in (ROOT / "knowledge").rglob("*.md"):
            if any(part in SKIP_PARTS for part in relative_parts(path)):
                continue
            scanned += 1
        self.assertGreater(scanned, 10)

    def test_public_tree_has_no_customer_or_template_identifiers(self):
        hits = []
        for folder in SCAN_DIRS:
            base = ROOT / folder
            if not base.exists():
                continue
            for path in base.rglob("*"):
                if not path.is_file() or path.suffix.lower() not in TEXT_EXT:
                    continue
                if any(part in SKIP_PARTS for part in relative_parts(path)):
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                match = FORBIDDEN.search(text)
                if match:
                    hits.append(f"{path.relative_to(ROOT)}: {match.group(0)}")
        self.assertEqual(hits, [])

    def test_public_sources_have_no_neighbor_sdk_paths(self):
        banned = re.compile(
            r"_MAIN_FullStack_|PROM_PROEKTOR|ПромПроектор|PROMPROEKTOR|PromProektor|"
            r"SDK 26\.0[/\\]include-x6",
            re.I,
        )
        hits = []
        skip = {".git", "__pycache__", "runtime"}
        exts = {".md", ".json", ".py", ".txt", ".csv", ".xml", ".yml", ".cs", ".csproj", ".ps1", ".props", ".targets"}
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in exts:
                continue
            if any(part in skip for part in relative_parts(path)):
                continue
            if path.name == "test_public_hygiene.py":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            match = banned.search(text)
            if match:
                hits.append(f"{path.relative_to(ROOT)}: {match.group(0)}")
        self.assertEqual(hits, [])

    def test_public_tree_has_no_macro_containers(self):
        found = [str(path.relative_to(ROOT)) for path in ROOT.rglob("*" + ".docm") if ".git" not in path.parts]
        self.assertEqual(found, [])

    def test_office_examples_have_no_metadata_or_macros(self):
        bad = []
        for path in (ROOT / "examples").rglob("*"):
            if path.suffix.lower() not in {".docx", ".xlsx"}:
                continue
            with zipfile.ZipFile(path) as archive:
                names = [name.replace("\\", "/").lower() for name in archive.namelist()]
            leftovers = [
                name
                for name in names
                if name.startswith("docprops/")
                or name.startswith("customxml/")
                or name.endswith("vbaproject.bin")
                or "printersettings" in name
            ]
            if leftovers:
                bad.append(f"{path.relative_to(ROOT)}: {leftovers}")
        self.assertEqual(bad, [])

    def test_dxf_examples_have_no_author_or_guid_metadata(self):
        bad = []
        for path in (ROOT / "examples").rglob("*.dxf"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            last = re.search(r"\$LASTSAVEDBY\n\s*1\n(.*)\n", text)
            if last and last.group(1).strip():
                bad.append(f"{path.name}: LASTSAVEDBY")
            if re.search(r"\$FINGERPRINTGUID\n\s*2\n(?!\{00000000-0000-0000-0000-000000000000\})", text):
                bad.append(f"{path.name}: FINGERPRINTGUID")
            if re.search(r"\$TDCREATE\n\s*40\n(?!0\.0)", text):
                bad.append(f"{path.name}: TDCREATE")
        self.assertEqual(bad, [])

    def test_png_examples_have_no_text_metadata(self):
        bad = []
        for path in (ROOT / "examples").rglob("*.png"):
            with Image.open(path) as image:
                info = {key: value for key, value in image.info.items() if key.lower() not in {"dpi"}}
            if info:
                bad.append(f"{path.relative_to(ROOT)}: {sorted(info)}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
