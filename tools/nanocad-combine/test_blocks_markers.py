import json
import unittest

import blocks_markers


class FakePost:
    def __init__(self):
        self.calls = []

    def __call__(self, route, payload):
        self.calls.append((route, payload))
        return {"ok": True, "route": route, "value": payload}


class BlocksMarkersToolsTests(unittest.TestCase):
    def test_tool_catalog(self):
        names = {t["name"] for t in blocks_markers.TOOLS}
        self.assertEqual(names, {
            "blocks.create", "blocks.insert", "blocks.set_attributes", "blocks.inspect",
            "markers.create", "markers.update", "markers.link", "markers.reference",
            "markers.inspect", "markers.templates",
        })
        for tool in blocks_markers.TOOLS:
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_writes_require_confirm_and_document(self):
        post = FakePost()
        with self.assertRaises(ValueError):
            blocks_markers.call_tool("blocks.create", {"documentPath": "x.dwg", "name": "B"}, post)
        with self.assertRaises(ValueError):
            blocks_markers.call_tool("blocks.create", {"name": "B", "confirm": True}, post)
        with self.assertRaises(ValueError):
            blocks_markers.call_tool("markers.create", {"documentPath": "x.dwg", "template": "Кабельный маркер", "x": 0, "y": 0}, post)
        self.assertEqual(post.calls, [])

    def test_blocks_create_payload(self):
        post = FakePost()
        result, wrote = blocks_markers.call_tool("blocks.create", {
            "documentPath": "C:/drawings/a.dwg", "name": "SVP_CAB_TAG",
            "baseX": 1, "baseY": 2,
            "primitives": [{"type": "line", "x1": 0, "y1": 0, "x2": 10, "y2": 0}],
            "attributes": [{"tag": "POSITION", "x": 2, "y": 2}, {"tag": "TAG", "default": "C-X", "field": "C-{POSITION}"}],
            "confirm": True,
        }, post)
        self.assertTrue(wrote)
        self.assertTrue(result["ok"])
        route, payload = post.calls[0]
        self.assertEqual(route, "blockCreate")
        self.assertEqual(payload["name"], "SVP_CAB_TAG")
        self.assertEqual(payload["attributes"][1]["field"], "C-{POSITION}")
        self.assertEqual(payload["baseX"], 1)

    def test_blocks_insert_and_set_attributes(self):
        post = FakePost()
        blocks_markers.call_tool("blocks.insert", {
            "documentPath": "a.dwg", "name": "B", "x": 10, "y": 20, "rotation": 90,
            "values": {"POSITION": "FT101"}, "confirm": True,
        }, post)
        self.assertEqual(post.calls[0][0], "blockInsert")
        self.assertEqual(post.calls[0][1]["rotation"], 90)
        self.assertEqual(post.calls[0][1]["values"], {"POSITION": "FT101"})

        post.calls.clear()
        blocks_markers.call_tool("blocks.set_attributes", {
            "documentPath": "a.dwg", "id": 123, "values": {"POSITION": "FT102"}, "confirm": True,
        }, post)
        self.assertEqual(post.calls[0][0], "blockSetAttributes")
        self.assertEqual(post.calls[0][1]["id"], 123)

    def test_blocks_inspect_is_read_only(self):
        post = FakePost()
        result, wrote = blocks_markers.call_tool("blocks.inspect", {"name": "B"}, post)
        self.assertFalse(wrote)
        self.assertEqual(post.calls[0], ("blockInspect", {"name": "B"}))
        post.calls.clear()
        blocks_markers.call_tool("blocks.inspect", {"id": 5}, post)
        self.assertEqual(post.calls[0], ("blockInspect", {"id": 5}))

    def test_markers_create_by_template_and_links(self):
        post = FakePost()
        result, wrote = blocks_markers.call_tool("markers.create", {
            "documentPath": "a.dwg", "template": "Кабельный маркер", "x": 10, "y": 20,
            "params": {"cableFullName": "C-FT101", "cabL": "15"},
            "links": [{"tag": "PosKIP", "target": 42, "sourceProp": "KIPpos", "feedType": 2}],
            "confirm": True,
        }, post)
        self.assertTrue(wrote)
        route, payload = post.calls[0]
        self.assertEqual(route, "svpNative")
        self.assertEqual(payload["step"], "markerfull")
        self.assertEqual(payload["document"], "a.dwg")
        self.assertEqual(payload["mcsuid"], 5079389768976474628)
        self.assertEqual(payload["x"], 10.0)
        self.assertEqual(payload["params"]["cableFullName"], "C-FT101")
        self.assertEqual(payload["links"][0]["target"], 42)

    def test_markers_create_requires_known_template_or_mcsuid(self):
        post = FakePost()
        with self.assertRaises(ValueError):
            blocks_markers.call_tool("markers.create", {
                "documentPath": "a.dwg", "x": 0, "y": 0, "confirm": True,
            }, post)
        with self.assertRaises(ValueError):
            blocks_markers.call_tool("markers.create", {
                "documentPath": "a.dwg", "template": "Нет такого", "x": 0, "y": 0, "confirm": True,
            }, post)
        blocks_markers.call_tool("markers.create", {
            "documentPath": "a.dwg", "mcsuid": 123, "x": 0, "y": 0, "confirm": True,
        }, post)
        self.assertEqual(post.calls[0][1]["mcsuid"], 123)
        self.assertNotIn("links", post.calls[0][1])

    def test_markers_update_link_inspect(self):
        post = FakePost()
        blocks_markers.call_tool("markers.update", {
            "documentPath": "a.dwg", "id": 7, "params": {"wire1": "FT101+"}, "confirm": True,
        }, post)
        self.assertEqual(post.calls[0][1]["step"], "markerset")
        self.assertEqual(post.calls[0][1]["id"], 7)
        post.calls.clear()
        blocks_markers.call_tool("markers.link", {
            "documentPath": "a.dwg", "id": 7, "tag": "wire1", "target": 9,
            "sourceProp": "wire1", "propertyType": "Object", "feedType": 1, "confirm": True,
        }, post)
        self.assertEqual(post.calls[0][1]["step"], "markerlink")
        self.assertEqual(post.calls[0][1]["target"], 9)
        post.calls.clear()
        result, wrote = blocks_markers.call_tool("markers.inspect", {"id": 7}, post)
        self.assertFalse(wrote)
        self.assertEqual([c[0] for c in post.calls], ["getMarkerLogic", "getConnected"])

    def test_markers_reference_tool(self):
        post = FakePost()
        result, wrote = blocks_markers.call_tool("markers.reference", {
            "documentPath": "a.dwg", "id": 7, "tag": "wire1", "target": 9,
            "sourceProp": "wire1", "propertyType": "Object", "confirm": True,
        }, post)
        self.assertTrue(wrote)
        self.assertEqual(post.calls[0][0], "svpNative")
        self.assertEqual(post.calls[0][1]["step"], "markerref")
        self.assertEqual(post.calls[0][1]["target"], 9)

    def test_templates_tool_contains_known_and_snapshot(self):
        post = FakePost()
        result, wrote = blocks_markers.call_tool("markers.templates", {}, post)
        self.assertFalse(wrote)
        self.assertIn("Кабельный маркер", result["known"])
        self.assertEqual(result["known"]["Кабельный маркер"]["mcsuid"], 5079389768976474628)
        self.assertIsInstance(result["database_snapshot"], list)
        self.assertEqual(post.calls, [])


if __name__ == "__main__":
    unittest.main()
