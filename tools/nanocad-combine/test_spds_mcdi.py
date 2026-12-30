import tempfile
import unittest
from pathlib import Path

import spds_mcdi


class FakePost:
    def __init__(self):
        self.calls = []

    def __call__(self, route, payload):
        self.calls.append((route, payload))
        return {"ok": True, "value": {"route": route, "payload": payload}}


class SpdsMcdiToolsTests(unittest.TestCase):
    def test_tool_catalog(self):
        names = {tool["name"] for tool in spds_mcdi.TOOLS}
        self.assertEqual(names, {"mcdi.import", "mcdi.export"})
        for tool in spds_mcdi.TOOLS:
            self.assertEqual(tool["inputSchema"]["type"], "object")
        self.assertEqual(spds_mcdi.WRITE_TOOLS, {"mcdi.import", "mcdi.export"})

    def test_import_requires_confirm_and_database_confirmation(self):
        post = FakePost()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.mcdi"
            path.write_bytes(b"mcdi")
            with self.assertRaisesRegex(ValueError, "confirm=true"):
                spds_mcdi.call_tool("mcdi.import", {"path": str(path), "confirmDatabase": True}, post)
            with self.assertRaisesRegex(ValueError, "confirmDatabase=true"):
                spds_mcdi.call_tool("mcdi.import", {"path": str(path), "confirm": True}, post)
        self.assertEqual(post.calls, [])

    def test_import_payload_and_path_validation(self):
        post = FakePost()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.mcdi"
            path.write_bytes(b"mcdi")
            result, wrote = spds_mcdi.call_tool("mcdi.import", {
                "path": str(path), "folder": "Тест/Папка", "createFolder": False,
                "confirm": True, "confirmDatabase": True,
            }, post)
            self.assertTrue(wrote)
            self.assertTrue(result["ok"])
            route, payload = post.calls[0]
            self.assertEqual(route, "spdsDbImportMcdi")
            self.assertEqual(payload["path"], str(path))
            self.assertEqual(payload["folder"], "Тест/Папка")
            self.assertFalse(payload["createFolder"])
            self.assertIs(payload["confirmDatabase"], True)
            with self.assertRaisesRegex(ValueError, "mcdi"):
                spds_mcdi.call_tool("mcdi.import", {
                    "path": str(Path(temp) / "x.txt"), "confirm": True, "confirmDatabase": True,
                }, post)
            with self.assertRaisesRegex(ValueError, "not found"):
                spds_mcdi.call_tool("mcdi.import", {
                    "path": str(Path(temp) / "missing.mcdi"), "confirm": True, "confirmDatabase": True,
                }, post)

    def test_export_requires_confirm_and_builds_payload(self):
        post = FakePost()
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "out.mcdi"
            with self.assertRaisesRegex(ValueError, "confirm=true"):
                spds_mcdi.call_tool("mcdi.export", {"mcsuid": 5867240038996249724, "path": str(target)}, post)
            result, wrote = spds_mcdi.call_tool("mcdi.export", {
                "mcsuid": 5867240038996249724, "path": str(target), "overwrite": True, "confirm": True,
            }, post)
            self.assertTrue(wrote)
            self.assertTrue(result["ok"])
            route, payload = post.calls[0]
            self.assertEqual(route, "spdsDbExportMcdi")
            self.assertEqual(payload["mcsuid"], 5867240038996249724)
            self.assertEqual(payload["path"], str(target))
            self.assertIs(payload["overwrite"], True)
            with self.assertRaisesRegex(ValueError, "mcsuid"):
                spds_mcdi.call_tool("mcdi.export", {"mcsuid": 0, "path": str(target), "confirm": True}, post)
            with self.assertRaisesRegex(ValueError, "mcdi"):
                spds_mcdi.call_tool("mcdi.export", {"mcsuid": 1, "path": str(Path(temp) / "x.txt"), "confirm": True}, post)
            with self.assertRaisesRegex(ValueError, "directory"):
                spds_mcdi.call_tool("mcdi.export", {
                    "mcsuid": 1, "path": str(Path(temp) / "missing" / "x.mcdi"), "confirm": True,
                }, post)


if __name__ == "__main__":
    unittest.main()
