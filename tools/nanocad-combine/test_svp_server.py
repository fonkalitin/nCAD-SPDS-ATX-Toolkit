import unittest

import svp_server


class SvpServerTests(unittest.TestCase):
    def test_sheets_list_has_three_training_sheets(self):
        data = svp_server.sheets_list()
        self.assertTrue(data["ok"])
        self.assertEqual(data["count"], 3)
        ids = {sheet["id"] for sheet in data["sheets"]}
        self.assertEqual(ids, {"svp_3pt_2ls", "svp_2tt_pt_ls", "svp_2ft_lt_tt"})
        tags = {d["tag"] for sheet in data["sheets"] for d in sheet["devices"]}
        self.assertTrue({"PT101", "LS201", "TE101", "TT101", "FT101", "LT201"} <= tags)

    def test_preview_rejects_path_outside_runtime(self):
        with self.assertRaisesRegex(svp_server.BridgeError, "runtime"):
            svp_server.scheme_preview("svp_3pt_2ls", "examples/svp/out.dxf")


if __name__ == "__main__":
    unittest.main()
