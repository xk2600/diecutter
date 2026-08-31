"""Type coercion, regex/range checks, and per-input hooks."""

from __future__ import annotations

import re
from typing import Any

from jinja2 import Environment

from diecutter.exceptions import ValidationError
from diecutter.hooks import run_input_hook
from diecutter.spec import InputDef


def coerce(value: Any, itype: str) -> Any:
    if value is None:
        return None
    if itype == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"1", "true", "t", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "f", "no", "n", "off"}:
            return False
        raise ValidationError(f"not a boolean: {value!r}")
    if itype == "int":
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"not an int: {value!r}") from exc
    if itype == "float":
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"not a float: {value!r}") from exc
    if itype == "mapping":
        if isinstance(value, dict):
            return value
        raise ValidationError("mapping input must be a mapping")
    if itype == "choice":
        return value
    return str(value)


def apply_validate(defn: InputDef, value: Any) -> Any:
    rules = defn.validate or {}
    if defn.type in {"int", "float"} and value is not None:
        if "min" in rules and value < rules["min"]:
            raise ValidationError(f"{defn.name} must be >= {rules['min']}")
        if "max" in rules and value > rules["max"]:
            raise ValidationError(f"{defn.name} must be <= {rules['max']}")
    pattern = rules.get("regex")
    if pattern and value is not None:
        if not re.fullmatch(str(pattern), str(value)):
            raise ValidationError(f"{defn.name} does not match /{pattern}/")
    return value


def finalize_value(
    defn: InputDef,
    value: Any,
    context: dict[str, Any],
    repo_dir: Any,
) -> Any:
    coerced = coerce(value, defn.type)
    apply_validate(defn, coerced)
    if defn.hook:
        from pathlib import Path

        coerced = run_input_hook(Path(repo_dir), defn.hook, coerced, context)
        coerced = coerce(coerced, defn.type)
        apply_validate(defn, coerced)
    if defn.type == "choice" and defn.choices is not None:
        rendered_choices = defn.choices
        if coerced not in rendered_choices and str(coerced) not in [str(c) for c in rendered_choices]:
            raise ValidationError(f"{defn.name} must be one of {rendered_choices}")
    return coerced


def eval_when(expr: str | None, env: Environment, context: dict[str, Any]) -> bool:
    if not expr:
        return True
    result = env.from_string(f"{{{{ {expr} }}}}").render(**context) if "{{" not in expr else env.from_string(expr).render(**context)
    text = str(result).strip().lower()
    if text in {"", "false", "0", "none", "no"}:
        return False
    return True
