import unittest

from analyze_snapshot import analyze


def marker(obj_id, **values):
    return {"index": {"id": obj_id}, "value": {"markerFields": [
        {"name": key, "value": value} for key, value in values.items()]}}


class AnalyzerTests(unittest.TestCase):
    def test_cross_marker_semantics_and_position(self):
        records = [
            marker(1, codeMat1="M1", MaterialPos1Prefix="4", MaterialPos1="10",
                   MatPos1="4.1O", MaterialPos1AndSep="4.1O", cableFullName="C-X",
                   cabL="15", KIPpos="TE1", wire1="TE1+"),
            marker(2, cableFullName="C-X", cabL="156", CabName="C-X", wire1="TE+"),
        ]
        issues = analyze(records, "probe.dwg")["issues"]
        self.assertEqual({i["rule_id"] for i in issues}, {"Q07", "C02", "C03"})
        self.assertEqual(next(i for i in issues if i["rule_id"] == "C02")["object_ids"], [1, 2])
        self.assertEqual(next(i for i in issues if i["rule_id"] == "C03")["status"], "needs_review")


if __name__ == "__main__":
    unittest.main()
