# -*- coding: utf-8 -*-
"""Проверка локальных ссылок и inline-путей в документации комплекта."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {
    ".git",
    "__pycache__",
    "runtime",
    "upstream",
    "vendor",
    "node_modules",
}
REPO_ROOTS = {
    ".cursor",
    ".github",
    "docs",
    "examples",
    "knowledge",
    "licenses",
    "PRPR_APISTART_NC",
    "references",
    "schemas",
    "skills",
    "tests",
    "tools",
    "vendor",
}
BUILD_PARTS = {"bin", "dist", "obj"}
FILE_EXT = re.compile(
    r"\.(md|py|json|cs|dll|txt|yml|yaml|ps1|chm|toml|xml|csv|html)$",
    re.I,
)
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
INLINE = re.compile(r"`([^`]+)`")
URL_PREFIXES = ("http://", "https://", "mailto:")
COMMAND_PREFIXES = (
    "python",
    "powershell",
    "pwsh",
    "dotnet",
    "git ",
    "pip ",
)
MCP_METHODS = {"tools/list", "tools/call"}
EXTERNAL_MARKERS = (
    "%programdata%",
    "%localappdata%",
    "program files",
    "bin_nplat/",
    "bin_nplat\\",
    "hostmgd.dll",
    "hostdbmgd.dll",
    "ncad.exe",
    "ncads.exe",
    "nanospds\\",
    "nanospds/",
    "help/spds.chm",
    "userdata",
)
SESSION_LEXICON = re.compile(
    r"вчера|в этой сессии|в сессии|пользователь попросил|пользователь велел|"
    r"handoff|SESSION_HANDOFF",
    re.I,
)
PERSONAL_PATH = re.compile(r"[A-Za-z]:[\\/]Users[\\/]|/Users/|/home/")
PRIVATE_NAMES = re.compile(
    r"Nano-MCP-combine|nCAD_Base|nCAD-SPDS-ATX(?!-Toolkit)|PRPR_ATX|_MAIN_" + r"FullStack_",
    re.I,
)


def owned_markdown(root: Path) -> list[Path]:
    files = []
    resolved_root = root.resolve()
    for path in resolved_root.rglob("*.md"):
        rel_parts = path.resolve().relative_to(resolved_root).parts
        if any(part in SKIP_PARTS for part in rel_parts):
            continue
        files.append(path)
    return sorted(files)


def is_url(target: str) -> bool:
    return target.startswith(URL_PREFIXES)


def looks_like_command(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered.startswith(COMMAND_PREFIXES):
        return True
    if " --" in value or value.startswith("-"):
        return True
    return False


def is_template(value: str) -> bool:
    return (
        "<" in value
        or ">" in value
        or "{" in value
        or "}" in value
        or "*" in value
        or "..." in value
    )


def is_runtime_artifact(value: str) -> bool:
    normalized = value.replace("\\", "/")
    return normalized.startswith("runtime/") or "/runtime/" in normalized


def is_external_dependency(value: str) -> bool:
    lowered = value.replace("\\", "/").lower()
    return any(marker.replace("\\", "/") in lowered for marker in EXTERNAL_MARKERS)


def is_build_artifact(value: str) -> bool:
    parts = {part.lower() for part in value.replace("\\", "/").split("/") if part}
    return bool(parts & BUILD_PARTS)


def first_segment(value: str) -> str:
    return value.replace("\\", "/").lstrip("./").split("/", 1)[0]


def looks_like_inline_path(value: str) -> bool:
    if not value or " " in value.strip():
        return False
    if is_url(value) or looks_like_command(value) or is_template(value):
        return False
    if is_runtime_artifact(value) or is_external_dependency(value) or is_build_artifact(value):
        return False
    if value.startswith(("/", "#")):
        return False
    if value in MCP_METHODS:
        return False
    if "/" not in value and "\\" not in value:
        return False
    if re.fullmatch(r"[A-Za-z0-9_./\\-]+", value) is None:
        return False
    normalized = value.replace("\\", "/").rstrip("/")
    if re.fullmatch(r"docs/\d+", normalized):
        return False
    if normalized.startswith("../") or first_segment(normalized) in REPO_ROOTS:
        return True
    return bool(FILE_EXT.search(normalized))


def candidate_paths(source: Path, target: str, root: Path) -> list[Path]:
    raw = target.split()[0].strip("<>")
    path = raw.split("#", 1)[0].replace("\\", "/")
    candidates = [
        (source.parent / path).resolve(),
        (root / path).resolve(),
    ]
    if path.startswith("vendor/"):
        candidates.append((root / "tools" / "nanocad-combine" / path).resolve())
    if path.startswith("licenses/") or path.rstrip("/") == "licenses":
        candidates.append(
            (root / "tools" / "nanocad-combine" / "vendor" / "cad" / path.rstrip("/")).resolve()
        )
    return candidates


def target_exists(source: Path, target: str, root: Path) -> bool:
    return any(candidate.exists() for candidate in candidate_paths(source, target, root))


def repo_relative(path: Path, root: Path) -> str:
    return str(path.resolve().relative_to(Path(root).resolve())).replace("\\", "/")


def check_markdown_file(path: Path, root: Path) -> tuple[list[dict], list[dict]]:
    failures = []
    advisories = []
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = repo_relative(path, root)
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in MD_LINK.finditer(line):
            href = match.group(1).strip()
            if is_url(href) or href.startswith("#"):
                continue
            target = href.split()[0].strip("<>")
            file_part = target.split("#", 1)[0]
            if not file_part:
                continue
            if (
                is_template(file_part)
                or is_runtime_artifact(file_part)
                or is_external_dependency(file_part)
                or is_build_artifact(file_part)
            ):
                continue
            if not target_exists(path, file_part, root):
                failures.append(
                    {
                        "file": rel,
                        "line": lineno,
                        "kind": "markdown",
                        "target": file_part,
                    }
                )
        for match in INLINE.finditer(line):
            value = match.group(1).strip()
            if not looks_like_inline_path(value):
                continue
            if not target_exists(path, value, root):
                failures.append(
                    {
                        "file": rel,
                        "line": lineno,
                        "kind": "inline",
                        "target": value,
                    }
                )
        session = SESSION_LEXICON.search(line)
        if session:
            advisories.append(
                {"file": rel, "line": lineno, "kind": "session", "target": session.group(0)}
            )
        personal = PERSONAL_PATH.search(line)
        if personal:
            advisories.append(
                {
                    "file": rel,
                    "line": lineno,
                    "kind": "personal_path",
                    "target": personal.group(0),
                }
            )
        private = PRIVATE_NAMES.search(line)
        if private:
            advisories.append(
                {
                    "file": rel,
                    "line": lineno,
                    "kind": "private_name",
                    "target": private.group(0),
                }
            )
    return failures, advisories


def run_check(root: Path) -> dict:
    root = Path(root).resolve()
    failures = []
    advisories = []
    files = owned_markdown(root)
    for path in files:
        file_failures, file_advisories = check_markdown_file(path, root)
        failures.extend(file_failures)
        advisories.extend(file_advisories)
    return {
        "root": str(root),
        "files": len(files),
        "failures": failures,
        "advisories": advisories,
    }


def print_report(report: dict) -> None:
    for item in report["failures"]:
        print(f"{item['file']}:{item['line']}: {item['kind']} {item['target']}")
    if report["advisories"]:
        print("advisory:")
        for item in report["advisories"]:
            print(f"{item['file']}:{item['line']}: {item['kind']} {item['target']}")
    print(
        f"files={report['files']} failures={len(report['failures'])} advisories={len(report['advisories'])}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Проверка документации комплекта")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--json-out", default="")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    report = run_check(root)
    print_report(report)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
