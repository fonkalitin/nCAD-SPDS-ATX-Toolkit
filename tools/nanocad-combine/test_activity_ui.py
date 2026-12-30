import json
import tempfile
import unittest
from pathlib import Path

from activity_ui import backend_of, describe_tool, read_tail_events, row_from_event, tool_kind


class ActivityUiTests(unittest.TestCase):
    def test_explicit_names_and_write_kind(self):
        self.assertEqual(describe_tool("svp__book.build"), "Сборка книги СВП")
        self.assertEqual(tool_kind("svp__book.build"), "write")
        self.assertEqual(tool_kind("spds__drawing.table.create"), "write")
        self.assertEqual(tool_kind("spds__snapshot.restore"), "write")
        self.assertEqual(tool_kind("spds__snapshot.export"), "read")
        self.assertEqual(tool_kind("spds__mcdi.import"), "write")
        self.assertEqual(tool_kind("spds__mcdi.export"), "write")
        self.assertEqual(describe_tool("spds__mcdi.import"), "Импорт MCDI в БД СПДС")
        self.assertEqual(describe_tool("spds__snapshot.inspect"), "Чтение JSON-снимка БД СПДС")
        self.assertEqual(tool_kind("cad__nanocad.get_status"), "read")
        self.assertIn("таблиц", describe_tool("spds__drawing.table.create").lower())
        self.assertEqual(backend_of("svp__book.build"), "svp")

    def test_tail_keeps_complete_recent_events(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.jsonl"
            lines = [
                {"event": "heartbeat", "session": "a", "time": 1},
                {"event": "call", "session": "a", "id": "1", "tool": "cad__nanocad.query_objects", "time": 2},
                {"event": "finish", "session": "a", "id": "1", "tool": "cad__nanocad.query_objects", "time": 3, "duration": 0.2},
            ]
            path.write_text("".join(json.dumps(item) + "\n" for item in lines), encoding="utf-8")
            events, offset = read_tail_events(path, max_bytes=160)
            self.assertGreater(offset, 0)
            self.assertTrue(events)
            self.assertEqual(events[-1]["event"], "finish")
            self.assertTrue(all("event" in item for item in events))

    def test_rows_keep_explicit_tool_name(self):
        row = row_from_event({
            "event": "call",
            "tool": "spds__drawing.table.create",
            "time": 1_700_000_000,
        })
        self.assertEqual(row["tool"], "spds__drawing.table.create")
        self.assertEqual(row["badge"], "ЗАПИСЬ")
        self.assertEqual(row["kind"], "write")


if __name__ == "__main__":
    unittest.main()
