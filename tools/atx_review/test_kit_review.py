import json
import tempfile
import unittest
from pathlib import Path

from cable_sums import compare_cable_sums
from kit_wording import assert_findings, validate_issue
from render_kit_report import render_bundle
from xlsx_simple import check_xlsx, write_xlsx
import zipfile


def zip_xlsx_styles(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        return archive.read("xl/styles.xml").decode("utf-8")


ROOT = Path(__file__).resolve().parents[2]
ETALON = ROOT / "examples" / "atx-review" / "svp-sheets"


class WordingTests(unittest.TestCase):
    def test_terse_issue_is_rejected(self):
        issue = {
            "id": "СУЗ-11",
            "rule_ids": ["G4"],
            "severity": "средняя",
            "status": "fail",
            "title": "AO 1 против 2",
            "places": ["адресация"],
            "observed": [{"source": "адресация", "value": "1"}],
            "essence": "коротко",
            "why": "нет",
            "recommendation": "исправить",
            "suz": {"where": "адресация", "text": "коротко", "action": "исправить"},
        }
        self.assertTrue(validate_issue(issue))

    def test_public_findings_are_complete(self):
        findings = json.loads((ETALON / "findings.json").read_text(encoding="utf-8"))
        assert_findings(findings)
        blob = json.dumps(findings, ensure_ascii=False)
        self.assertIn("оконцевания", blob)
        self.assertIn("JBAI101", blob)


class CableSumTests(unittest.TestCase):
    def test_scheme_matches_bom_and_soi(self):
        payload = json.loads((ETALON / "cable_sums.json").read_text(encoding="utf-8"))
        result = compare_cable_sums(payload)
        blue = next(row for row in result["rows"] if row["mark"].endswith("2х2х1,0 (Синий)"))
        self.assertEqual(blue["scheme_m"], 470)
        self.assertEqual(blue["bom_m"], 470)
        self.assertEqual(blue["soi_m"], 470)


class RenderTests(unittest.TestCase):
    def test_render_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = render_bundle(ETALON / "findings.json", Path(tmp), ETALON / "cable_sums.json")
            html = paths["html"].read_text(encoding="utf-8")
            self.assertIn("JBAI101", html)
            self.assertIn("оконцевания", html)
            self.assertIn("wrapText", zip_xlsx_styles(paths["xlsx"]))
            self.assertEqual(check_xlsx(paths["xlsx"]), [])
            self.assertTrue(paths["xlsx"].is_file())

    def test_xlsx_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.xlsx"
            write_xlsx(path, ["A", "B"], [["длинный текст для переноса " * 8, "2"]], ["fail"], [18, 12])
            self.assertGreater(path.stat().st_size, 100)
            self.assertIn("wrapText", zip_xlsx_styles(path))
            self.assertEqual(check_xlsx(path), [])


class MarkupTests(unittest.TestCase):
    def test_markup_uses_thin_frame_without_highlight(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("PyMuPDF ставится отдельно по PDF_DEPENDENCY.md")
        from pdf_markup import apply_marks

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src.pdf"
            dest = Path(tmp) / "marked.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=400, height=300)
            page.insert_text((40, 80), "LS201")
            doc.save(src)
            doc.close()
            report = apply_marks(
                src,
                [{"id": "СУЗ-01", "page": 1, "needles": ["LS201"], "note": "СУЗ-01. Тег на схеме.", "note_at": [0.40, 0.55]}],
                dest,
            )
            self.assertEqual(report["marks"][0]["status"], "marked")
            marked = pymupdf.open(dest)
            kinds = []
            width = None
            for annot in marked[0].annots():
                kind = annot.type[1]
                kinds.append(kind)
                if kind == "Square":
                    width = annot.border.get("width")
            marked.close()
            self.assertIn("Square", kinds)
            self.assertIn("FreeText", kinds)
            self.assertNotIn("Highlight", kinds)
            self.assertLessEqual(width, 0.45)


if __name__ == "__main__":
    unittest.main()
