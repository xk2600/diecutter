# Examples

## Minimal die

```yaml
# die.yml
name: hello
project_name: demo
```

```markdown
# skel/README.md
Hello, {{ die.project_name }}
```

```sh
diecutter ./hello --no-input -o ./out
```

Writes `./out/README.md` containing `Hello, demo`.

## Derived inputs

Defaults are Jinja-rendered against the current `die` object, so later
inputs can depend on earlier ones (declare `depends_on` when order
matters):

```yaml
name: cli
project_name: example-cli
pkg_name: "{{ die.project_name | replace('-', '_') }}"
```

```toml
# skel/pyproject.toml
[project]
name = "{{ die.project_name }}"

[project.scripts]
{{ die.project_name }} = "{{ die.pkg_name }}.cli:main"
```

```sh
diecutter ./cli --no-input -o ./out project_name=sample-cli
```

`pkg_name` becomes `sample_cli`.

## Conditional documentation

```yaml
name: cond
include_docs: true
```

```text
skel/
  {{ 'README.md' | renderif(die.include_docs) }}
  keep.txt
```

```sh
diecutter ./cond --no-input -o ./out include_docs=false
```

`keep.txt` is written; `README.md` is not.

## Dynamic choice lists

```yaml
name: dyn
language: python
inputs:
  framework:
    type: choice
    depends_on: [language]
    choices_from:
      jinja: "{{ ['flask', 'fastapi'] if die.language == 'python' else ['express'] }}"
    default: flask
```

```text
# skel/fw.txt
{{ die.framework }}
```

`--no-input` with `language=python` writes `flask`.

## Nested children

```yaml
# parent/die.yml
name: parent
shared: from-parent
templates:
  child_a:
    path: ./child_a
    title: A
    when: "true"
  child_b:
    path: ./child_b
    title: B
    when: "true"
```

```yaml
# parent/child_a/die.yml
name: child_a
only_a: aaa
```

```jinja
{# parent/skel/parent.txt #}
{{ die.shared }}

{# parent/child_a/skel/a.txt #}
{{ die.shared }}-{{ die.only_a }}
```

Both children see `shared`. `only_a` is not visible in `child_b`. Stored
inputs in `.diecutter.yml` nest under `templates:`.

## Imports (composition)

```yaml
# active/die.yml
name: active
pre_imports:
  - ./pre
post_imports:
  - ./post
from_active: mid
```

Skel files from `pre`, then `active`, then `post` land in the same output
directory. Overlapping filenames keep the later file. Vars from later
imports override earlier names. This is still **one** git layer named
`active`.

## Per-input validation

```yaml
name: val
inputs:
  slug:
    type: str
    default: example
    validate:
      regex: "^[a-z0-9-]+$"
  port:
    type: int
    default: 8080
    validate:
      min: 1
      max: 65535
```

`--no-input` with a default that fails `regex` aborts with a validation
error. Interactive runs re-prompt.

## Post-generation hook

`hooks/post_gen_project.py` (Jinja-rendered before execution):

```python
from pathlib import Path

root = Path(".")
(root / ".generated").write_text("{{ die.project_name }}\n")
```

Working directory is the output directory. Non-zero exit aborts.
`--accept-hooks no` skips all hooks.

## Apply a second layer

```sh
diecutter ./base --no-input -o ./repo
cd repo
diecutter apply ../overlay --no-input
```

`.diecutter.yml` lists both layers. Git grows `diecutter/extra` (or
whatever the overlay `name:` is) and updates `diecutter/stack`.
