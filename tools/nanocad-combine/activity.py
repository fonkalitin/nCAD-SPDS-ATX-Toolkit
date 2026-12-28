"""Best-effort local activity events. Never records tool arguments or results."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "runtime/activity/events.jsonl"
SESSION = uuid.uuid4().hex
_lock = threading.Lock()
_stop = threading.Event()


def emit(kind, **fields):
    try:
        record = {"event": kind, "session": SESSION, "time": time.time(), **fields}
        with _lock:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def launch_ui():
    if os.environ.get("NANOCAD_ACTIVITY_UI") == "0":
        return
    try:
        python = ROOT / "runtime/nc2-venv/Scripts/pythonw.exe"
        if python.exists():
            subprocess.Popen([str(python), str(Path(__file__).with_name("activity_ui.py"))],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass


def start():
    emit("start")
    launch_ui()
    def heartbeat():
        while not _stop.wait(5):
            emit("heartbeat")
    threading.Thread(target=heartbeat, daemon=True).start()


def stop():
    _stop.set()
    emit("stop")
