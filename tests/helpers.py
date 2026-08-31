"""Helpers for building fixture dies."""

from __future__ import annotations

from pathlib import Path


def write_die(root: Path, die_yml: str, files: dict[str, str], skel: str = "skel") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "die.yml").write_text(die_yml.strip() + "\n", encoding="utf-8")
    for rel, content in files.items():
        path = root / skel / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root
