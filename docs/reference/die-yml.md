# die.yml structure

Every die has a `die.yml` at its root. YAML. Two input styles may appear in
one file: **short-form** keys at the root, and a structured `inputs:` map.

## Reserved root keys

`name`, `skelroot`, `pre_imports`, `post_imports`, `inputs`,
`copy_without_render`, `templates`, `extensions`, `jinja2_env_vars`,
`hooks`, `new_lines`.

Any other root key is a **short-form input**.

## `name`

Layer name used in `.diecutter.yml` and the git branch
`diecutter/<name>`. Defaults to the die directory basename.

## `skelroot`

Skel directory relative to the die root (default `skel`). Overridden by
`SKELROOT` or a nested template's `skelroot`. The resolved path is
relative to the die repository root unless it is absolute.

## Short-form inputs

```yaml
project_name: example-cli
pkg_name: "{{ die.project_name | replace('-', '_') }}"
include_docs: true
license:
  - MIT
  - Apache-2.0
```

| YAML value | Input type |
| --- | --- |
| Scalar string / number | `str` or numeric |
| Boolean | `bool` (yes/no prompt) |
| Sequence | `choice`; first item is the default |
| Mapping without structured keys | `mapping` (JSON/YAML prompt) |

## Structured inputs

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
    when: "{{ die.kind != 'lib' }}"
  framework:
    type: choice
    depends_on: [language]
    choices_from:
      jinja: "{{ ['flask', 'fastapi'] if die.language == 'python' else ['express'] }}"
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

### Dynamic choice lists

- `choices`: static list; each item is Jinja-rendered in the current context
- `choices_from.jinja`: expression that evaluates to a sequence
- `choices_from.hook`: script that prints a YAML sequence on stdout
- `choices_from.command`: shell command that prints a YAML sequence on stdout

`depends_on` is a list of input names that must be resolved first. The
prompt engine topological-sorts inputs; cycles are an error.

`when` is a Jinja expression. If false, the input is not prompted and is
omitted from the context.

## Nested templates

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
    when: "{{ die.kind == 'lib' }}"
```

Each entry has `path` **or** `uri` (not both), plus optional `title`,
`description`, `skelroot`, `when`.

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

Stored inputs nest to match this tree in `.diecutter.yml`.

## Imports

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

Skel expansion follows the same order. File conflicts: later overwrite.
Imports are **composition inside one layer**, not additional git layers.
Imported dies may themselves declare imports; composition is depth-first.

## Copy without render

`copy_without_render` is a list of glob patterns relative to skel.
Matching files are copied; paths are still Jinja-rendered. Matching
directories are copied recursively without rendering contents.
Binary files are always copied without rendering.

## Extensions and Jinja environment

`extensions` is a list of import paths for extra Jinja2 extensions.
`jinja2_env_vars` is passed to `jinja2.Environment`.

See [Jinja filters](filters.md) for built-ins.

## `new_lines`

If set, rendered text files are rewritten to use this newline sequence.

## `.diecutter.yml` (generated)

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

`layers` is an ordered list. Later entries depend on earlier ones. Replay
uses this file. User-level default context still lives in `~/.diecutter.yml`.
