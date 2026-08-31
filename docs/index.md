# Overview

Diecutter generates project trees from template repositories called **dies**.
A die is a directory (or git repo, zip, or abbreviation) that contains
`die.yml` and a skeleton tree. Diecutter renders that skeleton with Jinja2
and writes the result into `--output-dir`.

The CLI and Python package are named `diecutter`. Templates see a single
Jinja object named **`die`**:

```jinja
{{ die.project_name }}
```

Dies are not Cookiecutter templates. Configuration is YAML, the skeleton is
a static `skel/` directory (contents expand into the output directory — there
is no `{{ die.project_slug }}/` wrapper), and generated repositories can stack
multiple dies as git **layers** that replay when a source die changes.

## Terminology

| Term | Meaning |
| --- | --- |
| **die** | A template repository containing `die.yml` and a skeleton tree |
| **skel** | Directory whose contents are rendered into the output directory |
| **input** | A prompted or defaulted variable stored on the `die` Jinja object |
| **import** | A die whose vars, templates, and skel are composed into another die |
| **layer** | One source die applied onto a target repository, tracked in git |

## Die layout

```text
my-die/
  die.yml              # required
  skel/                # default skeleton; contents expand into the output dir
  hooks/               # optional pre_prompt / pre_gen_project / post_gen_project
  templates/           # optional Jinja partials ({% include %} / {% extends %})
```

## What a run does

1. Resolve the die URI (local path, git URL, zip, or `gh:` / `gl:` / `bb:`).
2. Compose `pre_imports` and `post_imports`.
3. Run `pre_prompt` (if present).
4. Prompt for inputs (or use defaults / `key=value` with `--no-input`).
5. Expand skel into `--output-dir`, then any selected nested `templates`.
6. Run `post_gen_project`.
7. Write `.diecutter.yml` and, unless `--no-git`, commit onto
   `diecutter/stack` and `diecutter/<layer-name>`.

## Next

- [Installation](overview/installation.md)
- [Simple Walk Through](overview/walkthrough.md)
- [Common Use-cases](use-cases.md)
- [Examples](examples.md)
- [Reference](reference/cli.md)
