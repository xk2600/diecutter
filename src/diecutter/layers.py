"""Layer records, git branches, apply, and update/replay."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import yaml
from rich.prompt import Prompt

from diecutter.exceptions import MergeConflictError
from diecutter.gitutil import GitError, GitRepo

DIECUTTER_YML = ".diecutter.yml"
STACK_BRANCH = "diecutter/stack"


def load_state(project_dir: Path) -> dict[str, Any]:
    path = project_dir / DIECUTTER_YML
    if not path.is_file():
        return {"version": 1, "layers": []}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data.setdefault("version", 1)
    data.setdefault("layers", [])
    return data


def save_state(project_dir: Path, state: dict[str, Any]) -> None:
    path = project_dir / DIECUTTER_YML
    path.write_text(yaml.safe_dump(state, sort_keys=False), encoding="utf-8")


def append_layer(
    project_dir: Path,
    name: str,
    uri: str | None,
    ref: str | None,
    inputs: dict[str, Any],
) -> dict[str, Any]:
    state = load_state(project_dir)
    layers = [layer for layer in state["layers"] if layer.get("name") != name]
    layers.append({"name": name, "uri": uri, "ref": ref, "inputs": inputs})
    state["layers"] = layers
    save_state(project_dir, state)
    return state


def layer_branch(name: str) -> str:
    safe = re.sub(r"[^\w.\-]+", "-", name).strip("-") or "layer"
    return f"diecutter/{safe}"


def replay_branch_name(ref: str) -> str:
    safe = re.sub(r"[^\w.\-]+", "-", ref).strip("-") or "update"
    return f"{safe}-replay"


def ensure_git(project_dir: Path) -> GitRepo:
    repo = GitRepo(project_dir)
    if not repo.exists():
        repo.init("main")
    return repo


def snapshot_layer(project_dir: Path, layer_name: str, message: str) -> None:
    repo = ensure_git(project_dir)
    current = repo.current_branch()
    repo.commit(message)
    repo.branch_at(STACK_BRANCH)
    repo.branch_at(layer_branch(layer_name))
    if current and current != repo.current_branch():
        try:
            repo.checkout(current)
        except GitError:
            pass


def apply_layer_git(project_dir: Path, layer_name: str, message: str) -> None:
    """Commit generated files onto diecutter/<layer> and merge into diecutter/stack."""
    repo = ensure_git(project_dir)
    original = repo.current_branch()
    if not repo.has_branch(STACK_BRANCH):
        repo.branch_at(STACK_BRANCH)
    repo.checkout(STACK_BRANCH)
    repo.commit(message)
    repo.branch_at(layer_branch(layer_name))
    if original != STACK_BRANCH:
        try:
            repo.checkout(original)
            repo.run("checkout", STACK_BRANCH, "--", ".", check=False)
        except GitError:
            repo.checkout(STACK_BRANCH)


def walk_conflicts(
    repo: GitRepo,
    updated_files: set[str],
    strategy: str,
    prompt: Callable[..., str] | None = None,
) -> None:
    conflicts = repo.conflicted_files()
    if not conflicts:
        return
    ask = prompt or Prompt.ask
    for path in conflicts:
        if strategy == "abort":
            raise MergeConflictError(f"conflict in {path}")
        if path not in updated_files and strategy == "prompt":
            choice = "main"
        elif strategy == "diecutter":
            choice = "diecutter"
        elif strategy == "main":
            choice = "main"
        else:
            choice = ask(
                f"Conflict in {path} (diecutter/main/edit)",
                choices=["diecutter", "main", "edit"],
                default="diecutter",
            )
        if choice == "diecutter":
            repo.checkout_ours(path)
        elif choice == "main":
            repo.checkout_theirs(path)
        else:
            ask(f"Resolve {path} in your editor, then press enter")
            repo.run("add", "--", path)
    if repo.conflicted_files():
        raise MergeConflictError("unresolved conflicts remain")
    repo.run("commit", "-m", "diecutter: merge main into replay", check=False)


def open_merge_request(repo: GitRepo, branch: str, title: str) -> str | None:
    url = repo.origin_url() or ""
    if "github.com" in url:
        cmd = ["gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body", title]
    elif "gitlab" in url:
        cmd = ["glab", "mr", "create", "--target-branch", "main", "--source-branch", branch, "--title", title, "--yes"]
    else:
        return None
    if shutil.which(cmd[0]) is None:
        return None
    result = subprocess.run(cmd, cwd=str(repo.path), capture_output=True, text=True)
    if result.returncode != 0:
        return result.stderr.strip() or None
    return (result.stdout or "").strip() or "opened"
