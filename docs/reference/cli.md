# diecutter CLI usage

Package name `diecutter`. Console script `diecutter` only.

```text
diecutter [OPTIONS] URI [key=value ...]
diecutter create URI [key=value ...]
diecutter apply URI [key=value ...]
diecutter update LAYER
diecutter describe URI
```

A URI that is not a known subcommand is treated as `create`.

## Commands

### `create` (default)

Generate a project from a die into `--output-dir` (default `.`).

```sh
diecutter ./my-die --no-input -o ./out project_name=demo
diecutter create gh:org/my-die@v1 --checkout v1 --directory templates/cli
```

### `apply`

Apply another die as a new layer onto an existing repository.

```sh
diecutter apply ./overlay-die --no-input -o ./existing-repo
```

### `update`

Regenerate a layer from an updated source die, replay later layers, merge
`main` into a replay branch, and optionally open a merge request.

```sh
diecutter update hello --checkout v2.0 --conflict-strategy diecutter --no-mr
```

`LAYER` is the `name` recorded in `.diecutter.yml`.

### `describe`

Print inputs and logic for a die, its imports, and nested children. No
files are written and nothing is prompted.

```sh
diecutter describe ./my-die
diecutter describe ./my-die --format json
diecutter create ./my-die --describe
```

## Options

| Option | Meaning |
| --- | --- |
| `--no-input` | Defaults only; no prompts. On `update`, defaults to true |
| `--checkout`, `-c` | Git ref after clone (create/apply/describe) or source ref (update) |
| `--directory` | Subdirectory inside a cloned repo that contains `die.yml` |
| `--output-dir`, `-o` | Destination (default `.`) |
| `--overwrite-if-exists`, `-f` | Overwrite existing files (`create`) |
| `--skip-if-file-exists`, `-s` | Skip existing files (`create`) |
| `--accept-hooks` | `yes` / `ask` / `no` (default `yes`) |
| `--keep-project-on-failure` | Do not delete output on failure |
| `--config-file` | User config YAML |
| `--no-git` | Do not init/commit/branch (`create`) |
| `--describe` | With `create`: print schema and exit (no files) |
| `--format` | `yaml` (default) or `json` for describe |
| `--conflict-strategy` | Update conflicts: `prompt` (default), `diecutter`, `main`, `abort` |
| `--no-mr` | Update without opening a merge request |
| `--verbose`, `-v` | Debug logging |
| `--version`, `-V` | Print version |

Extra `key=value` arguments overlay input defaults (and skip prompts for
those keys unless validation fails).

## Template sources (URIs)

A die URI may be:

- A local filesystem path
- A Git URL (`git@host:path.git`, `https://host/path.git`, `ssh://...`)
- A zip file path or HTTP(S) URL ending in `.zip`
- An abbreviation: `gh:user/repo`, `gl:user/repo`, `bb:user/repo`

Optional ref: `uri.git@<branch-or-tag>` or CLI `--checkout`. YAML import
entries may use a mapping `{uri, ref}`.

Mercurial is not supported. Cloned dies are cached under `dies_dir` from
user config (default `~/.diecutter/dies`).

## Environment

| Variable | Meaning |
| --- | --- |
| `DIECUTTER_CONFIG` | User config path |
| `SKELROOT` | Skel directory override |
| `DIECUTTER_REPO_PASSWORD` | Zip password |

## Describe output

YAML default:

```yaml
name: marlo-python-cli
uri: ...
skelroot: skel
imports:
  pre: []
  post: []
inputs:
  - name: project_name
    type: str
    default: example-cli
    prompt: Project name
    validate: {regex: "..."}
    when: null
    depends_on: []
    choices: null
    hook: hooks/inputs/project_name.py
children:
  - name: cli
    path: ./cli
    inputs: [...]
    children: []
logic:
  renderif:
    - path: "{{ 'docs' | renderif(die.include_docs) }}"
      condition: "die.include_docs"
```

## Library API

```python
from diecutter.main import generate, apply_layer, update_layer, describe_die
```

Same parameters as the CLI. `generate` returns the output directory path.
