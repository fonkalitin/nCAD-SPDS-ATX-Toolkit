import unittest

import svp_server


class SvpServerTests(unittest.TestCase):
    def test_sheets_list_has_training_and_book_sheets(self):
        data = svp_server.sheets_list()
        self.assertTrue(data["ok"])
        ids = {sheet["id"] for sheet in data["sheets"]}
        self.assertTrue({"svp_3pt_2ls", "svp_2tt_pt_ls", "svp_2ft_lt_tt"} <= ids)
        self.assertGreaterEqual(data["count"], 3)
        tags = {d["tag"] for sheet in data["sheets"] for d in sheet.get("devices") or []}
        self.assertTrue({"PT101", "LS201", "TE101", "TT101", "FT101", "LT201"} <= tags)

    def test_preview_rejects_path_outside_runtime(self):
        with self.assertRaisesRegex(svp_server.BridgeError, "runtime"):
            svp_server.scheme_preview("svp_3pt_2ls", "examples/svp/out.dxf")

    def test_book_build_requires_confirm(self):
        with self.assertRaisesRegex(svp_server.BridgeError, "confirm=true"):
            svp_server.call_tool("book.build", {"out": "runtime/svp/x.dwg", "confirm": False})


if __name__ == "__main__":
    unittest.main()
