"""Stdio MCP gateway. Upstream tool schemas and results are forwarded unchanged."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import uuid
import activity

ROOT = Path(__file__).resolve().parent
VERSION = "2025-03-26"


def _hidden_python():
    """Дочерние MCP без консоли: pythonw, даже если шлюз запущен через python.exe."""
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe":
        candidate = exe.with_name("pythonw.exe")
        if candidate.exists():
            return str(candidate)
    return str(exe)


class Upstream:
    def __init__(self, command, cwd):
        self.command, self.cwd = command, cwd
        self.proc = None
        self.messages = queue.Queue()
        self.sequence = 0

    def send(self, message):
        self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def start(self):
        self.proc = subprocess.Popen(self.command, cwd=self.cwd, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=sys.stderr,
                                     text=True, encoding="utf-8", bufsize=1,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                     env={**os.environ, "PYTHONUTF8": "1", **({"DOTNET_ROOT": str(ROOT.parents[1] / "runtime/dotnet")} if (ROOT.parents[1] / "runtime/dotnet/dotnet.exe").exists() else {})})
        def read():
            try:
                for line in self.proc.stdout:
                    try:
                        self.messages.put(json.loads(line))
                    except ValueError:
                        self.messages.put(RuntimeError("Upstream emitted invalid JSON"))
            finally:
                self.messages.put(EOFError("Upstream closed"))
        threading.Thread(target=read, daemon=True).start()
        self.request("initialize", {"protocolVersion": VERSION, "capabilities": {},
                                    "clientInfo": {"name": "nanocad-combine", "version": "0.1.0"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def request(self, method, params):
        self.sequence += 1
        ident = self.sequence
        self.send({"jsonrpc": "2.0", "id": ident, "method": method, "params": params})
        while True:
            msg = self.messages.get(timeout=180)
            if isinstance(msg, Exception):
                raise msg
            if msg.get("id") != ident or "method" in msg:
                if "method" in msg and "id" in msg:
                    self.send({"jsonrpc": "2.0", "id": msg["id"], "error": {
                        "code": -32601, "message": "Client requests unsupported by gateway"}})
                continue
            if "error" in msg:
                raise RuntimeError(str(msg["error"]))
            return msg.get("result", {})

    def close(self):
        if not self.proc:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        for stream in (self.proc.stdin, self.proc.stdout):
            if stream:
                stream.close()


class Gateway:
    def __init__(self, config):
        self.backends = {}
        self.errors = {}
        self.routes = {}
        self.tools = []
        for name, spec in config.items():
            command = [os.path.expandvars(str(x)).replace("{root}", str(ROOT)).replace("{python}", _hidden_python())
                       for x in spec["command"]]
            cwd = os.path.expandvars(spec.get("cwd", "{root}")).replace("{root}", str(ROOT))
            backend = Upstream(command, cwd)
            try:
                backend.start()
                found = []
                cursor = None
                while True:
                    page = backend.request("tools/list", {"cursor": cursor} if cursor else {})
                    found.extend(page.get("tools", []))
                    cursor = page.get("nextCursor")
                    if not cursor:
                        break
                # Upstream may list the same name more than once. Its dispatcher
                # resolves by name, so publish the last schema once.
                unique = {tool["name"]: tool for tool in found}
                excluded = set(spec.get("exclude_names", []))
                fragments = tuple(spec.get("exclude_name_fragments", []))
                for tool in unique.values():
                    original = tool["name"]
                    if original in excluded or any(part in original for part in fragments):
                        continue
                    public = name + "__" + original
                    if public in self.routes:
                        raise ValueError("Duplicate tool name: " + public)
                    self.routes[public] = (backend, original)
                    self.tools.append(dict(tool, name=public))
                self.backends[name] = backend
            except Exception as exc:
                backend.close()
                self.errors[name] = str(exc)
        self.tools.append({"name": "combine__status", "description": "List upstream availability and tool counts.",
                           "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}})

    def dispatch(self, msg):
        method = msg.get("method")
        params = msg.get("params") or {}
        if "id" not in msg:
            return None
        response = {"jsonrpc": "2.0", "id": msg["id"]}
        if method == "initialize":
            version = params.get("protocolVersion")
            response["result"] = {"protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25") else VERSION,
                                  "capabilities": {"tools": {}},
                                  "serverInfo": {"name": "nanocad-combine", "version": "0.1.0"}}
        elif method == "ping":
            response["result"] = {}
        elif method == "tools/list":
            response["result"] = {"tools": self.tools}
        elif method == "tools/call":
            name = params.get("name")
            try:
                if name == "combine__status":
                    counts = {key: sum(t["name"].startswith(key + "__") for t in self.tools)
                              for key in self.backends}
                    result = {"content": [{"type": "text", "text": json.dumps({"available": counts, "errors": self.errors}, ensure_ascii=False)}]}
                else:
                    backend, original = self.routes[name]
                    call_id = uuid.uuid4().hex
                    started = time.monotonic()
                    activity.emit("call", id=call_id, tool=name)
                    failed = True
                    try:
                        result = backend.request("tools/call", {"name": original, "arguments": params.get("arguments") or {}})
                        failed = bool(result.get("isError", False))
                    finally:
                        activity.emit("finish", id=call_id, tool=name, error=failed,
                                      duration=time.monotonic() - started)
                response["result"] = result
            except Exception as exc:
                response["result"] = {"isError": True, "content": [{"type": "text", "text":
                    str(exc) + ". If a write was submitted, check host state before retrying."}]}
        else:
            response["error"] = {"code": -32601, "message": "Method not found"}
        return response

    def close(self):
        for backend in self.backends.values():
            backend.close()


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    config_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "backends.json"
    activity.start()
    gateway = Gateway(json.loads(config_path.read_text(encoding="utf-8-sig")))
    try:
        for line in sys.stdin:
            try:
                response = gateway.dispatch(json.loads(line))
                if response is not None:
                    print(json.dumps(response, ensure_ascii=False), flush=True)
            except Exception as exc:
                print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}), flush=True)
    finally:
        gateway.close()
        activity.stop()


if __name__ == "__main__":
    main()
