import json
from pathlib import Path
import sys
import tempfile
import unittest

from gateway import Gateway


class GatewayTests(unittest.TestCase):
    def test_upstream_routing(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "fake.py"
            script.write_text("""
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if 'id' not in m:
        continue
    method = m['method']
    result = ({'tools': [{'name': 'draw', 'inputSchema': {'type': 'object'}}]}
              if method == 'tools/list' else
              {'content': [{'type': 'text', 'text': json.dumps(m.get('params'))}]}
              if method == 'tools/call' else {})
    print(json.dumps({'jsonrpc': '2.0', 'id': m['id'], 'result': result}), flush=True)
""", encoding="utf-8")
            gateway = Gateway({"one": {"command": [sys.executable, "-u", str(script)]},
                               "two": {"command": [sys.executable, "-u", str(script)]}})
            try:
                self.assertFalse(gateway.errors)
                self.assertIn("one__draw", gateway.routes)
                self.assertIn("two__draw", gateway.routes)
                response = gateway.dispatch({"id": 1, "method": "tools/call",
                    "params": {"name": "two__draw", "arguments": {"x": 2}}})
                forwarded = json.loads(response["result"]["content"][0]["text"])
                self.assertEqual(forwarded, {"name": "draw", "arguments": {"x": 2}})
            finally:
                gateway.close()

    def test_atx_substack_is_published_with_own_prefix(self):
        server = Path(__file__).with_name("atx_server.py")
        gateway = Gateway({"atx": {"command": [sys.executable, "-u", str(server)]}})
        try:
            self.assertFalse(gateway.errors)
            self.assertTrue({"atx__catalog.list", "atx__scheme.preview", "atx__scheme.apply"}.issubset(gateway.routes))
        finally:
            gateway.close()

    def test_svp_substack_is_published_with_own_prefix(self):
        server = Path(__file__).with_name("svp_server.py")
        gateway = Gateway({"svp": {"command": [sys.executable, "-u", str(server)]}})
        try:
            self.assertFalse(gateway.errors)
            self.assertTrue({"svp__sheets.list", "svp__scheme.preview", "svp__book.build"}.issubset(gateway.routes))
        finally:
            gateway.close()

    def test_spds_substack_publishes_db_snapshot_tools(self):
        server = Path(__file__).with_name("spds_server.py")
        gateway = Gateway({"spds": {"command": [sys.executable, "-u", str(server)]}})
        try:
            self.assertFalse(gateway.errors)
            self.assertTrue({
                "spds__snapshot.catalog", "spds__snapshot.inspect", "spds__snapshot.validate",
                "spds__snapshot.export", "spds__snapshot.restore",
                "spds__mcdi.import", "spds__mcdi.export",
            }.issubset(gateway.routes))
        finally:
            gateway.close()


if __name__ == "__main__":
    unittest.main()
