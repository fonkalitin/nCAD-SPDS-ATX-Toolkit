"""Локальный MCP Streamable HTTP для единого запуска из nanoCAD."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.request import Request, build_opener, ProxyHandler

from gateway import Gateway
import activity
from highlight_policy import highlight_enabled

ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()
OPENER = build_opener(ProxyHandler({}))


def handles(value, allow_id=False):
    found = []
    def walk(v):
        if isinstance(v, dict):
            for key, item in v.items():
                k = key.lower()
                if k in ("handle", "handles", "object_handle", "object_handles") or (allow_id and k in ("id", "ids")):
                    for part in item if isinstance(item, list) else [item]:
                        try:
                            if isinstance(part, bool):
                                continue
                            n = part if isinstance(part, int) else int(part, 16 if k.startswith("handle") or k.startswith("object_handle") else 10)
                            if 0 < n < 2**63 and n not in found:
                                found.append(n)
                        except (TypeError, ValueError):
                            pass
                elif isinstance(item, (dict, list)):
                    walk(item)
        elif isinstance(v, list):
            for item in v:
                walk(item)
    walk(value)
    return found[:100]


def highlight(ids):
    if ids:
        post_host("agentHighlight", {"ids": ids})


def post_host(route, payload):
    try:
        base = __import__("os").environ.get("NANOCAD_API_BASE", "http://127.0.0.1:8734/api").rstrip("/")
        from urllib.parse import urlparse
        u = urlparse(base)
        if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1"):
            return
        req = Request(base + "/" + route, json.dumps(payload).encode(),
                      {"Content-Type": "application/json"}, method="POST")
        with OPENER.open(req, timeout=1.5):
            pass
    except Exception:
        pass  # Подсветка не влияет на выполнение инструмента.


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def valid(self):
        host = self.headers.get("Host", "").split(":")[0].lower()
        origin = self.headers.get("Origin")
        if host not in ("127.0.0.1", "localhost"):
            return False
        if origin:
            from urllib.parse import urlparse
            if urlparse(origin).hostname not in ("127.0.0.1", "localhost"):
                return False
        return True

    def do_GET(self):
        if not self.valid():
            self.send_error(403)
        elif self.path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.send_error(405)

    def reply(self, code, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
        self.send_response(code)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_POST(self):
        if not self.valid():
            self.send_error(403)
            return
        if self.path != "/mcp":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16 * 1024 * 1024:
                self.send_error(413)
                return
            message = json.loads(self.rfile.read(size))
            if not isinstance(message, dict):
                self.send_error(400)
                return
            with LOCK:
                params = message.get("params") or {}
                is_call = message.get("method") == "tools/call"
                name = str(params.get("name", ""))
                # The CAD bridge uses a drawing revision token. Even a temporary
                # highlight changes that token and invalidates the pending call.
                do_highlight = is_call and highlight_enabled(name) and ".review.overlay." not in name
                allow_id = name.startswith("spds__") or name.startswith("cad2__")
                highlight_active = False
                if do_highlight:
                    selected = handles(params.get("arguments", {}), allow_id)
                    if selected:
                        highlight(selected)
                        highlight_active = True
                try:
                    result = self.server.gateway.dispatch(message)
                    if do_highlight and isinstance(result, dict):
                        payload = result.get("result") or {}
                        ids = handles(payload)
                        # MCP often wraps a JSON result in text content.
                        for content in payload.get("content", []):
                            try:
                                decoded = json.loads(content.get("text", ""))
                                ids += handles(decoded)
                            except (ValueError, TypeError, AttributeError):
                                pass
                        if ids:
                            highlight(list(dict.fromkeys(ids))[:100])
                            highlight_active = True
                finally:
                    if highlight_active:
                        post_host("agentHighlightRelease", {})
            self.reply(202 if result is None else 200, result)
        except (ValueError, KeyError, TypeError):
            self.send_error(400)


def main():
    # Сначала занимаем порт, чтобы второй запуск не создавал дочерние процессы.
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    activity.start()
    try:
        server.gateway = Gateway(json.loads((ROOT / "backends.json").read_text(encoding="utf-8-sig")))
        try:
            server.serve_forever()
        finally:
            server.gateway.close()
    finally:
        server.server_close()
        activity.stop()


if __name__ == "__main__":
    main()
