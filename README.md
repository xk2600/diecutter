# diecutter

Generate project trees from template repositories called **dies**.

Configuration is YAML (`die.yml`). Skeleton files live in `skel/` and expand
into the output directory. Templates see a Jinja object named `die`
(`{{ die.project_name }}`). Multiple dies can be layered; updates replay
through git branches and open a merge request into `main`.

```sh
pip install -e ".[test]"
diecutter describe ./my-die
diecutter ./my-die --no-input --output-dir ./out
```

Documentation: [docs/](docs/index.md) (Overview, use-cases, examples, and
reference). The design specification is [docs/SPEC.md](docs/SPEC.md).
