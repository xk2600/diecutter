"""Git clone helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from diecutter.exceptions import RepositoryCloneFailed, RepositoryNotFound


def git_available() -> bool:
    return shutil.which("git") is not None


def clone(
    repo_url: str,
    clone_to_dir: Path | str,
    checkout: str | None = None,
    no_input: bool = False,
) -> Path:
    if not git_available():
        raise RepositoryCloneFailed("git is not installed")
    clone_to = Path(clone_to_dir)
    clone_to.mkdir(parents=True, exist_ok=True)
    name = repo_url.rstrip("/").split("/")[-1]
    if name.endswith(".git"):
        name = name[:-4]
    dest = clone_to / name
    env = os.environ.copy()
    if no_input:
        env["GIT_TERMINAL_PROMPT"] = "0"
    if dest.is_dir() and (dest / ".git").exists():
        result = subprocess.run(
            ["git", "-C", str(dest), "fetch", "--all", "--tags"],
            capture_output=True,
            text=True,
            env=env,
        )
        if result.returncode != 0:
            raise RepositoryCloneFailed(result.stderr or result.stdout)
    else:
        if dest.exists():
            shutil.rmtree(dest)
        result = subprocess.run(
            ["git", "clone", repo_url, str(dest)],
            capture_output=True,
            text=True,
            env=env,
        )
        if result.returncode != 0:
            raise RepositoryCloneFailed(result.stderr or result.stdout or f"clone failed: {repo_url}")
    if checkout:
        result = subprocess.run(
            ["git", "-C", str(dest), "checkout", checkout],
            capture_output=True,
            text=True,
            env=env,
        )
        if result.returncode != 0:
            raise RepositoryCloneFailed(result.stderr or f"checkout {checkout} failed")
    if not dest.is_dir():
        raise RepositoryNotFound(repo_url)
    return dest
