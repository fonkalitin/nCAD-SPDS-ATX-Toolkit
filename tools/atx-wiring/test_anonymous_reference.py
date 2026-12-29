import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "knowledge/atx/reference/external-wiring-v1"


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.ref = json.loads((ROOT / "reference.json").read_text(encoding="utf-8-sig"))
        self.geo = json.loads((ROOT / "geometry.json").read_text(encoding="utf-8-sig"))

    def test_local_ids_and_regions(self):
        ids = [g["id"] for g in self.geo]
        self.assertEqual(len(ids), len(set(ids)))
        regions = {r["id"] for r in self.ref["regions"]}
        self.assertTrue(all(g["region"] in regions for g in self.geo))
        self.assertTrue(all("handle" not in g and "ref" not in g for g in self.geo))

    def test_graph(self):
        nodes = {n["id"] for n in self.ref["nodes"]}
        self.assertEqual(len(self.ref["edges"]), 6)
        for edge in self.ref["edges"]:
            self.assertIn(edge["from"], nodes)
            self.assertIn(edge["to"], nodes)
            self.assertIsNone(edge["length_m"])
            self.assertEqual(edge["evidence_status"], "illustrative")
        self.assertEqual(self.ref["shield_pe_fe"]["status"], "unknown")

    def test_no_project_identifiers(self):
        text = (ROOT / "geometry.json").read_text(encoding="utf-8-sig")
        for value in ("2012-" + "01900", "222" + "994", "Н-" + "218", "ИнСил", "Герда", "ТУ 3581"):
            self.assertNotIn(value, text)


if __name__ == "__main__":
    unittest.main()
