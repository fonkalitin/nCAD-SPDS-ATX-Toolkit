import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
import host_api_server as host
from atx_server import AtxBridge


class HostApiTests(unittest.TestCase):
    def test_every_external_native_route_has_a_tool_and_atx_routes_are_internal(self):
        root = Path(__file__).parent
        source_path = root / 'host/src/ApiServer.cs'
        if not source_path.exists():
            source_path = root.parents[1] / 'PRPR_APISTART_NC/src/ApiServer.cs'
        source = source_path.read_text(encoding='utf-8-sig')
        routes = set(re.findall(r'case "/api/(\w+)"', source))
        internal_atx = {"atxCapabilities", "atxSchemeValidate", "atxSchemeApply"}
        self.assertEqual(routes - internal_atx, set(host.TOOLS))
        self.assertEqual(internal_atx, AtxBridge.API_ENDPOINTS)

    def test_writes_require_confirmation(self):
        with patch.object(host, 'post') as post:
            for name, (mode, _) in host.TOOLS.items():
                if mode != 'r':
                    result = host.dispatch({'id': 1, 'method': 'tools/call',
                        'params': {'name': name, 'arguments': {}}})
                    self.assertTrue(result['result']['isError'], name)
            post.assert_not_called()

    def test_forwarding_strips_confirmation(self):
        with patch.object(host, 'post', return_value={'ok': True, 'value': 42}) as post:
            result = host.dispatch({'id': 1, 'method': 'tools/call', 'params': {
                'name': 'nativeLineCreate', 'arguments': {'x': 10, 'y': 20, 'mcsuid': 42, 'confirm': True}}})
            post.assert_called_once_with('nativeLineCreate', {'x': 10, 'y': 20, 'mcsuid': 42})
            self.assertFalse(result['result']['isError'])

    def test_host_error_is_mcp_error(self):
        with patch.object(host, 'post', return_value={'ok': False, 'error': 'unknown route'}):
            result = host.dispatch({'id': 1, 'method': 'tools/call', 'params': {'name': 'nativeRuntime'}})
            self.assertTrue(result['result']['isError'])
            self.assertIn('unknown route', result['result']['content'][0]['text'])

    def test_rejects_bad_types_and_unknown_fields(self):
        for args in ({'id': True}, {'id': 1, 'extra': 2}):
            with self.assertRaises(ValueError):
                host.validate(host.TOOLS['getGeometry'][1]['inputSchema'], args)


if __name__ == '__main__':
    unittest.main()
