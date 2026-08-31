# die Jinja object

Every template, path, default, `when` expression, and hook that is
Jinja-rendered sees a single mapping named **`die`**. There is no
top-level `diecutter` object in the environment.

```jinja
{{ die.project_name }}
{{ die.pkg_name }}
```

In Python terms the render context is `{"die": { ...inputs and meta... }}`.

## User inputs

Every public input from `die.yml` (short-form root keys and `inputs:`) is
a field on `die` after prompting or `--no-input` defaults.

```jinja
# die.yml: project_name: demo
# skel/README.md
# {{ die.project_name }}
```

Boolean, int, float, choice, and mapping values keep their types in Jinja
(so `die.include_docs` is usable in `{% if die.include_docs %}` and in
`renderif`).

## Reserved / injected keys

These are merged onto `die` and are not prompted:

| Key | Meaning |
| --- | --- |
| `_template` | URI or path used for this die |
| `_output_dir` | Absolute output directory |
| `_repo_dir` | Resolved die repository directory |
| `_checkout` | Git ref after clone, if any |
| `extensions` | Extra Jinja2 extension import paths from `die.yml` |
| `jinja2_env_vars` | Extra kwargs passed to `jinja2.Environment` |

Avoid naming user inputs `_template`, `_output_dir`, `_repo_dir`,
`_checkout`, `extensions`, or `jinja2_env_vars`; injected keys overwrite
them after prompting.

## Private keys

- Keys with a leading `_` (but not `__`) on user inputs are **not** prompted.
  Their default is stored as-is.
- Keys with a leading `__` are not prompted but **are** Jinja-rendered from
  defaults.

Private keys are omitted from the stored layer inputs in `.diecutter.yml`
(names starting with `_`).

## Nested dies and visibility

When a parent selects a child under `templates:`:

- The child starts with a copy of the parent's public `die` fields
  (names that do not start with `_`).
- The child then prompts its own inputs; local names win for that child.
- Siblings do not see each other's inputs.
- Grandchildren see all ancestors.

## Rendering order for defaults

String defaults that contain `{{` or `{%` are rendered with the current
`die` object. Declare `depends_on` so the prompt engine resolves
dependencies first:

```yaml
project_name: example-cli
pkg_name: "{{ die.project_name | replace('-', '_') }}"
```

`choices` list items are also Jinja-rendered. `choices_from.jinja` is
evaluated against the same context.

## Strict undefined

Missing names fail at render time (`jinja2.StrictUndefined`). A typo such
as `{{ die.project_nam }}` aborts generation rather than inserting an empty
string.

## Filters, globals, and tags

Built-in filters and globals are documented in [Jinja filters](filters.md).
They are available wherever Jinja runs (skel paths, file bodies, defaults,
`when`, hook scripts for `pre_gen_project` / `post_gen_project`).
