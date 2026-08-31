"""Orchestrate resolve → prompt → generate → layers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment
from rich.prompt import IntPrompt

from diecutter.config import get_user_config
from diecutter.describe import describe_spec
from diecutter.environment import JINJA_OBJECT, create_environment
from diecutter.exceptions import InvalidDieSpec, InvalidModeError
from diecutter.generate import generate_skel
from diecutter.hooks import run_hook, run_pre_prompt
from diecutter.gitutil import GitRepo
from diecutter.layers import (
    STACK_BRANCH,
    append_layer,
    apply_layer_git,
    ensure_git,
    layer_branch,
    load_state,
    open_merge_request,
    replay_branch_name,
    snapshot_layer,
    walk_conflicts,
)
from diecutter.prompt import prompt_for_inputs
from diecutter.repository import determine_repo_dir
from diecutter.spec import (
    DieSpec,
    ImportRef,
    TemplateRef,
    load_die_yml,
    merge_input_lists,
    resolve_skel_dir,
    split_uri_ref,
)
from diecutter.utils import rmtree
from diecutter.validate import eval_when


def _resolve_import(
    item: ImportRef,
    config: dict[str, Any],
    no_input: bool,
) -> tuple[DieSpec, Path, bool]:
    repo, cleanup = determine_repo_dir(
        item.uri,
        abbreviations=config["abbreviations"],
        clone_to_dir=config["dies_dir"],
        checkout=item.ref,
        no_input=no_input,
    )
    spec = load_die_yml(repo, uri=item.uri, ref=item.ref)
    return spec, repo, cleanup


def compose_die(
    spec: DieSpec,
    config: dict[str, Any],
    no_input: bool,
) -> tuple[DieSpec, list[tuple[str, Path]], list[str], list[str], list[Path]]:
    """Return merged spec, skel sequence, pre uris, post uris, temp dirs to clean."""
    temps: list[Path] = []
    pre_specs: list[DieSpec] = []
    post_specs: list[DieSpec] = []
    pre_uris: list[str] = []
    post_uris: list[str] = []

    pre_skels: list[tuple[str, Path]] = []
    post_skels: list[tuple[str, Path]] = []

    def walk(
        imports: list[ImportRef],
        bucket: list[DieSpec],
        uris: list[str],
        skels_acc: list[tuple[str, Path]],
    ) -> None:
        for item in imports:
            child, repo, cleanup = _resolve_import(item, config, no_input)
            if cleanup:
                temps.append(repo.parent if repo.parent.name.startswith("diecutter-") else repo)
            nested, skels, _, _, nested_temps = compose_die(child, config, no_input)
            temps.extend(nested_temps)
            bucket.append(nested)
            uris.append(item.uri)
            skels_acc.extend(skels)

    walk(spec.pre_imports, pre_specs, pre_uris, pre_skels)
    walk(spec.post_imports, post_specs, post_uris, post_skels)

    merged = spec
    for item in pre_specs:
        merged = _merge_keep_identity(item, merged, spec)
    for item in post_specs:
        merged = _merge_keep_identity(merged, item, spec)

    sequence: list[tuple[str, Path]] = list(pre_skels)
    self_skel = resolve_skel_dir(spec)
    if self_skel.is_dir():
        sequence.append((spec.name, self_skel))
    sequence.extend(post_skels)

    merged.inputs = merge_input_lists([s.inputs for s in pre_specs] + [spec.inputs] + [s.inputs for s in post_specs])
    templates = {}
    for source in pre_specs + [spec] + post_specs:
        templates.update(source.templates)
    merged.templates = templates
    merged.copy_without_render = list(
        dict.fromkeys(
            sum((s.copy_without_render for s in pre_specs + [spec] + post_specs), [])
        )
    )
    return merged, sequence, pre_uris, post_uris, temps


def _merge_keep_identity(base: DieSpec, overlay: DieSpec, identity: DieSpec) -> DieSpec:
    from diecutter.spec import merge_specs

    merged = merge_specs(base, overlay)
    merged.name = identity.name
    merged.source_dir = identity.source_dir
    merged.uri = identity.uri
    merged.ref = identity.ref
    merged.skelroot = identity.skelroot
    return merged


def _select_children(
    templates: dict[str, TemplateRef],
    env: Environment,
    context: dict[str, Any],
    extra: dict[str, Any],
    no_input: bool,
) -> list[TemplateRef]:
    if not templates:
        return []
    matched = [ref for ref in templates.values() if ref.when and eval_when(ref.when, env, context)]
    if matched:
        return matched
    with_when = [ref for ref in templates.values() if ref.when]
    without = [ref for ref in templates.values() if not ref.when]
    if with_when and not without:
        return []
    entries = without or list(templates.values())
    if extra.get("template") in templates:
        return [templates[str(extra["template"])]]
    if no_input or len(entries) == 1:
        return [entries[0]]
    lines = [f"{i + 1} - {ref.title} ({ref.description or ref.name})" for i, ref in enumerate(entries)]
    choice = IntPrompt.ask("Select template\n" + "\n".join(lines) + "\nChoose", default=1)
    return [entries[choice - 1]]


def _head_commit(repo_dir: Path) -> str | None:
    git = GitRepo(repo_dir)
    if not git.exists():
        return None
    result = git.run("rev-parse", "HEAD", check=False)
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _run_tree(
    spec: DieSpec,
    config: dict[str, Any],
    output_dir: Path,
    extra: dict[str, Any],
    no_input: bool,
    overwrite: bool,
    skip_if_exists: bool,
    accept_hooks: bool,
    parent_values: dict[str, Any] | None,
    stored_inputs: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[str]]:
    merged, skel_seq, _pre, _post, temps = compose_die(spec, config, no_input)
    written: list[str] = []
    try:
        work_dir = spec.source_dir
        if accept_hooks:
            work_dir = run_pre_prompt(spec.source_dir)
            if work_dir != spec.source_dir:
                temps.append(work_dir)
                spec = load_die_yml(work_dir, uri=spec.uri, ref=spec.ref)
                merged, skel_seq, _pre, _post, more = compose_die(spec, config, no_input)
                temps.extend(more)

        meta = {
            "_template": spec.uri or str(spec.source_dir),
            "_output_dir": str(output_dir),
            "_repo_dir": str(spec.source_dir),
            "_checkout": spec.ref,
            "extensions": list(merged.extensions),
            "jinja2_env_vars": dict(merged.jinja2_env_vars),
        }
        context = {JINJA_OBJECT: {**(parent_values or {}), **meta}}
        env = create_environment(context)
        extra_for_prompt = dict(extra)
        if stored_inputs:
            for key, value in stored_inputs.items():
                if key != "templates" and key not in extra_for_prompt:
                    extra_for_prompt[key] = value
        values = prompt_for_inputs(
            merged.inputs,
            env,
            context,
            extra_for_prompt,
            no_input=no_input or bool(stored_inputs),
            repo_dir=spec.source_dir,
        )
        # re-apply parent after prompt so children cannot be overwritten by local names...
        # local names win for the same die; parent already in starting context
        context[JINJA_OBJECT] = {**(parent_values or {}), **values, **meta}

        if accept_hooks:
            run_hook(spec.source_dir, "pre_gen_project", output_dir, env, context)

        for i, (_name, skel) in enumerate(skel_seq):
            written.extend(
                generate_skel(
                    skel,
                    output_dir,
                    context,
                    copy_without_render=merged.copy_without_render,
                    overwrite=overwrite or i > 0,
                    skip_if_exists=skip_if_exists if i == 0 else False,
                    newline=merged.new_lines,
                )
            )

        children = _select_children(merged.templates, env, context, extra, no_input)
        child_tree: dict[str, Any] = {}
        nested_stored = (stored_inputs or {}).get("templates") or {}
        for child in children:
            child_spec, child_cleanup = _load_child(child, spec, config, no_input)
            if child_cleanup:
                temps.append(child_spec.source_dir)
            child_stored = nested_stored.get(child.name) if isinstance(nested_stored, dict) else None
            child_values, child_written = _run_tree(
                child_spec,
                config,
                output_dir,
                extra,
                no_input,
                overwrite,
                skip_if_exists,
                accept_hooks,
                parent_values={k: v for k, v in context[JINJA_OBJECT].items() if not str(k).startswith("_")},
                stored_inputs=child_stored if isinstance(child_stored, dict) else None,
            )
            child_tree[child.name] = child_values
            written.extend(child_written)

        if accept_hooks:
            run_hook(spec.source_dir, "post_gen_project", output_dir, env, context)

        stored = {k: v for k, v in values.items() if not str(k).startswith("_")}
        if child_tree:
            stored["templates"] = child_tree
        return stored, written
    finally:
        for path in temps:
            rmtree(path)


def _load_child(
    ref: TemplateRef,
    parent: DieSpec,
    config: dict[str, Any],
    no_input: bool,
) -> tuple[DieSpec, bool]:
    if ref.path:
        dest = (parent.source_dir / ref.path).resolve()
        spec = load_die_yml(dest, uri=parent.uri, ref=parent.ref)
        if ref.skelroot:
            spec.skelroot = ref.skelroot
        return spec, False
    if ref.uri:
        uri, uri_ref = split_uri_ref(ref.uri)
        repo, cleanup = determine_repo_dir(
            uri,
            abbreviations=config["abbreviations"],
            clone_to_dir=config["dies_dir"],
            checkout=uri_ref,
            no_input=no_input,
        )
        spec = load_die_yml(repo, uri=uri, ref=uri_ref)
        if ref.skelroot:
            spec.skelroot = ref.skelroot
        return spec, cleanup
    raise InvalidDieSpec(f"template {ref.name} has neither path nor uri")


def generate(
    template: str,
    checkout: str | None = None,
    no_input: bool = False,
    extra_context: dict[str, Any] | None = None,
    overwrite_if_exists: bool = False,
    output_dir: str | Path = ".",
    config_file: str | None = None,
    default_config: bool = False,
    password: str | None = None,
    directory: str | None = None,
    skip_if_file_exists: bool = False,
    accept_hooks: bool = True,
    keep_project_on_failure: bool = False,
    init_git: bool = True,
    stored_inputs: dict[str, Any] | None = None,
) -> Path:
    config = get_user_config(config_file, default_config=default_config)
    extra = dict(config.get("default_context") or {})
    extra.update(extra_context or {})
    dest = Path(output_dir).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    repo, cleanup = determine_repo_dir(
        template,
        abbreviations=config["abbreviations"],
        clone_to_dir=config["dies_dir"],
        checkout=checkout,
        no_input=no_input,
        password=password,
        directory=directory,
    )
    spec = load_die_yml(repo, uri=template, ref=checkout)
    try:
        inputs, _written = _run_tree(
            spec,
            config,
            dest,
            extra,
            no_input=no_input,
            overwrite=overwrite_if_exists,
            skip_if_exists=skip_if_file_exists,
            accept_hooks=accept_hooks,
            parent_values=None,
            stored_inputs=stored_inputs,
        )
        ref = checkout or _head_commit(repo)
        append_layer(dest, spec.name, spec.uri or template, ref, inputs)
        if init_git:
            snapshot_layer(dest, spec.name, f"diecutter: apply layer {spec.name}")
        return dest
    except Exception:
        if not keep_project_on_failure and not any(dest.iterdir()) is False:
            pass
        raise
    finally:
        if cleanup:
            rmtree(repo)


def apply_layer(
    template: str,
    output_dir: str | Path = ".",
    checkout: str | None = None,
    no_input: bool = False,
    extra_context: dict[str, Any] | None = None,
    config_file: str | None = None,
    accept_hooks: bool = True,
    overwrite_if_exists: bool = True,
) -> Path:
    dest = Path(output_dir).expanduser().resolve()
    config = get_user_config(config_file)
    extra = dict(config.get("default_context") or {})
    extra.update(extra_context or {})
    repo, cleanup = determine_repo_dir(
        template,
        abbreviations=config["abbreviations"],
        clone_to_dir=config["dies_dir"],
        checkout=checkout,
        no_input=no_input,
    )
    spec = load_die_yml(repo, uri=template, ref=checkout)
    try:
        git = ensure_git(dest)
        original = git.current_branch()
        if git.has_branch(STACK_BRANCH):
            git.checkout(STACK_BRANCH)
        inputs, _written = _run_tree(
            spec,
            config,
            dest,
            extra,
            no_input=no_input,
            overwrite=overwrite_if_exists,
            skip_if_exists=False,
            accept_hooks=accept_hooks,
            parent_values=None,
            stored_inputs=None,
        )
        append_layer(dest, spec.name, spec.uri or template, checkout or _head_commit(repo), inputs)
        apply_layer_git(dest, spec.name, f"diecutter: apply layer {spec.name}")
        if original:
            try:
                git.checkout(original)
                git.run("checkout", STACK_BRANCH, "--", ".", check=False)
            except Exception:
                pass
        return dest
    finally:
        if cleanup:
            rmtree(repo)


def _describe_recursive(
    spec: DieSpec,
    config: dict[str, Any],
    no_input: bool,
) -> dict[str, Any]:
    merged, _seq, pre, post, temps = compose_die(spec, config, no_input)
    try:
        children = []
        for ref in merged.templates.values():
            child_spec, cleanup = _load_child(ref, spec, config, no_input)
            node = _describe_recursive(child_spec, config, no_input)
            node["name"] = ref.name
            node["path"] = ref.path
            node["uri"] = ref.uri or node.get("uri")
            children.append(node)
            if cleanup:
                rmtree(child_spec.source_dir)
        payload = describe_spec(merged, children=children, import_info={"pre": pre, "post": post})
        return payload
    finally:
        for path in temps:
            rmtree(path)


def describe_die(
    template: str,
    checkout: str | None = None,
    config_file: str | None = None,
    directory: str | None = None,
    as_json: bool = False,
) -> str:
    config = get_user_config(config_file)
    repo, cleanup = determine_repo_dir(
        template,
        abbreviations=config["abbreviations"],
        clone_to_dir=config["dies_dir"],
        checkout=checkout,
        no_input=True,
        directory=directory,
    )
    try:
        spec = load_die_yml(repo, uri=template, ref=checkout)
        payload = _describe_recursive(spec, config, no_input=True)
        if as_json:
            return json.dumps(payload, indent=2, default=str)
        return yaml.safe_dump(payload, sort_keys=False)
    finally:
        if cleanup:
            rmtree(repo)


def update_layer(
    layer_name: str,
    output_dir: str | Path = ".",
    checkout: str | None = None,
    no_input: bool = True,
    config_file: str | None = None,
    conflict_strategy: str = "diecutter",
    open_mr: bool = True,
    extra_context: dict[str, Any] | None = None,
) -> Path:
    dest = Path(output_dir).expanduser().resolve()
    state = load_state(dest)
    layers = list(state.get("layers") or [])
    names = [layer["name"] for layer in layers]
    if layer_name not in names:
        raise InvalidModeError(f"unknown layer {layer_name}")
    index = names.index(layer_name)
    config = get_user_config(config_file)
    extra = dict(extra_context or {})
    git = ensure_git(dest)
    original = git.current_branch()

    def regen(layer: dict[str, Any], ref: str | None) -> list[str]:
        uri = layer.get("uri")
        if not uri:
            raise InvalidModeError(f"layer {layer['name']} has no uri")
        repo, cleanup = determine_repo_dir(
            uri,
            abbreviations=config["abbreviations"],
            clone_to_dir=config["dies_dir"],
            checkout=ref,
            no_input=no_input,
        )
        spec = load_die_yml(repo, uri=uri, ref=ref)
        try:
            git.checkout(layer_branch(layer["name"]), create=not git.has_branch(layer_branch(layer["name"])))
            stored = layer.get("inputs") or {}
            _inputs, written = _run_tree(
                spec,
                config,
                dest,
                extra,
                no_input=no_input,
                overwrite=True,
                skip_if_exists=False,
                accept_hooks=True,
                parent_values=None,
                stored_inputs=stored,
            )
            append_layer(dest, spec.name, uri, ref or _head_commit(repo), _inputs)
            git.commit(f"diecutter: regenerate layer {layer['name']}")
            git.branch_at(layer_branch(layer["name"]))
            if git.has_branch(STACK_BRANCH):
                git.checkout(STACK_BRANCH)
                git.merge(layer_branch(layer["name"]))
            else:
                git.branch_at(STACK_BRANCH)
            return written
        finally:
            if cleanup:
                rmtree(repo)

    updated: set[str] = set()
    target = layers[index]
    updated.update(regen(target, checkout or target.get("ref")))
    for later in layers[index + 1 :]:
        updated.update(regen(later, later.get("ref")))

    ref_label = checkout or target.get("ref") or "update"
    branch = replay_branch_name(str(ref_label))
    git.checkout(STACK_BRANCH)
    git.branch_at(branch)
    git.checkout(branch)
    merge = git.merge("main")
    if merge.returncode != 0:
        walk_conflicts(git, updated, conflict_strategy)
    if open_mr:
        open_merge_request(git, branch, f"diecutter replay {layer_name} ({ref_label})")
    try:
        if original:
            git.checkout(original)
    except Exception:
        pass
    return dest
