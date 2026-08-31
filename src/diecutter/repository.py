"""Resolve die URIs to local directories."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import requests

from diecutter.exceptions import InvalidDieSpec, RepositoryNotFound
from diecutter.spec import split_uri_ref
from diecutter.vcs import clone

REPO_URL = re.compile(
    r"^(((git|ssh|file|https?)://)|(\w+@[\w.]+))",
    re.IGNORECASE,
)


def is_repo_url(value: str) -> bool:
    return bool(REPO_URL.match(value))


def is_zip(value: str) -> bool:
    return value.lower().endswith(".zip")


def expand_abbreviations(template: str, abbreviations: dict[str, str]) -> str:
    if template in abbreviations:
        return abbreviations[template]
    prefix, sep, rest = template.partition(":")
    if sep and prefix in abbreviations:
        return abbreviations[prefix].format(rest)
    return template


def _unzip(src: Path, dest_parent: Path, password: str | None) -> Path:
    dest_parent.mkdir(parents=True, exist_ok=True)
    extract_to = dest_parent / src.stem
    if extract_to.exists():
        shutil.rmtree(extract_to)
    extract_to.mkdir(parents=True)
    pwd = password.encode() if password else None
    with zipfile.ZipFile(src) as zf:
        zf.extractall(extract_to, pwd=pwd)
    entries = [p for p in extract_to.iterdir() if not p.name.startswith(".")]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extract_to


def determine_repo_dir(
    template: str,
    abbreviations: dict[str, str],
    clone_to_dir: Path | str,
    checkout: str | None = None,
    no_input: bool = False,
    password: str | None = None,
    directory: str | None = None,
) -> tuple[Path, bool]:
    """Return (repo_dir, cleanup). cleanup True means caller may delete a temp dir."""
    uri, uri_ref = split_uri_ref(template)
    checkout = checkout or uri_ref
    expanded = expand_abbreviations(uri, abbreviations)
    cleanup = False
    repo: Path

    if is_zip(expanded):
        password = password or os.environ.get("DIECUTTER_REPO_PASSWORD")
        tmp = Path(tempfile.mkdtemp(prefix="diecutter-zip-"))
        cleanup = True
        if expanded.startswith("http://") or expanded.startswith("https://"):
            response = requests.get(expanded, timeout=60)
            response.raise_for_status()
            zpath = tmp / "die.zip"
            zpath.write_bytes(response.content)
        else:
            zpath = Path(expanded).expanduser().resolve()
            if not zpath.is_file():
                raise RepositoryNotFound(expanded)
        repo = _unzip(zpath, tmp, password)
    elif is_repo_url(expanded) or expanded.startswith("git@"):
        repo = clone(expanded, clone_to_dir, checkout=checkout, no_input=no_input)
    else:
        repo = Path(expanded).expanduser()
        if not repo.is_dir():
            raise RepositoryNotFound(str(repo))
        repo = repo.resolve()
        if checkout and (repo / ".git").exists():
            clone(str(repo), clone_to_dir, checkout=checkout, no_input=no_input)
            dest = Path(clone_to_dir) / repo.name
            if dest.is_dir():
                repo = dest

    if directory:
        repo = repo / directory

    if not (repo / "die.yml").is_file():
        raise InvalidDieSpec(f"no die.yml in {repo}")
    return repo, cleanup
