"""Interactive and no-input prompting."""

from __future__ import annotations

from typing import Any

import yaml
from jinja2 import Environment
from rich.prompt import Confirm, IntPrompt, Prompt

from diecutter.environment import JINJA_OBJECT
from diecutter.exceptions import CycleError, ValidationError
from diecutter.spec import InputDef
from diecutter.validate import eval_when, finalize_value


def topo_sort(inputs: list[InputDef]) -> list[InputDef]:
    by_name = {item.name: item for item in inputs}
    visited: dict[str, int] = {}
    ordered: list[InputDef] = []

    def visit(name: str) -> None:
        state = visited.get(name, 0)
        if state == 1:
            raise CycleError(f"depends_on cycle at {name}")
        if state == 2:
            return
        if name not in by_name:
            return
        visited[name] = 1
        for dep in by_name[name].depends_on:
            visit(dep)
        visited[name] = 2
        ordered.append(by_name[name])

    for item in inputs:
        visit(item.name)
    return ordered


def _render_default(env: Environment, value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, str) and ("{{" in value or "{%" in value):
        return env.from_string(value).render(**context)
    return value


def _choices_for(defn: InputDef, env: Environment, context: dict[str, Any], repo_dir: Any) -> list[Any]:
    if defn.choices_from:
        if "jinja" in defn.choices_from:
            expr = defn.choices_from["jinja"]
            rendered = env.from_string(expr).render(**context)
            try:
                loaded = yaml.safe_load(rendered)
            except yaml.YAMLError:
                loaded = None
            if not isinstance(loaded, list):
                # jinja may have produced a Python-like list via jsonify
                loaded = env.from_string(f"{{{{ {expr} | jsonify }}}}").render(**context) if False else loaded
            if isinstance(loaded, list):
                return loaded
            # Evaluate as Jinja expression to a list in a tiny template
            wrapped = env.from_string("{% set _c = " + expr.replace("{{", "").replace("}}", "") + " %}{{ _c | jsonify }}")
            try:
                loaded = yaml.safe_load(wrapped.render(**context))
                if isinstance(loaded, list):
                    return loaded
            except Exception:
                pass
            raise ValidationError(f"choices_from.jinja for {defn.name} did not yield a list")
        if "hook" in defn.choices_from:
            from diecutter.hooks import run_input_hook

            raw = run_input_hook(repo_dir, defn.choices_from["hook"], "", context)
            loaded = yaml.safe_load(str(raw))
            if not isinstance(loaded, list):
                raise ValidationError(f"choices_from.hook for {defn.name} must print a YAML list")
            return loaded
        if "command" in defn.choices_from:
            import subprocess

            result = subprocess.run(
                defn.choices_from["command"],
                shell=True,
                capture_output=True,
                text=True,
                cwd=str(repo_dir),
            )
            if result.returncode != 0:
                raise ValidationError(result.stderr or "choices_from.command failed")
            loaded = yaml.safe_load(result.stdout)
            if not isinstance(loaded, list):
                raise ValidationError(f"choices_from.command for {defn.name} must print a YAML list")
            return loaded
    if defn.choices is not None:
        return [_render_default(env, item, context) for item in defn.choices]
    return []


def _prompt_choice(defn: InputDef, choices: list[Any], default: Any) -> Any:
    if not choices:
        raise ValidationError(f"no choices for {defn.name}")
    label = defn.prompt or defn.name
    lines = [f"{i + 1} - {item}" for i, item in enumerate(choices)]
    default_idx = 1
    if default in choices:
        default_idx = choices.index(default) + 1
    selected = IntPrompt.ask(
        f"{label}\n" + "\n".join(lines) + "\nChoose",
        default=default_idx,
    )
    if selected < 1 or selected > len(choices):
        raise ValidationError("invalid choice")
    return choices[selected - 1]


def _prompt_one(
    defn: InputDef,
    default: Any,
    no_input: bool,
    extra: dict[str, Any],
) -> Any:
    if defn.name in extra:
        return extra[defn.name]
    if defn.name.startswith("_"):
        return default
    if no_input:
        return default
    label = defn.prompt or defn.name
    if defn.type == "bool":
        return Confirm.ask(label, default=bool(default) if default is not None else False)
    if defn.type == "int":
        return IntPrompt.ask(label, default=int(default) if default is not None else 0)
    if defn.type == "mapping":
        raw = Prompt.ask(label, default=yaml.safe_dump(default) if default else "{}")
        loaded = yaml.safe_load(raw)
        if not isinstance(loaded, dict):
            raise ValidationError("expected a mapping")
        return loaded
    return Prompt.ask(label, default="" if default is None else str(default))


def prompt_for_inputs(
    inputs: list[InputDef],
    env: Environment,
    context: dict[str, Any],
    extra: dict[str, Any],
    no_input: bool,
    repo_dir: Any,
) -> dict[str, Any]:
    collected: dict[str, Any] = dict(context.get(JINJA_OBJECT) or {})
    for defn in topo_sort(inputs):
        if defn.name.startswith("_") and not defn.name.startswith("__"):
            collected[defn.name] = defn.default
            context[JINJA_OBJECT] = collected
            continue
        context[JINJA_OBJECT] = collected
        if defn.when and not eval_when(defn.when, env, context):
            continue
        default = _render_default(env, defn.default, context)
        choices = _choices_for(defn, env, context, repo_dir) if defn.type == "choice" else []
        if defn.type == "choice" and choices and default not in choices:
            default = choices[0]
        while True:
            try:
                if defn.type == "choice" and not no_input and defn.name not in extra:
                    value = _prompt_choice(defn, choices, default)
                else:
                    value = _prompt_one(defn, default, no_input, extra)
                if defn.type == "choice" and choices:
                    defn = InputDef(**{**defn.__dict__, "choices": choices})
                value = finalize_value(defn, value, context, repo_dir)
                break
            except ValidationError:
                if no_input and defn.name not in extra:
                    raise
                if no_input:
                    raise
                # re-prompt
                continue
        collected[defn.name] = value
        context[JINJA_OBJECT] = collected
    return collected
