"""Dump die inputs and logic for MCP / agent consumption."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from diecutter.spec import DieSpec, InputDef, resolve_skel_dir

RENDERIF_RE = re.compile(r"renderif\s*\((.+?)\)", re.DOTALL)


def _scan_renderif(skel_dir: Path) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if not skel_dir.is_dir():
        return found
    for path in skel_dir.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = str(path.relative_to(skel_dir))
        for match in RENDERIF_RE.finditer(rel + "\n" + text):
            found.append({"path": rel, "condition": match.group(1).strip()})
    return found


def describe_spec(
    spec: DieSpec,
    children: list[dict[str, Any]] | None = None,
    import_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    skel = resolve_skel_dir(spec)
    return {
        "name": spec.name,
        "uri": spec.uri,
        "skelroot": spec.skelroot,
        "imports": import_info or {"pre": [i.uri for i in spec.pre_imports], "post": [i.uri for i in spec.post_imports]},
        "inputs": [item.to_dict() for item in spec.inputs if not item.name.startswith("_") or item.name.startswith("__")],
        "children": children or [ref.to_dict() for ref in spec.templates.values()],
        "logic": {"renderif": _scan_renderif(skel)},
    }


def input_schema_for_mcp(spec: DieSpec) -> list[InputDef]:
    return [item for item in spec.inputs if not (item.name.startswith("_") and not item.name.startswith("__"))]
