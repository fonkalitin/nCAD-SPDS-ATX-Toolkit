import unittest

from build_model import build, tag_value


def marker(obj_id, **values):
    return {"index": {"id": obj_id, "className": "McUMarker"},
            "value": {"markerFields": [{"name": k, "value": v} for k, v in values.items()]}}


class ModelTests(unittest.TestCase):
    def test_conflicting_lengths_remain_observations(self):
        model = build([
            marker(1, KIPpos="TE1", cableFullName="C-TE1", cabL="15"),
            marker(2, CabName="C-TE1", cableFullName="C-TE1", cabL="156"),
        ], "probe.dwg", indexed_markers=3)
        entities = {e["candidate_key"]: e for e in model["entities"]}
        cable = entities["Cable:C-TE1"]
        self.assertNotIn("length", cable["properties"])
        self.assertEqual(cable["observed_length_values_m"], [15.0, 156.0])
        self.assertEqual(model["relations"][0]["source_spds_object_id"], 1)
        self.assertFalse(model["source_artifact"]["complete"])
        self.assertEqual(entities["KipPosition:TE1"]["identity_status"], "candidate_group_by_tag")

    def test_plan_and_inquiry_representations_use_existing_entity_types(self):
        model = build([
            marker(1, MarkerType="Выноска КИПиА на плане", pos="TT101", cabName1="C-TT101"),
            marker(2, MarkerType="КИП-ОЛ-JB", pos="JBAI101"),
            marker(3, MarkerType="КИПиА на схеме внешних", KIPpos="TE101"),
        ], "probe.dwg")
        entities = {e["candidate_key"] for e in model["entities"]}
        self.assertIn("KipPosition:TT101", entities)
        self.assertIn("JunctionBox:JBAI101", entities)
        self.assertEqual(len(model["representations"]), 3)
        self.assertEqual(model["pairing_diagnostics"]["te_tt_candidates"][0]["secondary_observed"], True)
        self.assertEqual(model["representation_coverage"]["status"], "not_evaluated")

    def test_rtf_reference_tag(self):
        self.assertEqual(tag_value('{\\rtf1 <ref id="3">\\v0 TE101\\v </ref>}'), "TE101")

    def test_sheet_assignment_requires_verified_format_id(self):
        records = [marker(1, MarkerType="Выноска КИПиА на плане", pos="TT101")]
        records[0]["value"]["bounds"] = {"cx": 50, "cy": 50}
        sheet = {"id": 99, "des": "RD-АТХ2", "sheet": "13", "title": "План", "fmt": "A1", "box": [0, 0, 100, 100]}
        with self.assertRaisesRegex(ValueError, "verified"):
            build(records, "probe.dwg", sheets=[sheet], format_ids={98})
        model = build(records, "probe.dwg", sheets=[sheet], format_ids={99})
        self.assertEqual(model["representation_coverage"]["assigned_representations"], 1)
        self.assertEqual(model["representations"][0]["document_key"], "Document:99")
        self.assertEqual(model["representation_coverage"]["status"], "not_evaluated")


if __name__ == "__main__":
    unittest.main()
