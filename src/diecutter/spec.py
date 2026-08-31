"""Load, normalize, and merge die.yml specifications."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from diecutter.exceptions import InvalidDieSpec

RESERVED_ROOT = {
    "name",
    "skelroot",
    "pre_imports",
    "post_imports",
    "inputs",
    "copy_without_render",
    "templates",
    "extensions",
    "jinja2_env_vars",
    "hooks",
    "new_lines",
}

STRUCTURED_KEYS = {
    "type",
    "default",
    "prompt",
    "validate",
    "hook",
    "choices",
    "choices_from",
    "depends_on",
    "when",
}

VALID_TYPES = {"str", "bool", "int", "float", "choice", "mapping"}


@dataclass
class InputDef:
    name: str
    type: str = "str"
    default: Any = None
    prompt: str | None = None
    validate: dict[str, Any] | None = None
    hook: str | None = None
    choices: list[Any] | None = None
    choices_from: dict[str, Any] | None = None
    depends_on: list[str] = field(default_factory=list)
    when: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "default": self.default,
            "prompt": self.prompt,
            "validate": self.validate,
            "hook": self.hook,
            "choices": self.choices,
            "choices_from": self.choices_from,
            "depends_on": list(self.depends_on),
            "when": self.when,
        }


@dataclass
class TemplateRef:
    name: str
    path: str | None = None
    uri: str | None = None
    title: str | None = None
    description: str | None = None
    skelroot: str | None = None
    when: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "uri": self.uri,
            "title": self.title,
            "description": self.description,
            "skelroot": self.skelroot,
            "when": self.when,
        }


@dataclass
class ImportRef:
    uri: str
    ref: str | None = None


@dataclass
class DieSpec:
    name: str
    source_dir: Path
    uri: str | None = None
    ref: str | None = None
    skelroot: str = "skel"
    pre_imports: list[ImportRef] = field(default_factory=list)
    post_imports: list[ImportRef] = field(default_factory=list)
    inputs: list[InputDef] = field(default_factory=list)
    copy_without_render: list[str] = field(default_factory=list)
    templates: dict[str, TemplateRef] = field(default_factory=dict)
    extensions: list[str] = field(default_factory=list)
    jinja2_env_vars: dict[str, Any] = field(default_factory=dict)
    hooks: dict[str, Any] = field(default_factory=dict)
    new_lines: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def input_map(self) -> dict[str, InputDef]:
        return {item.name: item for item in self.inputs}


def _as_import(item: Any) -> ImportRef:
    if isinstance(item, str):
        uri, ref = split_uri_ref(item)
        return ImportRef(uri=uri, ref=ref)
    if isinstance(item, dict):
        uri = item.get("uri")
        if not uri:
            raise InvalidDieSpec("import mapping requires 'uri'")
        return ImportRef(uri=str(uri), ref=item.get("ref"))
    raise InvalidDieSpec(f"invalid import entry: {item!r}")


def split_uri_ref(value: str) -> tuple[str, str | None]:
    """Split ``repo.git@ref``; leave ``git@host:...`` intact unless ``.git@`` is present."""
    if ".git@" in value:
        base, ref = value.rsplit(".git@", 1)
        return f"{base}.git", ref
    prefix, sep, rest = value.partition(":")
    if sep and prefix in {"gh", "gl", "bb"} and "@" in rest:
        path, ref = rest.rsplit("@", 1)
        if "/" not in ref and ":" not in ref:
            return f"{prefix}:{path}", ref
    return value, None


def _infer_type(value: Any, structured: dict[str, Any] | None = None) -> str:
    if structured and structured.get("type"):
        declared = str(structured["type"])
        if declared not in VALID_TYPES:
            raise InvalidDieSpec(f"unknown input type {declared!r}")
        return declared
    if structured and structured.get("choices") is not None:
        return "choice"
    if structured and structured.get("choices_from") is not None:
        return "choice"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int) and not isinstance(value, bool):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, list):
        return "choice"
    if isinstance(value, dict):
        return "mapping"
    return "str"


def _is_structured(value: Any) -> bool:
    return isinstance(value, dict) and bool(STRUCTURED_KEYS.intersection(value))


def _normalize_input(name: str, value: Any) -> InputDef:
    if name.startswith("_") and not name.startswith("__"):
        return InputDef(name=name, type="str", default=value)
    if _is_structured(value):
        default = value.get("default")
        choices = value.get("choices")
        if choices is None and isinstance(default, list):
            choices = default
            default = default[0] if default else None
        itype = _infer_type(default, value)
        if itype == "choice" and choices is None and isinstance(default, list):
            choices = default
            default = default[0] if default else None
        depends = value.get("depends_on") or []
        if isinstance(depends, str):
            depends = [depends]
        validate = value.get("validate")
        if validate is not None and not isinstance(validate, dict):
            raise InvalidDieSpec(f"inputs.{name}.validate must be a mapping")
        choices_from = value.get("choices_from")
        if choices_from is not None and not isinstance(choices_from, dict):
            raise InvalidDieSpec(f"inputs.{name}.choices_from must be a mapping")
        return InputDef(
            name=name,
            type=itype,
            default=default if default is not None else (choices[0] if choices else None),
            prompt=value.get("prompt"),
            validate=validate,
            hook=value.get("hook"),
            choices=list(choices) if choices is not None else None,
            choices_from=choices_from,
            depends_on=list(depends),
            when=value.get("when"),
        )
    if isinstance(value, list):
        return InputDef(
            name=name,
            type="choice",
            default=value[0] if value else None,
            choices=list(value),
        )
    return InputDef(name=name, type=_infer_type(value), default=value)


def _normalize_template(name: str, value: Any) -> TemplateRef:
    if not isinstance(value, dict):
        raise InvalidDieSpec(f"templates.{name} must be a mapping")
    path = value.get("path")
    uri = value.get("uri")
    if bool(path) == bool(uri) and not (path or uri):
        raise InvalidDieSpec(f"templates.{name} requires path or uri")
    if path and uri:
        raise InvalidDieSpec(f"templates.{name} cannot set both path and uri")
    return TemplateRef(
        name=name,
        path=path,
        uri=uri,
        title=value.get("title") or name,
        description=value.get("description"),
        skelroot=value.get("skelroot"),
        when=value.get("when"),
    )


def load_die_yml(source_dir: Path, uri: str | None = None, ref: str | None = None) -> DieSpec:
    path = source_dir / "die.yml"
    if not path.is_file():
        raise InvalidDieSpec(f"no die.yml in {source_dir}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise InvalidDieSpec(f"invalid YAML in {path}") from exc
    if not isinstance(raw, dict):
        raise InvalidDieSpec(f"{path} must contain a mapping")

    inputs: list[InputDef] = []
    seen: set[str] = set()

    def add_input(defn: InputDef) -> None:
        if defn.name in seen:
            inputs[:] = [item for item in inputs if item.name != defn.name]
        else:
            seen.add(defn.name)
        inputs.append(defn)

    block = raw.get("inputs")
    if block is not None:
        if not isinstance(block, dict):
            raise InvalidDieSpec("inputs must be a mapping")
        for name, value in block.items():
            add_input(_normalize_input(str(name), value))

    for key, value in raw.items():
        if key in RESERVED_ROOT:
            continue
        add_input(_normalize_input(str(key), value))

    templates: dict[str, TemplateRef] = {}
    tblock = raw.get("templates") or {}
    if tblock and not isinstance(tblock, dict):
        raise InvalidDieSpec("templates must be a mapping")
    for name, value in tblock.items():
        templates[str(name)] = _normalize_template(str(name), value)

    name = str(raw.get("name") or source_dir.name)
    pre = [_as_import(item) for item in (raw.get("pre_imports") or [])]
    post = [_as_import(item) for item in (raw.get("post_imports") or [])]
    copy_globs = list(raw.get("copy_without_render") or [])
    extensions = list(raw.get("extensions") or [])
    jinja_vars = dict(raw.get("jinja2_env_vars") or {})
    hooks = dict(raw.get("hooks") or {})

    return DieSpec(
        name=name,
        source_dir=source_dir.resolve(),
        uri=uri,
        ref=ref,
        skelroot=str(raw.get("skelroot") or "skel"),
        pre_imports=pre,
        post_imports=post,
        inputs=inputs,
        copy_without_render=copy_globs,
        templates=templates,
        extensions=extensions,
        jinja2_env_vars=jinja_vars,
        hooks=hooks,
        new_lines=raw.get("new_lines"),
        raw=raw,
    )


def merge_input_lists(layers: list[list[InputDef]]) -> list[InputDef]:
    by_name: dict[str, InputDef] = {}
    order: list[str] = []
    for group in layers:
        for item in group:
            if item.name not in by_name:
                order.append(item.name)
            by_name[item.name] = item
    return [by_name[name] for name in order]


def merge_specs(base: DieSpec, overlay: DieSpec) -> DieSpec:
    templates = dict(base.templates)
    templates.update(overlay.templates)
    copy_globs = list(dict.fromkeys(base.copy_without_render + overlay.copy_without_render))
    extensions = list(dict.fromkeys(base.extensions + overlay.extensions))
    jinja_vars = dict(base.jinja2_env_vars)
    jinja_vars.update(overlay.jinja2_env_vars)
    hooks = dict(base.hooks)
    hooks.update(overlay.hooks)
    skelroot = overlay.skelroot if overlay.raw.get("skelroot") else base.skelroot
    return DieSpec(
        name=overlay.name,
        source_dir=overlay.source_dir,
        uri=overlay.uri or base.uri,
        ref=overlay.ref or base.ref,
        skelroot=skelroot,
        pre_imports=overlay.pre_imports,
        post_imports=overlay.post_imports,
        inputs=merge_input_lists([base.inputs, overlay.inputs]),
        copy_without_render=copy_globs,
        templates=templates,
        extensions=extensions,
        jinja2_env_vars=jinja_vars,
        hooks=hooks,
        new_lines=overlay.new_lines if overlay.new_lines is not None else base.new_lines,
        raw=overlay.raw,
    )


def resolve_skel_dir(spec: DieSpec, nested_skelroot: str | None = None) -> Path:
    env_root = os.environ.get("SKELROOT")
    if env_root:
        path = Path(env_root)
        return path if path.is_absolute() else spec.source_dir / path
    chosen = nested_skelroot or spec.skelroot or "skel"
    path = Path(chosen)
    return path if path.is_absolute() else spec.source_dir / path
