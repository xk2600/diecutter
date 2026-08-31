# Common Use-cases

## Scaffold a new project

Point diecutter at a die and an empty (or new) output directory:

```sh
diecutter gh:org/my-die --output-dir ./my-project
```

Interactive runs prompt for each public input. Use `--checkout` / `-c`
to pin a branch or tag after clone. Use `--directory` when `die.yml` lives
in a subdirectory of the cloned repo.

## Generate without prompts (CI, agents, scripts)

```sh
diecutter describe ./my-die
diecutter ./my-die --no-input --no-git -o ./out \
  project_name=sample-cli \
  include_docs=true
```

`--no-input` applies defaults. `key=value` overlays those defaults.
`--no-git` skips `git init` and the `diecutter/*` branches (useful in tests).

Agents should `describe` first, collect every input, then generate with
`--no-input` and explicit pairs.

## Conditional files and directories

Skip a path when an input is false. The filter belongs in the **filename**
(or directory name), not only in the file body:

```jinja
{{ "README.md" | renderif(die.include_docs) }}
```

If the condition is false, diecutter omits that path entirely (no empty
file, no recursion into a skipped directory). In file **contents**,
`renderif` emits an empty string.

Inputs can also set `when:` so they are not prompted and are omitted from
context when the expression is false.

## Nested child dies

A parent die can offer child dies under `templates:`. Parent inputs are
prompted first and are visible to every selected child. Siblings do not see
each other's inputs.

If one or more children have `when:` that evaluates true, those children are
applied (in map order). Otherwise the user picks one child from a
title/description menu; `--no-input` selects the first entry.

Parent skel is generated first, then each selected child, into the same
output directory.

## Compose shared pieces with imports

`pre_imports` and `post_imports` pull other dies into **one** layer
(composition, not extra git layers). Order for vars and skel:

1. Each `pre_imports` die (list order)
2. The active die
3. Each `post_imports` die (list order)

Later wins on conflicting input names and overlapping files. The layer
name is the active die's `name`.

## Layer a second die onto an existing repository

```sh
cd my-project
diecutter apply gl:org/overlay-die
```

Apply generates the new die on top of `diecutter/stack`, commits
`diecutter/<new-layer>`, merges into the stack, and appends the layer to
`.diecutter.yml`. The working tree picks up the new files when HEAD is
`main` or a descendant.

## Replay a layer after the source die changes

```sh
diecutter update hello --checkout v2.0
```

Diecutter regenerates that layer (and every later layer) with stored
inputs, merges `main` into a `<ref>-replay` branch, and opens a merge
request (`glab` on GitLab remotes, `gh` on GitHub). Use `--no-mr` to skip.
`--conflict-strategy diecutter|main|abort` controls non-interactive
conflicts.

## Copy files without rendering

`copy_without_render` is a list of globs relative to skel. Matching files
are copied as-is; **paths** are still Jinja-rendered. Matching directories
are copied recursively without rendering contents. Binary files are always
copied without rendering.

## Pin skel location

First match wins:

1. Environment variable `SKELROOT`
2. `skelroot` on the active nested `templates.<name>` entry
3. `skelroot` at the `die.yml` root
4. `skel`

## Default context for a user

Put shared defaults in `~/.diecutter.yml`:

```yaml
default_context:
  license: MIT
  author: Ada
```

Die defaults still apply for keys not listed there. CLI `key=value` wins
last.
