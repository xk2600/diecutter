"""Typer CLI for diecutter."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

import typer

from diecutter import __version__
from diecutter.exceptions import DiecutterError
from diecutter.main import apply_layer, describe_die, generate, update_layer

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Generate projects from die.yml templates.")

KNOWN = {"apply", "update", "describe", "create", "--help", "-h", "--version"}


def _extra(pairs: Optional[list[str]]) -> dict[str, str]:
    extra: dict[str, str] = {}
    for item in pairs or []:
        if "=" not in item:
            raise typer.BadParameter(f"extra context must be key=value, got {item!r}")
        key, value = item.split("=", 1)
        extra[key] = value
    return extra


def _accept(value: str) -> bool:
    if value == "yes":
        return True
    if value == "no":
        return False
    answer = typer.confirm("Run hooks?", default=True)
    return answer


@app.command("create")
def create_cmd(
    template: str = typer.Argument(..., help="Die URI, git URL, zip, or local path"),
    extra_context: Optional[list[str]] = typer.Argument(None, help="key=value overlays"),
    checkout: Optional[str] = typer.Option(None, "--checkout", "-c"),
    directory: Optional[str] = typer.Option(None, "--directory"),
    no_input: bool = typer.Option(False, "--no-input"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "-o"),
    overwrite_if_exists: bool = typer.Option(False, "--overwrite-if-exists", "-f"),
    skip_if_file_exists: bool = typer.Option(False, "--skip-if-file-exists", "-s"),
    accept_hooks: str = typer.Option("yes", "--accept-hooks"),
    keep_project_on_failure: bool = typer.Option(False, "--keep-project-on-failure"),
    config_file: Optional[Path] = typer.Option(None, "--config-file"),
    no_git: bool = typer.Option(False, "--no-git"),
    describe: bool = typer.Option(False, "--describe"),
    fmt: str = typer.Option("yaml", "--format"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Generate a project from a die into --output-dir."""
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO)
    if describe:
        typer.echo(
            describe_die(
                template,
                checkout=checkout,
                config_file=str(config_file) if config_file else None,
                directory=directory,
                as_json=fmt == "json",
            )
        )
        return
    try:
        dest = generate(
            template,
            checkout=checkout,
            no_input=no_input,
            extra_context=_extra(extra_context),
            overwrite_if_exists=overwrite_if_exists,
            output_dir=output_dir,
            config_file=str(config_file) if config_file else None,
            directory=directory,
            skip_if_file_exists=skip_if_file_exists,
            accept_hooks=_accept(accept_hooks),
            keep_project_on_failure=keep_project_on_failure,
            init_git=not no_git,
        )
    except DiecutterError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(str(dest))


@app.command("apply")
def apply_cmd(
    template: str = typer.Argument(...),
    extra_context: Optional[list[str]] = typer.Argument(None),
    checkout: Optional[str] = typer.Option(None, "--checkout", "-c"),
    no_input: bool = typer.Option(False, "--no-input"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "-o"),
    config_file: Optional[Path] = typer.Option(None, "--config-file"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Apply another die as a new layer onto an existing repository."""
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO)
    try:
        dest = apply_layer(
            template,
            output_dir=output_dir,
            checkout=checkout,
            no_input=no_input,
            extra_context=_extra(extra_context),
            config_file=str(config_file) if config_file else None,
        )
    except DiecutterError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(str(dest))


@app.command("update")
def update_cmd(
    layer: str = typer.Argument(..., help="Layer name from .diecutter.yml"),
    checkout: Optional[str] = typer.Option(None, "--checkout", "-c"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "-o"),
    conflict_strategy: str = typer.Option("prompt", "--conflict-strategy"),
    no_mr: bool = typer.Option(False, "--no-mr"),
    no_input: bool = typer.Option(True, "--no-input"),
    config_file: Optional[Path] = typer.Option(None, "--config-file"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Regenerate a layer from an updated source die and open a merge request."""
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO)
    try:
        dest = update_layer(
            layer,
            output_dir=output_dir,
            checkout=checkout,
            no_input=no_input,
            config_file=str(config_file) if config_file else None,
            conflict_strategy=conflict_strategy,
            open_mr=not no_mr,
        )
    except DiecutterError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(str(dest))


@app.command("describe")
def describe_cmd(
    template: str = typer.Argument(...),
    checkout: Optional[str] = typer.Option(None, "--checkout", "-c"),
    directory: Optional[str] = typer.Option(None, "--directory"),
    fmt: str = typer.Option("yaml", "--format"),
    config_file: Optional[Path] = typer.Option(None, "--config-file"),
) -> None:
    """Print inputs and logic for a die, its imports, and nested children."""
    try:
        typer.echo(
            describe_die(
                template,
                checkout=checkout,
                config_file=str(config_file) if config_file else None,
                directory=directory,
                as_json=fmt == "json",
            )
        )
    except DiecutterError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def _inject_create() -> None:
    args = sys.argv[1:]
    if not args:
        return
    if args[0] in KNOWN:
        return
    sys.argv.insert(1, "create")


def main() -> None:
    if "--version" in sys.argv or "-V" in sys.argv:
        typer.echo(__version__)
        raise SystemExit(0)
    _inject_create()
    app()


if __name__ == "__main__":
    main()
