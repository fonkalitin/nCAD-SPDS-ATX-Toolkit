import unittest

from review_state import decide, merge
from workflow import unresolved_ids


def sample():
    return {"document_name": "probe.dwg", "issues": [
        {"id": "C02-C-1", "rule_id": "C02", "status": "needs_review", "title": "length",
         "object_ids": [10, 11], "evidence": {"lengths": [10, 12]}}
    ]}


class ReviewStateTests(unittest.TestCase):
    def test_decision_survives_same_evidence_and_removes_red(self):
        old = decide(sample(), "C02-C-1", "resolved", "engineer", "route length confirmed")
        new = merge(sample(), old)
        self.assertEqual(new["issues"][0]["status"], "resolved")
        self.assertEqual(unresolved_ids(new), [])
        self.assertEqual(new["issues"][0]["decision"]["reason"], "route length confirmed")

    def test_changed_evidence_reopens_decision(self):
        old = decide(sample(), "C02-C-1", "resolved", "engineer", "was correct")
        fresh = sample()
        fresh["issues"][0]["evidence"]["lengths"] = [10, 15]
        new = merge(fresh, old)
        self.assertEqual(new["issues"][0]["status"], "needs_review")
        self.assertEqual(new["issues"][0]["history"][-1]["event"], "evidence_changed")
        self.assertEqual(unresolved_ids(new), [10, 11])

    def test_missing_issue_is_archived(self):
        old = sample()
        new = merge({"document_name": "probe.dwg", "issues": []}, old)
        self.assertEqual(new["issues"], [])
        self.assertEqual(new["archived_issues"][0]["archive_reason"], "not_reproduced_in_new_snapshot")

    def test_different_document_rejected(self):
        with self.assertRaisesRegex(ValueError, "different documents"):
            merge(sample(), {"document_name": "other.dwg", "issues": []})


if __name__ == "__main__":
    unittest.main()
