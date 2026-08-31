# Installation

Diecutter requires Python 3.10 or later.

## From the repository

```sh
pip install -e ".[test,docs]"
diecutter --version
```

The `[test]` extra installs pytest. The `[docs]` extra installs MkDocs and
the Material theme used to build this site (`make docs` / `make docs-serve`).

## Console script

The package installs a single command:

```sh
diecutter --help
```

`diecutter <URI>` is equivalent to `diecutter create <URI>`. Subcommands
are `create`, `apply`, `update`, and `describe`.

## User config

Default path: `~/.diecutter.yml`. Override with `--config-file` or
`DIECUTTER_CONFIG`.

```yaml
dies_dir: ~/.diecutter/dies
default_context: {}
abbreviations:
  gh: "https://github.com/{0}.git"
  gl: "https://gitlab.com/{0}.git"
  bb: "https://bitbucket.org/{0}"
```

| Key | Role |
| --- | --- |
| `dies_dir` | Cache for cloned git dies (default `~/.diecutter/dies`) |
| `default_context` | Input defaults applied before die defaults; CLI `key=value` wins last |
| `abbreviations` | URI shorthands (`gh:user/repo`, `gl:user/repo`, `bb:user/repo`) |

## Environment

| Variable | Meaning |
| --- | --- |
| `DIECUTTER_CONFIG` | Path to user config YAML |
| `SKELROOT` | Override the skel directory for the active die |
| `DIECUTTER_REPO_PASSWORD` | Password for password-protected zip dies |

## Library

```python
from diecutter.main import generate, apply_layer, update_layer, describe_die
```

Same parameters as the CLI. `generate` returns the output directory path.
