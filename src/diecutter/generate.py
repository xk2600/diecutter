"""Expand skel trees into the output directory."""

from __future__ import annotations

import fnmatch
import os
import shutil
from pathlib import Path
from typing import Any

from binaryornot.check import is_binary
from jinja2 import Environment, TemplateError, UndefinedError

from diecutter.environment import create_environment, render_string
from diecutter.exceptions import OutputDirError, UndefinedVariableError
from diecutter.utils import is_skipped


def _copy_only(rel: str, patterns: list[str]) -> bool:
    rel = rel.replace(os.sep, "/")
    return any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(Path(rel).name, pat) for pat in patterns)


def _render_path(env: Environment, path: str, context: dict[str, Any]) -> str | None:
    if "{{" not in path and "{%" not in path:
        return path
    try:
        rendered = render_string(env, path, context)
    except (UndefinedError, TemplateError) as exc:
        raise UndefinedVariableError(str(exc)) from exc
    if is_skipped(rendered):
        return None
    return str(rendered)


def generate_skel(
    skel_dir: Path,
    output_dir: Path,
    context: dict[str, Any],
    copy_without_render: list[str] | None = None,
    overwrite: bool = False,
    skip_if_exists: bool = False,
    newline: str | None = None,
) -> list[str]:
    """Render ``skel_dir`` into ``output_dir``. Returns relative written paths."""
    if not skel_dir.is_dir():
        return []
    output_dir.mkdir(parents=True, exist_ok=True)
    patterns = list(copy_without_render or [])
    search = [
        str(skel_dir),
        str(skel_dir.parent / "templates"),
        str(skel_dir.parent),
    ]
    env = create_environment(context, searchpath=search)
    written: list[str] = []

    for root, dirnames, filenames in os.walk(skel_dir):
        root_path = Path(root)
        rel_root = root_path.relative_to(skel_dir)
        rendered_parts: list[str] = []
        skip_branch = False
        if rel_root.parts != (".",) and str(rel_root) != ".":
            for part in rel_root.parts:
                rendered = _render_path(env, part, context)
                if rendered is None:
                    skip_branch = True
                    break
                rendered_parts.append(rendered)
        if skip_branch:
            dirnames[:] = []
            continue
        dest_root = output_dir.joinpath(*rendered_parts) if rendered_parts else output_dir

        kept_dirs: list[str] = []
        for dirname in list(dirnames):
            rendered = _render_path(env, dirname, context)
            if rendered is None:
                continue
            rel = str((rel_root / dirname).as_posix()) if str(rel_root) != "." else dirname
            if _copy_only(rel, patterns):
                src = root_path / dirname
                dst = dest_root / rendered
                if dst.exists() and not overwrite:
                    if skip_if_exists:
                        continue
                    raise OutputDirError(f"directory exists: {dst}")
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)
                written.append(str(Path(*rendered_parts, rendered)) if rendered_parts else rendered)
                continue
            kept_dirs.append(dirname)
            (dest_root / rendered).mkdir(parents=True, exist_ok=True)
        dirnames[:] = kept_dirs

        for filename in filenames:
            rendered_name = _render_path(env, filename, context)
            if rendered_name is None:
                continue
            src = root_path / filename
            dst = dest_root / rendered_name
            rel = str((rel_root / filename).as_posix()) if str(rel_root) != "." else filename
            dest_root.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                if skip_if_exists:
                    continue
                if not overwrite:
                    raise OutputDirError(f"file exists: {dst}")
            copy_file = _copy_only(rel, patterns) or is_binary(str(src))
            rel_out = str(dst.relative_to(output_dir))
            if copy_file:
                shutil.copyfile(src, dst)
                shutil.copymode(src, dst)
            else:
                text = src.read_text(encoding="utf-8")
                try:
                    rendered = env.from_string(text).render(**context)
                except (UndefinedError, TemplateError) as exc:
                    raise UndefinedVariableError(f"{src}: {exc}") from exc
                if newline is not None:
                    rendered = rendered.replace("\r\n", "\n").replace("\n", newline)
                dst.write_text(rendered, encoding="utf-8")
                shutil.copymode(src, dst)
            written.append(rel_out)
    return written
