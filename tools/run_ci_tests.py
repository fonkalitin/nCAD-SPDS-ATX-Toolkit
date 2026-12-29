"""Запуск набора tests с выводом ошибки в журнал GitHub Actions."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def emit_errors(blob: str) -> None:
    interesting = []
    for line in blob.splitlines():
        stripped = line.strip()
        if stripped.startswith(("FAIL:", "ERROR:", "AssertionError", "ImportError", "ModuleNotFoundError")):
            interesting.append(stripped)
        elif stripped.startswith("File ") or "Error:" in stripped:
            interesting.append(stripped)
    if not interesting:
        interesting = [line.strip() for line in blob.splitlines()[-30:] if line.strip()]
    for line in interesting[:40]:
        safe = line.replace("%", "%25")[:240]
        print(f"::error::{safe}")


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    sys.stdout.write(proc.stdout or "")
    sys.stderr.write(proc.stderr or "")
    if proc.returncode:
        emit_errors((proc.stdout or "") + "\n" + (proc.stderr or ""))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
