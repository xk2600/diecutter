# Hooks API

Dies may run scripts at three points in a generate/apply run, plus
optional **per-input** hooks that validate or rewrite a single value.

`--accept-hooks yes|ask|no` (default `yes`) controls die-level hooks.
`--keep-project-on-failure` retains the output directory on error.

## Die-level hooks

Scripts live in `hooks/` and are named `pre_prompt`, `pre_gen_project`, or
`post_gen_project`. Allowed filenames: `pre_prompt.py`, `pre_prompt.sh`,
`pre_prompt` (no extension), and the same pattern for the other two names.

Multiple matching files for one hook name are an error.

| Hook | When | Working directory |
| --- | --- | --- |
| `pre_prompt` | After die resolve, before prompts | Copy of the die (temp) |
| `pre_gen_project` | After prompts, before skel expansion | Output directory |
| `post_gen_project` | After skel expansion (and nested children) | Output directory |

`.py` files are invoked with `sys.executable`. Other files are executed
directly (the executable bit is set if needed on POSIX).

Non-zero exit aborts the run. stderr (or stdout if stderr is empty) is
included in the error.

### Jinja rendering of hook scripts

`pre_gen_project` and `post_gen_project` are **Jinja-rendered** into a
temp file before execution. The context is the same `die` object used for
skel:

```python
# hooks/post_gen_project.py
from pathlib import Path

Path(".name").write_text("{{ die.project_name }}\n")
```

`pre_prompt` is **not** rendered (inputs do not exist yet). It runs in a
copy of the die so the hook can rewrite `die.yml` or skel before prompts.

### Example: `pre_prompt`

```python
# hooks/pre_prompt.py
from pathlib import Path

# mutate the die copy before die.yml is re-read
yml = Path("die.yml")
text = yml.read_text()
yml.write_text(text.replace("project_name: example", "project_name: from-hook"))
```

Working directory is the copied die root.

### Example: `pre_gen_project`

```sh
#!/bin/sh
# hooks/pre_gen_project.sh
# cwd is the output directory; {{ die.project_name }} is already rendered
mkdir -p src/{{ die.pkg_name }}
```

## Per-input hooks

An input may set `hook:` to a Python or shell script relative to the die
root.

```yaml
inputs:
  project_name:
    type: str
    default: example-cli
    hook: hooks/inputs/project_name.py
```

stdin is the candidate value. The process environment includes:

| Variable | Meaning |
| --- | --- |
| `DIECUTTER_INPUT` | The candidate value |
| `DIECUTTER_<NAME>` | Each current `die` field, uppercased (`DIECUTTER_PROJECT_NAME`, …) |

The hook path must stay under the die root (path escape is rejected).

- Exit **0** accepts. If stdout is non-empty, it **replaces** the value
  (then type-coerced and validated again).
- Non-zero rejects; stderr is the error shown to the user.

```python
# hooks/inputs/project_name.py
import os
import sys

value = sys.stdin.read().strip()
if " " in value:
    sys.stderr.write("project_name must not contain spaces\n")
    sys.exit(1)
print(value.lower(), end="")
```

`choices_from.hook` uses the same runner: the script prints a YAML sequence
on stdout.

## `hooks:` in die.yml

The `hooks` root key is reserved for future structured config. Die-level
hooks are discovered by filename under `hooks/` as described above.
