# Simple Walk Through

This walk-through creates a tiny die, inspects it, and generates a project
without prompts.

## 1. Create a die

```sh
mkdir -p hello-die/skel
```

`hello-die/die.yml`:

```yaml
name: hello
project_name: demo
pkg_name: "{{ die.project_name | replace('-', '_') }}"
```

`hello-die/skel/README.md`:

```markdown
# {{ die.project_name }}

Package: `{{ die.pkg_name }}`
```

`hello-die/skel/src/{{ die.pkg_name }}/__init__.py`:

```python
NAME = "{{ die.project_name }}"
```

Path names are Jinja too: `skel/src/{{ die.pkg_name }}/` becomes
`src/demo/` when `project_name` is `demo`.

## 2. Describe the die

```sh
diecutter describe ./hello-die
```

Describe resolves the die (and any imports or nested children) and prints
inputs, defaults, and `renderif` logic. It does not write files or prompt.
Use it to learn which `key=value` pairs a `--no-input` run needs.

## 3. Generate

```sh
diecutter ./hello-die --no-input --output-dir ./hello-out
```

`--no-input` uses defaults from `die.yml` (and any `key=value` overlays).
The skel is expanded **into** `./hello-out`, not into a nested folder named
after the project. To get a named directory, pass it as `--output-dir`:

```sh
diecutter ./hello-die --no-input --output-dir ./projects/demo
```

## 4. Inspect the result

```text
hello-out/
  README.md              # "# demo"
  src/demo/__init__.py    # NAME = "demo"
  .diecutter.yml          # recorded layer + inputs
```

`.diecutter.yml` records the layer name, source URI, ref, and the values
that were used. Replay (`diecutter update`) reads this file.

Unless you passed `--no-git`, the output directory is a git repository
with:

- `main` — current HEAD after the initial commit
- `diecutter/stack` — fully templated stack
- `diecutter/hello` — this layer (from `name:` in `die.yml`)

## 5. Override an input

```sh
diecutter ./hello-die --no-input --output-dir ./other \
  project_name=my-cli
```

`pkg_name` is itself a Jinja default, so it becomes `my_cli` from
`my-cli`. Extra `key=value` arguments skip prompts for those keys.
