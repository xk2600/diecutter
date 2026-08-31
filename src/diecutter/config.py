"""User configuration (~/.diecutter.yml)."""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

from diecutter.exceptions import ConfigError

USER_CONFIG_PATH = Path.home() / ".diecutter.yml"

BUILTIN_ABBREVIATIONS = {
    "gh": "https://github.com/{0}.git",
    "gl": "https://gitlab.com/{0}.git",
    "bb": "https://bitbucket.org/{0}",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "dies_dir": str(Path.home() / ".diecutter" / "dies"),
    "default_context": {},
    "abbreviations": dict(BUILTIN_ABBREVIATIONS),
}


def _expand(path: str) -> str:
    return os.path.expanduser(os.path.expandvars(path))


def merge_configs(default: dict[str, Any], overwrite: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(default)
    for key, value in overwrite.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_configs(merged[key], value)
        else:
            merged[key] = value
    return merged


def get_user_config(
    config_file: str | Path | None = None,
    default_config: bool = False,
) -> dict[str, Any]:
    if default_config:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg["dies_dir"] = _expand(cfg["dies_dir"])
        return cfg

    path = Path(config_file) if config_file else None
    if path is None:
        env = os.environ.get("DIECUTTER_CONFIG")
        path = Path(env) if env else USER_CONFIG_PATH

    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if path.is_file():
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise ConfigError(f"Unable to parse {path}") from exc
        if not isinstance(loaded, dict):
            raise ConfigError(f"Top-level of {path} must be a mapping")
        cfg = merge_configs(cfg, loaded)

    cfg["dies_dir"] = _expand(str(cfg["dies_dir"]))
    return cfg
