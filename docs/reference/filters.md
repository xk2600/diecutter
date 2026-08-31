# Jinja filters

Diecutter uses Jinja2 with strict undefined and a small set of built-in
filters, globals, and tags. Extra extensions listed in `die.yml`
`extensions` are loaded in addition to these.

The loader search path while rendering a file is: the file's directory,
the die's `templates/` directory, and `../templates` relative to skel
(shared partials).

## Filters

### `jsonify`

Serialize an object as JSON (sorted keys, indent 4 by default).

```jinja
{{ die.settings | jsonify }}
{{ die.settings | jsonify(indent=2) }}
```

### `slugify`

Unicode-aware slug (`python-slugify`).

```jinja
{{ die.project_name | slugify }}
```

### `renderif`

Return the value when `condition` is true; otherwise skip or empty.

```jinja
{{ "README.md" | renderif(die.include_docs) }}
```

| Where it appears | False condition |
| --- | --- |
| File or directory **name** | Omit that path. Do not write an empty file. Do not recurse into a skipped directory. |
| File **contents** | Emit an empty string. |

`renderif` is the supported way to drop optional files. Putting the
condition only inside the file still writes the file (with empty body if
you filter the whole contents).

## Globals

### `random_ascii_string(length, punctuation=False)`

Return a cryptographically random ASCII string of `length` letters.
If `punctuation` is true, the corpus also includes `string.punctuation`.

```jinja
{{ random_ascii_string(32) }}
{{ random_ascii_string(16, punctuation=True) }}
```

### `uuid4()`

Return a new UUID4 string.

```jinja
{{ uuid4() }}
```

## Tags

### `{% now %}`

```jinja
{% now 'utc' %}
{% now 'utc', '%Y-%m-%d' %}
```

Timezone argument `'utc'` or `'z'` uses UTC. The optional second
argument is a `strftime` format. The default format is `%Y-%m-%d`.

## Environment knobs

`jinja2_env_vars` in `die.yml` is passed through to `jinja2.Environment`.
`extensions` is a list of import paths, for example:

```yaml
extensions:
  - jinja2.ext.do
jinja2_env_vars:
  trim_blocks: true
  lstrip_blocks: true
```

Built-in extensions (always loaded):

- `diecutter.extensions.JsonifyExtension`
- `diecutter.extensions.SlugifyExtension`
- `diecutter.extensions.RandomStringExtension`
- `diecutter.extensions.UUIDExtension`
- `diecutter.extensions.RenderIfExtension`
- `diecutter.extensions.TimeExtension`
