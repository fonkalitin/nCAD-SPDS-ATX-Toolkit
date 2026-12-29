# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas" / "spds-template-manifest.schema.json").read_text(encoding="utf-8")
)
EXAMPLE = json.loads(
    (ROOT / "tests" / "fixtures" / "spds-template-manifest.min.json").read_text(
        encoding="utf-8"
    )
)


class SpdsTemplateManifestTest(unittest.TestCase):
    def test_minimal_example_is_accepted(self):
        jsonschema.validate(EXAMPLE, SCHEMA)

    def test_missing_provenance_license_or_status_is_rejected(self):
        for field in ("provenance", "license", "publication_status"):
            broken = dict(EXAMPLE)
            broken.pop(field)
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(broken, SCHEMA)

    def test_schema_and_example_contain_no_binary_payload(self):
        blob = json.dumps(EXAMPLE) + json.dumps(SCHEMA)
        self.assertNotIn("base64", blob.lower())
        self.assertNotIn(".mcdi", blob.lower())
        self.assertNotIn(".dwg", blob.lower())


if __name__ == "__main__":
    unittest.main()
