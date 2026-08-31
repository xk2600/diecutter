"""Small helpers."""

from __future__ import annotations

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class SkipRender(str):
    """Sentinel returned by ``renderif`` when a path should be omitted."""

    def __new__(cls) -> SkipRender:
        return super().__new__(cls, "")

    def __bool__(self) -> bool:
        return False


def rmtree(path: Path | str) -> None:
    shutil.rmtree(path, ignore_errors=True)


@contextmanager
def work_in(path: Path | str) -> Iterator[None]:
    prev = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(prev)


def is_skipped(value: object) -> bool:
    if isinstance(value, SkipRender):
        return True
    if value is None:
        return True
    text = str(value).strip()
    return text == ""
