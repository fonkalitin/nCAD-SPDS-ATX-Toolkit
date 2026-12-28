import importlib.util
import json
import pathlib
import unittest
from unittest.mock import Mock


SERVER_PATH = pathlib.Path(__file__).with_name("server.py")
SPEC = importlib.util.spec_from_file_location("nanocad_mcp_server", SERVER_PATH)
server = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(server)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.bridge = server.NanoCadBridge("http://127.0.0.1:8737/api")
        self.bridge.post = Mock(return_value={"ok": True})

    def test_only_loopback_api_base_is_accepted(self):
        with self.assertRaises(server.BridgeError):
            server.NanoCadBridge("http://192.168.1.20:8737/api")
        with self.assertRaises(server.BridgeError):
            server.NanoCadBridge("https://127.0.0.1:8737/api")

    def test_initialize_negotiates_protocol_version(self):
        response = server.dispatch({
            "jsonrpc": "2.0", "id": 7, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        }, self.bridge)
        self.assertEqual(response["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(response["result"]["serverInfo"]["name"], "nanocad-spds")

    def test_tools_are_semantic_and_allowlisted(self):
        response = server.dispatch({"jsonrpc": "2.0", "id": 8, "method": "tools/list"}, self.bridge)
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertIn("drawing.table.row.copy", names)
        self.assertIn("drawing.table.report.rebuild", names)
        self.assertNotIn("invoke", names)
        self.assertNotIn("drawing.object.create", names)

    def test_read_only_get_table_maps_to_api(self):
        result, wrote = self.bridge.call_tool("drawing.table.get", {"id": 1366})
        self.assertFalse(wrote)
        self.bridge.post.assert_called_once_with("getTable", {"id": 1366})
        self.assertEqual(result, {"ok": True})

    def test_mutation_requires_explicit_confirmation(self):
        with self.assertRaisesRegex(server.BridgeError, "confirm=true"):
            self.bridge.call_tool("drawing.table.report.rebuild", {"id": 1366})
        self.bridge.post.assert_not_called()

    def test_copy_row_uses_fixed_native_method_and_requires_confirmation(self):
        with self.assertRaises(server.BridgeError):
            self.bridge.call_tool("drawing.table.row.copy", {"id": 1366, "sourceRow": 7, "destinationRow": 16})
        result, wrote = self.bridge.call_tool("drawing.table.row.copy", {
            "id": 1366, "sourceRow": 7, "destinationRow": 16, "confirm": True,
        })
        self.assertTrue(wrote)
        self.bridge.post.assert_called_once_with("invoke", {
            "id": 1366, "method": "CopyRow", "a": "7", "b": "16", "c": "1", "d": "true",
        })
        self.assertEqual(result, {"ok": True})

    def test_renumber_is_dry_run_by_default_and_write_is_confirmed(self):
        _, wrote = self.bridge.call_tool("drawing.objects.corner.renumber", {})
        self.assertFalse(wrote)
        self.bridge.post.assert_called_once_with("cornerMatRenumber", {"dryRun": True})
        self.bridge.post.reset_mock()
        with self.assertRaisesRegex(server.BridgeError, "confirm=true"):
            self.bridge.call_tool("drawing.objects.corner.renumber", {"dryRun": False})
        self.bridge.post.assert_not_called()
        _, wrote = self.bridge.call_tool("drawing.objects.corner.renumber", {"dryRun": False, "confirm": True})
        self.assertTrue(wrote)
        self.bridge.post.assert_called_once_with("cornerMatRenumber", {"dryRun": False})

    def test_dry_run_is_reported_as_non_mutating(self):
        response = server.dispatch({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {"name": "drawing.objects.corner.renumber", "arguments": {}},
        }, self.bridge)
        self.assertFalse(response["result"]["isError"])
        envelope = json.loads(response["result"]["content"][0]["text"])
        self.assertFalse(envelope["writeAttempted"])

    def test_table_create_requires_confirmation_and_document(self):
        args = {"documentPath": r"C:\work\SVP_r2.dwg", "x": 404.39, "y": 415.26,
                "columns": [20, 108, 11, 46], "rows": [8, 17.13], "cells": [["Перечень элементов"], ["Поз.", "Наименование", "Кол.", "Примечание"]],
                "merges": [[0, 0, 0, 3]]}
        with self.assertRaisesRegex(server.BridgeError, "confirm=true"):
            self.bridge.call_tool("drawing.table.create", dict(args))
        with self.assertRaisesRegex(server.BridgeError, "documentPath"):
            self.bridge.call_tool("drawing.table.create", {**args, "documentPath": " ", "confirm": True})
        self.bridge.post.assert_not_called()
        _, wrote = self.bridge.call_tool("drawing.table.create", {**args, "confirm": True})
        self.assertTrue(wrote)
        self.bridge.post.assert_called_once_with("tableCreate", args)

    def test_format_create_maps_to_host_route(self):
        args = {"documentPath": r"C:\work\SVP_r2.dwg", "x": 0, "y": 0, "format": "A2",
                "fields": {"Обозначение": "XXXX-XX-АТХ2"}}
        _, wrote = self.bridge.call_tool("drawing.format.create", {**args, "confirm": True})
        self.assertTrue(wrote)
        self.bridge.post.assert_called_once_with("formatCreate", args)

    def test_table_cells_set_and_format_names(self):
        args = {"documentPath": r"C:\work\SVP_r2.dwg", "id": 1366, "cells": [{"row": 2, "col": 1, "text": "Кабель"}]}
        self.bridge.call_tool("drawing.table.cells.set", {**args, "confirm": True})
        self.bridge.post.assert_called_once_with("tableCellsSet", args)
        self.bridge.post.reset_mock()
        _, wrote = self.bridge.call_tool("drawing.format.names", {})
        self.assertFalse(wrote)
        self.bridge.post.assert_called_once_with("formatNames", {})

    def test_zoom_extents_needs_no_confirm(self):
        _, wrote = self.bridge.call_tool("drawing.view.zoom_extents", {})
        self.assertFalse(wrote)
        self.bridge.post.assert_called_once_with("zoomExtents", {})

    def test_spds_native_read_step_needs_document_but_no_confirm(self):
        _, wrote = self.bridge.call_tool("spds.native", {
            "step": "reportfilters", "documentPath": "SVP_native_probe_r1.dwg", "params": {"id": 1414}})
        self.assertFalse(wrote)
        self.bridge.post.assert_called_once_with("svpNative", {
            "id": 1414, "step": "reportfilters", "document": "SVP_native_probe_r1.dwg"})
        with self.assertRaisesRegex(server.BridgeError, "documentPath"):
            self.bridge.call_tool("spds.native", {"step": "reportdump", "params": {"id": 1414}})

    def test_spds_native_writes_are_confirmed(self):
        args = {"step": "reportfiltername", "documentPath": "SVP_native_probe_r1.dwg",
                "params": {"id": 1414, "source": 0, "name": "КИП-ОЛ-Дистанционный", "area": "Document"}}
        with self.assertRaisesRegex(server.BridgeError, "confirm=true"):
            self.bridge.call_tool("spds.native", args)
        self.bridge.post.assert_not_called()
        _, wrote = self.bridge.call_tool("spds.native", {**args, "confirm": True})
        self.assertTrue(wrote)

    def test_spds_native_tablesave_needs_database_confirmation(self):
        args = {"step": "tablesave", "documentPath": "SVP_native_probe_r1.dwg", "params": {"id": 1414}, "confirm": True}
        with self.assertRaisesRegex(server.BridgeError, "confirmDatabase"):
            self.bridge.call_tool("spds.native", args)
        self.bridge.post.assert_not_called()
        self.bridge.call_tool("spds.native", {**args, "confirmDatabase": True})
        self.bridge.post.assert_called_once()

    def test_spds_native_rejects_unknown_step(self):
        with self.assertRaisesRegex(server.BridgeError, "unknown"):
            self.bridge.call_tool("spds.native", {"step": "eval", "documentPath": "x.dwg", "confirm": True})

    def test_host_error_is_reported_as_tool_error(self):
        result = server.tool_result({"ok": False, "error": "host rejected write"}, True)
        self.assertTrue(result["isError"])

    def test_tool_errors_are_reported_as_tool_errors(self):
        response = server.dispatch({
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {"name": "drawing.save", "arguments": {"confirm": False}},
        }, self.bridge)
        self.assertTrue(response["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
