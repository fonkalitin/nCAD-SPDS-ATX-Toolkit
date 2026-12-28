import unittest

from assemble_project import assemble


class AssembleTests(unittest.TestCase):
    def test_same_tag_groups_evidence_without_confirming_identity(self):
        spds = {"model_version": "7.3.0", "source_artifact": {"document_name": "spds.dwg", "complete": False},
                "entities": [{"candidate_key": "KipPosition:TE1", "schema_ref": "KipPosition",
                              "properties": {"tag": "TE1"}, "observations": [{"source": {"spds_object_id": 1}}]}],
                "relations": []}
        generic = {"model_version": "7.3.0", "source_artifact": {"document_name": "plain.dwg", "complete": True},
                   "observations": [{"candidate_key": "KipPosition:TE1", "schema_ref": "KipPosition",
                                     "source": {"handle": "A"}, "evidence_strength": "text_pattern_only"}],
                   "unresolved": [{"reason": "block_attributes_not_inspected"}],
                   "coverage": {"uninspected_entities": 2}}
        result = assemble("ATX-1", [spds], [generic])
        self.assertEqual(len(result["entities"]), 1)
        self.assertEqual(result["entities"][0]["identity_status"], "unconfirmed_cross_channel_candidate")
        self.assertEqual(result["coverage"]["cross_channel_candidates"], 1)
        self.assertEqual(result["coverage"]["incomplete_sources"], 1)
        self.assertEqual(result["coverage"]["generic_uninspected_count"], 2)

    def test_requires_project_identity(self):
        with self.assertRaisesRegex(ValueError, "project_id"):
            assemble(" ")


if __name__ == "__main__":
    unittest.main()
