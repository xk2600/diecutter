# Diecutter specification

Diecutter generates project trees from template repositories called **dies**.
It is a new tool. It does not implement, wrap, or remain compatible with
Cookiecutter. Configuration is YAML. The Jinja namespace is `diecutter`.
Generated files expand from a static `skel` directory into the output
directory.

This document is the source of truth for the CLI, `die.yml`, layering, and
the git replay update workflow.

## Terminology

| Term | Meaning |
| --- | --- |
| **die** | A template repository containing `die.yml` and a skeleton tree |
| **skel** | Directory whose contents are rendered into the output directory |
| **layer** | One source die applied onto a target repository, tracked in git |
| **import** | A die whose `die.yml` (vars, templates, skel) is composed into another die |
| **input** | A prompted or defaulted variable stored under the `diecutter` Jinja namespace |

## Die layout

```text
my-die/
  die.yml              # required
  skel/                # default skeleton; contents expand into the output dir
  hooks/               # optional pre_prompt / pre_gen_project / post_gen_project
  templates/           # optional Jinja partials ({% include %} / {% extends %})
```

There is no templated project-root directory (no `{{ diecutter.project_slug }}/`).
Callers that want a named folder pass `--output-dir <parent>/<name>`.

### Skel root resolution

First match wins:

1. Environment variable `SKELROOT`
2. `skelroot` on the active `templates.<die-name>` entry (nested config)
3. `skelroot` at the `die.yml` root
4. `skel`

The resolved path is relative to the die repository root unless it is absolute.

## Template sources (URIs)

A die URI may be:

- A local filesystem path
- A Git URL (`git@host:path.git`, `https://host/path.git`, `ssh://...`)
- A zip file path or HTTP(S) URL ending in `.zip`
- An abbreviation: `gh:user/repo`, `gl:user/repo`, `bb:user/repo`

Optional ref: `uri.git@<branch-or-tag>` or CLI `--checkout`. YAML import
entries may use a mapping `{uri, ref}`.

Mercurial is not supported.

Cloned dies are cached under `dies_dir` from user config (default
`~/.diecutter/dies`).

## `die.yml`

YAML. Two input styles may appear in one file.

### Reserved root keys

`name`, `skelroot`, `pre_imports`, `post_imports`, `inputs`,
`copy_without_render`, `templates`, `extensions`, `jinja2_env_vars`,
`hooks`, `new_lines`.

Any other root key is a **short-form input**.

### Short-form inputs

```yaml
project_name: example-cli
pkg_name: "{{ diecutter.project_name | replace('-', '_') }}"
include_docs: true
license:
  - MIT
  - Apache-2.0
```

- Scalar string / number → string or numeric input
- Boolean → yes/no prompt
- Sequence → choice; first item is the default
- Mapping without structured keys → mapping input (JSON/YAML prompt)

### Structured inputs

```yaml
inputs:
  project_name:
    type: str
    prompt: Project name
    default: example-cli
    validate:
      regex: "^[a-zA-Z][a-zA-Z0-9_-]*$"
    hook: hooks/inputs/project_name.py
  port:
    type: int
    default: 8080
    validate:
      min: 1
      max: 65535
  include_docs:
    type: bool
    default: true
    when: "{{ diecutter.kind != 'lib' }}"
  framework:
    type: choice
    depends_on: [language]
    choices_from:
      jinja: "{{ ['flask', 'fastapi'] if diecutter.language == 'python' else ['express'] }}"
```

Structured keys: `type`, `default`, `prompt`, `validate`, `hook`, `choices`,
`choices_from`, `depends_on`, `when`.

Types: `str`, `bool`, `int`, `float`, `choice`, `mapping`.

A mapping under `inputs` that lacks structured keys is treated as a mapping
value (same as short-form dict).

### Validation

Order after a value is obtained (prompt, default, extra context, or stored
inputs):

1. Coerce to the declared type
2. `validate.regex` (fullmatch) for strings
3. `validate.min` / `validate.max` for `int` and `float`
4. Per-input hook, if set

The per-input hook is a Python or shell script relative to the die root.
stdin is the candidate value; environment includes `DIECUTTER_INPUT` and
Jinja-rendered context as `DIECUTTER_<NAME>` for each current input.
Exit 0 accepts. Non-zero rejects; stderr is the error shown to the user.
stdout, if non-empty, **replaces** the value (then type-coerced again).

### Dynamic choice lists

- `choices`: static list; each item is Jinja-rendered in the current context
- `choices_from.jinja`: expression that evaluates to a sequence
- `choices_from.hook`: script that prints a YAML sequence on stdout
- `choices_from.command`: shell command that prints a YAML sequence on stdout

`depends_on` is a list of input names that must be resolved first. The
prompt engine topological-sorts inputs; cycles are an error.

### Nested templates

```yaml
templates:
  cli:
    path: ./cli
    title: CLI
    description: A command-line tool
    skelroot: skel
  lib:
    uri: git@gitlab.example/lib-die.git
    title: Library
    when: "{{ diecutter.kind == 'lib' }}"
```

Each entry has `path` **or** `uri` (not both), plus optional `title`,
`description`, `skelroot`, `when`.

Behavior:

- Parent inputs are prompted first and are visible to every selected child.
- Sibling templates do **not** see each other's inputs.
- Visibility is recursive (grandchildren see all ancestors).
- If one or more entries have a `when` that evaluates true, those children
  are applied (in map order).
- If no `when` matches and the run is interactive, the user selects one
  child (title/description menu). `--no-input` selects the first entry.
- A child `die.yml` is loaded from `path` or from the resolved `uri`.
- Parent skel (if present) is generated before children, into the same
  output directory.

Stored inputs nest to match this tree (see `.diecutter.yml`).

### Imports

```yaml
pre_imports:
  - git@gitlab.example/base-die.git@v1
  - uri: ./local-base
    ref: main
post_imports:
  - gl:org/overlay-die
```

Apply order for templates **and** vars (later wins on conflicting input
names; `templates` maps are merged with later keys winning):

1. Each `pre_imports` die (in list order)
2. The active `die.yml`
3. Each `post_imports` die (in list order)

Skel expansion follows the same order: pre-import skels, then the active
skel, then post-import skels. File conflicts: later overwrite. Imports are
**composition inside one layer**, not additional git layers. The layer name
is the active die's `name` (or directory basename).

Imported dies may themselves declare imports; composition is depth-first.

### Copy without render

`copy_without_render` is a list of glob patterns relative to skel.
Matching files are copied; paths are still Jinja-rendered. Matching
directories are copied recursively without rendering contents.
Binary files are always copied without rendering.

### Extensions and Jinja

`extensions` is a list of import paths for extra Jinja2 extensions.
`jinja2_env_vars` is passed to `jinja2.Environment`.

Built-in:

- Strict undefined (missing names fail at render time)
- Filter `jsonify`
- Filter `slugify`
- Filter `renderif`
- Global `random_ascii_string(length, punctuation=False)`
- Global `uuid4()`
- Tag `{% now 'utc' [, format] %}` (optional `+` / `-` offset)

Loader search path while rendering a file: the file's directory, the
die's `templates/` directory, and `../templates` relative to skel (shared
partials).

### `renderif`

```jinja
{{ "README.md" | renderif(diecutter.include_docs) }}
```

If the condition is false:

- In a **path** (file or directory name): omit that path. Do not write an
  empty file. Do not recurse into a skipped directory.
- In **file contents**: emit an empty string.

Inputs may set `when:` to a Jinja expression. If false, the input is not
prompted and is omitted from the context.

## Context

Templates see:

```jinja
{{ diecutter.project_name }}
```

Reserved / injected keys (not prompted):

- `_template` — URI or path used
- `_output_dir`
- `_repo_dir`
- `_checkout`
- `_diecutter` — snapshot of input definitions before prompting

Private keys (leading `_`) on user inputs are not prompted. Keys with
leading `__` are not prompted but **are** Jinja-rendered from defaults.

## Hooks (die-level)

Scripts in `hooks/` named `pre_prompt`, `pre_gen_project`, or
`post_gen_project` (`.py`, `.sh`, or no extension). Multiple matching
files are an error; one script per hook name.

| Hook | When | Working directory |
| --- | --- | --- |
| `pre_prompt` | After die resolve, before prompts | Copy of the die (temp) |
| `pre_gen_project` | After prompts, before skel expansion | Output directory |
| `post_gen_project` | After skel expansion | Output directory |

`pre_gen` / `post_gen` scripts are Jinja-rendered before execution.
Non-zero exit aborts. `--accept-hooks yes|ask|no` (default `yes`).
`--keep-project-on-failure` retains the output directory on error.

## `.diecutter.yml`

Written at the output directory root. Records the entire run as nested
YAML matching the template hierarchy.

```yaml
version: 1
layers:
  - name: marlo-python-cli
    uri: git@gitlab.example/marlo-python-cli.git
    ref: abc123def
    inputs:
      project_name: foo
      templates:
        cli:
          include_docs: true
```

`layers` is an ordered list. Later entries depend on earlier ones.
Replay uses this file; it is the retained input store (no separate
replay cache is required). User-level default context still lives in
`~/.diecutter.yml`.

## Layering and git

A **layer** is one source die (after its imports are composed) applied to
a repository.

### Create

`diecutter <URI>` into `--output-dir` (default `.`):

1. Resolve die, run `pre_prompt`, prompt, generate skel(s), run `post_gen`
2. Write `.diecutter.yml`
3. If git is enabled and the output is not already a repository, `git init`
   with default branch `main`
4. Commit the generated tree
5. Create branch `diecutter/stack` at that commit (parallel to `main`)
6. Create branch `diecutter/<layer-die-name>` at that commit
7. Leave `HEAD` on `main`

Git cannot store a branch named `diecutter` alongside `diecutter/<layer>`
(the former would be a file, the latter a directory under `refs/heads`).
The fully templated stack therefore lives on **`diecutter/stack`**.

`--no-git` skips steps 3–7 (tests and unpack-only use).

### Apply

`diecutter apply <URI>` in an existing repository:

1. Generate the new die **on top of** the current `diecutter/stack` branch
   (create `diecutter/stack` from `HEAD` if missing)
2. Commit on `diecutter/<new-layer-name>`
3. Merge that branch into `diecutter/stack`
4. Append the layer to `.diecutter.yml`
5. Update the working tree to include the new files when `HEAD` is `main`
   or a descendant (checkout `diecutter/stack` paths into the index/worktree
   without switching branch), so the user sees the layer immediately

### Update / replay

`diecutter update <layer> [--checkout <ref>]`

The source die has changed (new branch, tag, or commit).

1. Open `diecutter/<layer-die-name>` (worktree or checkout)
2. Re-run generation for that layer using stored inputs; prompt only for
   inputs that are new in the updated die
3. Commit on `diecutter/<layer-die-name>`
4. Merge into `diecutter/stack`
5. For each **later** layer in `.diecutter.yml`, repeat 1–4 (dependants
   replay in order) so `diecutter/stack` holds the full stack
6. Create branch `<source-ref>-replay` from current `diecutter/stack`
   (`<source-ref>` is `--checkout`, or the die's branch/tag; sanitize
   `/` to `-`)
7. Merge `main` into `<source-ref>-replay`
8. On conflicts in files this update changed, walk the user through:
   show layer name and path; choices keep-diecutter / keep-main / edit
   Non-interactive: `--conflict-strategy diecutter|main|abort`
9. Open a merge request into `main`: `glab mr create` when the `origin`
   remote is GitLab; `gh pr create` when it is GitHub. `--no-mr` skips.

```text
main:                A -- B -- C -- D (user)
                      \
diecutter/stack:      A' -- L1 -- L2 -- L1' -- L2'
                           \           \
diecutter/base:             L1          L1'
diecutter/overlay:               L2          L2'
v2.0-replay:                                  L2' merge main → PR
```

## CLI

Package name `diecutter`. Console script `diecutter` only.

```text
diecutter [OPTIONS] URI [key=value ...]
diecutter apply URI [key=value ...]
diecutter update LAYER
diecutter describe URI
```

| Option | Meaning |
| --- | --- |
| `--no-input` | Defaults only; no prompts |
| `--checkout`, `-c` | Git ref after clone |
| `--directory` | Subdirectory inside a cloned repo that contains `die.yml` |
| `--output-dir`, `-o` | Destination (default `.`) |
| `--overwrite-if-exists`, `-f` | Overwrite existing files |
| `--skip-if-file-exists`, `-s` | Skip existing files |
| `--accept-hooks` | `yes` / `ask` / `no` |
| `--keep-project-on-failure` | Do not delete output on failure |
| `--config-file` | User config YAML |
| `--no-git` | Do not init/commit/branch |
| `--describe` | With generate: print schema and exit (no files) |
| `--format` | `yaml` (default) or `json` for describe |
| `--conflict-strategy` | Update merge conflicts: `diecutter`, `main`, `abort` |
| `--no-mr` | Update without opening a merge request |
| `--verbose`, `-v` | Debug logging |
| `--version` | Print version |

Extra `key=value` arguments overlay input defaults (and skip prompts for
those keys unless validation fails).

Environment:

- `DIECUTTER_CONFIG` — user config path
- `SKELROOT` — skel directory override
- `DIECUTTER_REPO_PASSWORD` — zip password

## Describe (MCP / skills)

`diecutter describe <URI>` (or `diecutter --describe <URI>`) resolves the
die **and** its `pre_imports`, `post_imports`, and nested `templates`
(including `uri` children). It does not write files or prompt.

Output (YAML default):

```yaml
name: marlo-python-cli
uri: ...
skelroot: skel
imports:
  pre: [...]
  post: [...]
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
    - path: "{{ 'docs' | renderif(diecutter.include_docs) }}"
      condition: "diecutter.include_docs"
```

Agents use this to know which inputs to collect before `diecutter --no-input`
with `key=value` pairs.

## User config

Default path `~/.diecutter.yml`, overridden by `--config-file` or
`DIECUTTER_CONFIG`.

```yaml
dies_dir: ~/.diecutter/dies
default_context: {}
abbreviations:
  gh: "https://github.com/{0}.git"
  gl: "https://gitlab.com/{0}.git"
  bb: "https://bitbucket.org/{0}"
```

`default_context` supplies defaults before die defaults; extra CLI context
wins last.

## Library API

```python
from diecutter.main import generate, apply_layer, update_layer, describe_die
```

Same parameters as the CLI. `generate` returns the output directory path.

## Non-goals

- Cookiecutter `cookiecutter.json`, CLI, package name, or Jinja namespace
- Mercurial template sources
- Cookiecutter's old `template: ["Name (./path)"]` list format
- Compatibility with existing Cookiecutter templates
