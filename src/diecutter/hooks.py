"""Die-level and per-input hook execution."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from jinja2 import Environment

from diecutter.environment import JINJA_OBJECT
from diecutter.exceptions import FailedHookError
from diecutter.utils import rmtree, work_in

HOOK_NAMES = ("pre_prompt", "pre_gen_project", "post_gen_project")


def _is_hook_file(path: Path, hook_name: str) -> bool:
    if path.name.endswith("~"):
        return False
    return path.stem == hook_name


def find_hook(repo_dir: Path, hook_name: str) -> Path | None:
    hooks_dir = repo_dir / "hooks"
    if not hooks_dir.is_dir():
        return None
    matches = [p for p in hooks_dir.iterdir() if p.is_file() and _is_hook_file(p, hook_name)]
    if not matches:
        return None
    if len(matches) > 1:
        raise FailedHookError(f"multiple {hook_name} hooks in {hooks_dir}")
    return matches[0]


def _run(script: Path, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    if script.suffix == ".py":
        cmd = [sys.executable, str(script)]
    else:
        if os.name != "nt":
            mode = script.stat().st_mode
            if not mode & stat.S_IXUSR:
                script.chmod(mode | stat.S_IXUSR)
        cmd = [str(script)]
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, env=run_env)


def run_hook(repo_dir: Path, hook_name: str, cwd: Path, env: Environment | None = None, context: dict[str, Any] | None = None) -> None:
    script = find_hook(repo_dir, hook_name)
    if script is None:
        return
    work_script = script
    tmp: Path | None = None
    if hook_name != "pre_prompt" and env is not None and context is not None:
        rendered = env.from_string(script.read_text(encoding="utf-8")).render(**context)
        tmp = Path(tempfile.mkdtemp(prefix="diecutter-hook-"))
        work_script = tmp / script.name
        work_script.write_text(rendered, encoding="utf-8")
        if script.suffix != ".py":
            work_script.chmod(work_script.stat().st_mode | stat.S_IXUSR)
    try:
        result = _run(work_script, cwd)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise FailedHookError(f"{hook_name} failed: {detail}")
    finally:
        if tmp is not None:
            rmtree(tmp)


def run_pre_prompt(repo_dir: Path) -> Path:
    """Copy the die to a temp dir and run pre_prompt there. Returns the dir to use."""
    if find_hook(repo_dir, "pre_prompt") is None:
        return repo_dir
    tmp = Path(tempfile.mkdtemp(prefix="diecutter-preprompt-"))
    dest = tmp / repo_dir.name
    shutil.copytree(repo_dir, dest)
    with work_in(dest):
        run_hook(dest, "pre_prompt", dest)
    return dest


def run_input_hook(
    repo_dir: Path,
    hook_rel: str,
    value: Any,
    context: dict[str, Any],
) -> Any:
    script = (repo_dir / hook_rel).resolve()
    if not str(script).startswith(str(repo_dir.resolve())):
        raise FailedHookError(f"hook path escapes die root: {hook_rel}")
    if not script.is_file():
        raise FailedHookError(f"input hook not found: {hook_rel}")
    env = {f"DIECUTTER_{key.upper()}": "" if val is None else str(val) for key, val in (context.get(JINJA_OBJECT) or {}).items()}
    env["DIECUTTER_INPUT"] = "" if value is None else str(value)
    result = subprocess.run(
        [sys.executable, str(script)] if script.suffix == ".py" else [str(script)],
        input="" if value is None else str(value),
        capture_output=True,
        text=True,
        cwd=str(repo_dir),
        env={**os.environ, **env},
    )
    if result.returncode != 0:
        raise FailedHookError((result.stderr or result.stdout or "input hook failed").strip())
    out = result.stdout.strip()
    return out if out != "" else value
