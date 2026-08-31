"""Thin git subprocess wrapper."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    pass


class GitRepo:
    def __init__(self, path: Path) -> None:
        self.path = path

    def run(self, *args: str, check: bool = True, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", "-C", str(self.path), *args],
            capture_output=True,
            text=True,
            input=input_text,
        )
        if check and result.returncode != 0:
            raise GitError(result.stderr or result.stdout or " ".join(args))
        return result

    def exists(self) -> bool:
        return (self.path / ".git").exists() or self.run("rev-parse", "--is-inside-work-tree", check=False).returncode == 0

    def init(self, branch: str = "main") -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["git", "init", "-b", branch, str(self.path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            subprocess.run(["git", "init", str(self.path)], check=True, capture_output=True)
            self.run("checkout", "-B", branch)
        self.run("config", "user.email", "diecutter@localhost")
        self.run("config", "user.name", "diecutter")

    def current_branch(self) -> str:
        result = self.run("rev-parse", "--abbrev-ref", "HEAD", check=False)
        if result.returncode != 0:
            return "main"
        return result.stdout.strip() or "main"

    def has_branch(self, name: str) -> bool:
        return self.run("rev-parse", "--verify", name, check=False).returncode == 0

    def checkout(self, name: str, create: bool = False) -> None:
        if create:
            self.run("checkout", "-B", name)
        else:
            self.run("checkout", name)

    def branch_at(self, name: str, start: str = "HEAD") -> None:
        if self.current_branch() == name:
            return
        self.run("branch", "-f", name, start)

    def add_all(self) -> None:
        self.run("add", "-A")

    def commit(self, message: str) -> None:
        self.add_all()
        status = self.run("status", "--porcelain")
        if not status.stdout.strip():
            return
        self.run("commit", "-m", message)

    def merge(self, name: str, no_ff: bool = False) -> subprocess.CompletedProcess[str]:
        args = ["merge", "--no-edit", name]
        if no_ff:
            args.append("--no-ff")
        return self.run(*args, check=False)

    def conflicted_files(self) -> list[str]:
        result = self.run("diff", "--name-only", "--diff-filter=U", check=False)
        return [line for line in result.stdout.splitlines() if line.strip()]

    def checkout_ours(self, path: str) -> None:
        self.run("checkout", "--ours", "--", path)
        self.run("add", "--", path)

    def checkout_theirs(self, path: str) -> None:
        self.run("checkout", "--theirs", "--", path)
        self.run("add", "--", path)

    def origin_url(self) -> str | None:
        result = self.run("remote", "get-url", "origin", check=False)
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None
