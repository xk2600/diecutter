# diecutter

Generate project trees from template repositories called **dies**.

Configuration is YAML (`die.yml`). Skeleton files live in `skel/` and expand
into the output directory. Multiple dies can be layered; updates replay
through git branches and open a merge request into `main`.

```sh
pip install -e ".[test]"
diecutter describe ./my-die
diecutter ./my-die --no-input --output-dir ./out
```

See [docs/SPEC.md](docs/SPEC.md) for the full design.
