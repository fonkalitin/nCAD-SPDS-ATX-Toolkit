import json
import tempfile
import unittest
from pathlib import Path

from workflow import focus, load_issues, sync, unresolved_ids


class FakeApi:
    def __init__(self):
        self.calls = []

    def require_document(self, expected):
        self.calls.append(("document", expected))

    def call(self, route, payload):
        self.calls.append((route, payload))
        return {"marked": len(payload["ids"])}


class WorkflowTests(unittest.TestCase):
    def test_only_unresolved_objects_are_marked_and_focus_is_scoped(self):
        data = {"document_name": "probe.dwg", "issues": [
            {"id": "a", "status": "open", "object_ids": [2, 1]},
            {"id": "b", "status": "collision", "object_ids": [2, 3]},
            {"id": "c", "status": "resolved", "object_ids": [4]},
        ]}
        api = FakeApi()
        self.assertEqual(unresolved_ids(data), [1, 2, 3])
        self.assertEqual(sync(data, api), {"marked": 3})
        focus(data, "a", api)
        self.assertEqual(api.calls, [
            ("document", "probe.dwg"),
            ("reviewOverlaySync", {"ids": [1, 2, 3], "document": "probe.dwg"}),
            ("document", "probe.dwg"),
            ("reviewOverlayFocus", {"ids": [2, 1], "document": "probe.dwg"}),
        ])

    def test_rejects_duplicate_issue_ids(self):
        data = {"document_name": "probe.dwg", "issues": [
            {"id": "a", "status": "open", "object_ids": [1]},
            {"id": "a", "status": "open", "object_ids": [2]},
        ]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "issues.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate issue id"):
                load_issues(path)


if __name__ == "__main__":
    unittest.main()
