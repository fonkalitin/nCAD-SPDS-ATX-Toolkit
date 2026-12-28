"""Инвентарь исходников комплекта: путь, размер, SHA-256."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def inventory_dir(folder: Path) -> list[dict[str, object]]:
    rows = []
    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        rows.append(
            {
                "name": path.name,
                "path": str(path),
                "size": path.stat().st_size,
                "sha256": file_sha256(path),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Снять SHA-256 исходников комплекта")
    parser.add_argument("folder")
    parser.add_argument("--out")
    args = parser.parse_args()
    rows = inventory_dir(Path(args.folder))
    text = json.dumps(rows, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
