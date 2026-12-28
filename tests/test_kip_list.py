"""Отбор формул обратной записи из заголовка в «Перечне КИПиА» (таблица из пробы 208)."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools/spds_db"))
SPEC = importlib.util.spec_from_file_location("kip_list", REPO / "tools/spds_db/kip_list.py")
kip_list = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kip_list)

TABLE = json.loads((REPO / "knowledge/atx/etalon/svp_native_probe/report_device_and_cables.json")
                   .read_text(encoding="utf-8-sig"))["value"]


class KipListTest(unittest.TestCase):
    def test_only_header_row_writebacks_are_cleared(self):
        cells = kip_list.header_writebacks(TABLE)
        self.assertEqual({c["source"] for c in cells}, {1})
        self.assertEqual([c["col"] for c in cells], list(range(10, 19)))
        self.assertTrue(all(c["formula"] == "" for c in cells))

    def test_data_rows(self):
        rows = kip_list.data_rows(TABLE)
        self.assertEqual(rows[0][1:4], ["PT112", "Давление", "Линия 1"])
        self.assertEqual([r[8] for r in rows[1:]], ["C-PT5", "C-PT112"])


if __name__ == "__main__":
    unittest.main()
