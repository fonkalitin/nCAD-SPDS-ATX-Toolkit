import json
import unittest
from atx_server import AtxBridge, BridgeError, dispatch


DOC = "active.dwg"
FP = "11111111-2222-4333-8444-555555555555"
OP = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
XML = "<EngineeringRepresentation />"


def preview_args():
    return {"definitionXml": XML, "documentName": DOC, "documentFingerprint": FP,
            "x": 1.0, "y": 2.0, "z": 0.0}


class FakeBridge(AtxBridge):
    def __init__(self):
        self.calls = []

    def post(self, endpoint, payload):
        self.calls.append((endpoint, payload))
        return {"ok": True, "value": {"endpoint": endpoint}}


class AtxServerTests(unittest.TestCase):
    def test_tools_list_has_separate_typed_pool(self):
        response = dispatch({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, FakeBridge())
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertTrue({"catalog.list", "scheme.preview", "scheme.apply"}.issubset(names))
        self.assertTrue({"spds.objects.find", "spds.object.get", "spds.object.properties",
                         "spds.object.params", "spds.object.geometry", "spds.object.connected",
                         "spds.object.group", "spds.object.table"}.issubset(names))

    def test_spds_read_tools_route_to_native_api_without_writing(self):
        bridge = FakeBridge()
        for name, args, endpoint in (
            ("spds.objects.find", {"classNameContains": "Marker"}, "findObjects"),
            ("spds.object.get", {"id": 42}, "getObject"),
            ("spds.object.properties", {"id": 42}, "getProperties"),
            ("spds.object.params", {"id": 42}, "getParams"),
            ("spds.object.geometry", {"id": 42}, "getGeometry"),
            ("spds.object.connected", {"id": 42}, "getConnected"),
            ("spds.object.group", {"id": 42}, "getGroup"),
            ("spds.object.table", {"id": 42}, "getTable"),
        ):
            response = dispatch({"jsonrpc": "2.0", "id": 8, "method": "tools/call",
                                 "params": {"name": name, "arguments": args}}, bridge)
            self.assertFalse(response["result"]["isError"])
            self.assertFalse(json.loads(response["result"]["content"][0]["text"])["writeAttempted"])
            self.assertEqual(bridge.calls[-1][0], endpoint)

    def test_spds_read_rejects_bad_handles(self):
        with self.assertRaises(BridgeError):
            AtxBridge._validate("spds.object.get", {"id": -1})

    def test_preview_is_read_only(self):
        bridge = FakeBridge()
        response = dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                             "params": {"name": "scheme.preview", "arguments": preview_args()}}, bridge)
        self.assertFalse(response["result"]["isError"])
        self.assertFalse(json.loads(response["result"]["content"][0]["text"])["writeAttempted"])
        self.assertEqual(bridge.calls[0][0], "atxSchemeValidate")

    def test_apply_requires_confirmation_and_marks_write(self):
        bridge = FakeBridge()
        args = {**preview_args(), "operationId": OP, "confirm": True}
        response = dispatch({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                             "params": {"name": "scheme.apply", "arguments": args}}, bridge)
        self.assertFalse(response["result"]["isError"])
        self.assertTrue(json.loads(response["result"]["content"][0]["text"])["writeAttempted"])
        self.assertEqual(bridge.calls[0][0], "atxSchemeApply")
        self.assertTrue(bridge.calls[0][1]["confirm"])
        self.assertEqual(bridge.calls[0][1]["operationId"], OP)

    def test_apply_without_confirmation_is_refused_before_transport(self):
        bridge = FakeBridge()
        args = {**preview_args(), "operationId": OP, "confirm": False}
        response = dispatch({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                             "params": {"name": "scheme.apply", "arguments": args}}, bridge)
        self.assertTrue(response["result"]["isError"])
        self.assertEqual(bridge.calls, [])

    def test_input_rejects_stale_or_invalid_identity(self):
        with self.assertRaises(BridgeError):
            AtxBridge._validate("scheme.preview", {**preview_args(), "other": 1})
        with self.assertRaises(BridgeError):
            AtxBridge._validate("scheme.preview", {**preview_args(), "documentFingerprint": "stale"})

    def test_non_loopback_endpoint_is_rejected(self):
        with self.assertRaises(BridgeError):
            AtxBridge("http://example.com/api")


if __name__ == "__main__":
    unittest.main()
