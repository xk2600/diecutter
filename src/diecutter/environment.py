"""Jinja2 environment factory."""

from __future__ import annotations

from typing import Any

from jinja2 import BaseLoader, ChoiceLoader, Environment, FileSystemLoader, StrictUndefined

from diecutter.extensions import DEFAULT_EXTENSIONS
from diecutter.exceptions import InvalidDieSpec

JINJA_OBJECT = "die"


def create_environment(
    context: dict[str, Any],
    searchpath: list[str] | None = None,
) -> Environment:
    ns = context.get(JINJA_OBJECT) or {}
    env_vars = dict(ns.get("jinja2_env_vars") or {})
    extra_ext = list(ns.get("extensions") or [])
    extensions = DEFAULT_EXTENSIONS + extra_ext
    loader: BaseLoader | None = None
    if searchpath:
        loader = ChoiceLoader([FileSystemLoader(p) for p in searchpath if p])
    try:
        env = Environment(
            loader=loader,
            undefined=StrictUndefined,
            keep_trailing_newline=True,
            extensions=extensions,
            **env_vars,
        )
    except Exception as exc:
        raise InvalidDieSpec(f"Unable to create Jinja environment: {exc}") from exc
    return env


def render_string(env: Environment, template: str, context: dict[str, Any]) -> str:
    return env.from_string(template).render(**context)
