import unittest

from ingest_generic_dwg import candidate, ingest


class GenericDwgTests(unittest.TestCase):
    def test_exact_labels_only_and_explicit_gaps(self):
        snapshot = {"document_name": "plain.dwg", "query_complete": False, "total_query_count": 4,
                    "inspected_entities": [
                        {"ref": {"handle": "1"}, "type": "Text", "geometry": {"text": "TE101"}},
                        {"ref": {"handle": "2"}, "type": "Text", "geometry": {"text": "See TE101"}},
                        {"ref": {"handle": "3"}, "type": "BlockReference", "geometry": {}},
                    ]}
        result = ingest(snapshot)
        self.assertEqual(len(result["observations"]), 1)
        self.assertEqual(result["observations"][0]["identity_status"], "unconfirmed_text_label")
        self.assertEqual(result["coverage"]["uninspected_entities"], 1)
        self.assertEqual([x["reason"] for x in result["unresolved"]],
                         ["text_not_entity_tag", "block_attributes_not_inspected"])
        self.assertFalse(result["source_artifact"]["complete"])

    def test_block_attribute_is_candidate_not_confirmed_identity(self):
        snapshot = {"document_name": "plain.dwg", "query_complete": True, "total_query_count": 1,
                    "inspected_entities": [{"ref": {"handle": "A"}, "type": "BlockReference",
                                            "inspected_attributes": {"POS": "JBAI101"}}]}
        result = ingest(snapshot)
        self.assertEqual(result["observations"][0]["schema_ref"], "JunctionBox")
        self.assertEqual(result["observations"][0]["evidence_strength"], "explicit_attribute")
        self.assertTrue(result["source_artifact"]["complete"])
        self.assertIsNone(candidate("Насос TE101"))


if __name__ == "__main__":
    unittest.main()
