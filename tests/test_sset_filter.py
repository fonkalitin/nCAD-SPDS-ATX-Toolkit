"""Правка имени в фильтре таблицы-отчёта на настоящих блоках шаблона «Перечень КИПиА»."""
import importlib.util
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("sset_filter", REPO / "tools/spds_db/sset_filter.py")
sset = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sset)

DUMP = json.loads((REPO / "knowledge/atx/etalon/svp_native_probe/report_filters_initial.json").read_text(encoding="utf-8-sig"))
KIP, CABLE = (bytes.fromhex(row["entries"][2]["hex"]) for row in DUMP["value"]["rows"])


class SSetFilterTest(unittest.TestCase):
    def test_reads_template_names(self):
        self.assertEqual(sset.read_name(KIP), "Маркер связи для схем внешних проводок")
        self.assertEqual(sset.read_name(CABLE), "Кабельный маркер")
        self.assertEqual([r["area"] for r in sset.filter_names(DUMP)], ["Box", "Box"])

    def test_patch_reproduces_other_row(self):
        patched = sset.patch_name(KIP, "Кабельный маркер")
        self.assertEqual(len(patched), len(CABLE))
        diff = [i for i, (a, b) in enumerate(zip(patched, CABLE)) if a != b]
        # отличаются только координаты области (одно число double)
        self.assertTrue(diff and max(diff) - min(diff) < 8, diff)

    def test_patch_new_name_round_trip(self):
        patched = sset.patch_name(CABLE, "КИП-ОЛ-Дистанционный")
        self.assertEqual(sset.read_name(patched), "КИП-ОЛ-Дистанционный")
        self.assertEqual(int.from_bytes(patched[8:12], "little") + int.from_bytes(patched[12:16], "little"), len(patched))
        self.assertEqual(patched[-60:], CABLE[-60:])

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            sset.patch_name(CABLE, "")
        with self.assertRaises(ValueError):
            sset.patch_name(b"\x00" * 40, "x")


if __name__ == "__main__":
    unittest.main()
