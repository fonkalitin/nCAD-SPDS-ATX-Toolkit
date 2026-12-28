import copy
import unittest

from audit_issues import audit
from analyze_snapshot import analyze


def marker(obj_id, **values):
    return {"index": {"id": obj_id}, "value": {"markerFields": [
        {"name": key, "value": value} for key, value in values.items()]}}


class AuditTests(unittest.TestCase):
    def test_detects_tampered_and_missing_evidence(self):
        records = [
            marker(1, codeMat1="M1", MaterialPos1Prefix="4", MaterialPos1="10",
                   MatPos1="4.1O", cableFullName="C-X", cabL="15", KIPpos="TE1", wire1="TE1+"),
            marker(2, cableFullName="C-X", cabL="156", CabName="C-X", wire1="TE+"),
        ]
        fresh = analyze(records, "probe.dwg")
        good = audit(records, fresh, indexed_markers=2)
        self.assertEqual(len(good["confirmed"]), 3)
        tampered = copy.deepcopy(fresh)
        tampered["issues"] = [i for i in tampered["issues"] if i["rule_id"] != "C03"]
        next(i for i in tampered["issues"] if i["rule_id"] == "C02")["evidence"]["instrument_markers"][0] = (1, "999")
        result = audit(records, tampered, indexed_markers=2)
        self.assertEqual(len(result["evidence_mismatch"]), 1)
        self.assertEqual(len(result["missing_issues"]), 1)


if __name__ == "__main__":
    unittest.main()
