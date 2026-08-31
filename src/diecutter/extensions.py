"""Built-in Jinja2 extensions."""

from __future__ import annotations

import json
import string
import uuid
from datetime import datetime, timezone
from secrets import choice
from typing import Any

from jinja2 import Environment, nodes
from jinja2.ext import Extension
from slugify import slugify as pyslugify

from diecutter.utils import SkipRender


def renderif(value: Any, condition: Any) -> Any:
    """Return ``value`` when ``condition`` is true; otherwise skip/empty."""
    if condition:
        return value
    return SkipRender()


class JsonifyExtension(Extension):
    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)

        def jsonify(obj: Any, indent: int = 4) -> str:
            return json.dumps(obj, sort_keys=True, indent=indent)

        environment.filters["jsonify"] = jsonify


class SlugifyExtension(Extension):
    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)
        environment.filters["slugify"] = pyslugify


class RandomStringExtension(Extension):
    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)

        def random_ascii_string(length: int, punctuation: bool = False) -> str:
            corpus = string.ascii_letters
            if punctuation:
                corpus += string.punctuation
            return "".join(choice(corpus) for _ in range(length))

        environment.globals["random_ascii_string"] = random_ascii_string


class UUIDExtension(Extension):
    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)
        environment.globals["uuid4"] = lambda: str(uuid.uuid4())


class RenderIfExtension(Extension):
    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)
        environment.filters["renderif"] = renderif


class TimeExtension(Extension):
    """``{% now 'utc' %}`` with optional format and +/- offset."""

    tags = {"now"}

    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)
        environment.extend(datetime_format="%Y-%m-%d")

    def _now(self, tz_name: str, fmt: str | None) -> str:
        tz = timezone.utc if str(tz_name).lower() in {"utc", "z"} else None
        stamp = datetime.now(tz=tz or timezone.utc)
        return stamp.strftime(fmt or self.environment.datetime_format)  # type: ignore[attr-defined]

    def parse(self, parser: Any) -> nodes.Output:
        lineno = next(parser.stream).lineno
        timezone_node = parser.parse_expression()
        format_node: nodes.Node
        if parser.stream.skip_if("comma"):
            format_node = parser.parse_expression()
        else:
            format_node = nodes.Const(None)
        call = self.call_method("_now", [timezone_node, format_node], lineno=lineno)
        return nodes.Output([call], lineno=lineno)


DEFAULT_EXTENSIONS = [
    "diecutter.extensions.JsonifyExtension",
    "diecutter.extensions.SlugifyExtension",
    "diecutter.extensions.RandomStringExtension",
    "diecutter.extensions.UUIDExtension",
    "diecutter.extensions.RenderIfExtension",
    "diecutter.extensions.TimeExtension",
]
