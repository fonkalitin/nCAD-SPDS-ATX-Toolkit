# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.check_product_docs import run_check


class CheckProductDocsTest(unittest.TestCase):
    def test_broken_markdown_link_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("[нет](missing.md)\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(len(report["failures"]), 1)
            self.assertEqual(report["failures"][0]["target"], "missing.md")

    def test_external_url_is_not_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "[сайт](https://example.com/docs)\n", encoding="utf-8"
            )
            report = run_check(root)
            self.assertEqual(report["failures"], [])

    def test_runtime_and_template_inline_paths_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "Снимок `runtime/projects/<id>/work/a.json` и команда `python tools/x.py`.\n",
                encoding="utf-8",
            )
            report = run_check(root)
            self.assertEqual(report["failures"], [])

    def test_existing_relative_link_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "INDEX.md").write_text("ok\n", encoding="utf-8")
            (root / "README.md").write_text("[индекс](docs/INDEX.md)\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(report["failures"], [])

    def test_broken_inline_path_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("Файл `docs/missing.md`.\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(len(report["failures"]), 1)
            self.assertEqual(report["failures"][0]["kind"], "inline")

    def test_document_number_shorthand_is_not_a_file_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("См. `docs/22`.\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(report["failures"], [])

    def test_http_and_mcp_names_are_not_file_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "Маршрут `/health`, MCP `tools/list` и `tools/call`.\n",
                encoding="utf-8",
            )
            report = run_check(root)
            self.assertEqual(report["failures"], [])

    def test_unresolved_temp_root_matches_resolved_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("[нет](missing.md)\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(report["files"], 1)
            self.assertEqual(report["failures"][0]["file"], "README.md")

    def test_checkout_under_runtime_directory_is_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "runtime" / "toolkit"
            root.mkdir(parents=True)
            (root / "README.md").write_text("[сайт](https://example.com/docs)\n", encoding="utf-8")
            report = run_check(root)
            self.assertEqual(report["files"], 1)
            self.assertEqual(report["failures"], [])


if __name__ == "__main__":
    unittest.main()
