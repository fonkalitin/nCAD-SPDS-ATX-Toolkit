# -*- coding: utf-8 -*-
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXTBOOK = ROOT / "knowledge" / "atx" / "textbook" / "atx_agent_textbook.json"
FORBIDDEN = re.compile(
    r"2012-|0301|KIPExpert|База сырьевая|222994|JBAI2195|LS4023|HDZ|Swagelok|C:\\\\Users|D:\\\\_WORK|"
    r"ПКБ|PKB|Газпром|ГПН|Технопарк|Gazprom|ОНПЗ|kip_baza|SVP_KIP_BAZA|20237|8622|9331",
    re.I,
)


class TextbookHygieneTest(unittest.TestCase):
    def test_textbook_is_generalized_and_complete(self):
        data = json.loads(TEXTBOOK.read_text(encoding="utf-8"))
        self.assertEqual(data["dataset_id"], "atx-agent-textbook")
        self.assertGreaterEqual(len(data["questionnaire_fields"]), 250)
        self.assertGreaterEqual(data["coverage"]["questionnaire_interpreted_ratio"], 0.98)
        self.assertEqual(len(data["review"]["traps"]), 18)
        self.assertEqual(len(data["review_cases"]), 18)
        self.assertEqual(len(data["checklist"]), 96)
        self.assertGreaterEqual(len(data["knowledge_cards"]), 200)
        self.assertTrue(data["kit_anatomy"]["chain"])
        self.assertTrue(data["generation"]["connections"])
        blob = TEXTBOOK.read_text(encoding="utf-8")
        self.assertIsNone(FORBIDDEN.search(blob))


if __name__ == "__main__":
    unittest.main()
