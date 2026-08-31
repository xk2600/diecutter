from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_expands_skel_into_output_dir(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: hello
project_name: demo
pkg_name: "{{ diecutter.project_name | replace('-', '_') }}"
""",
        {
            "README.md": "# {{ diecutter.project_name }}\n",
            "src/{{ diecutter.pkg_name }}/__init__.py": 'NAME = "{{ diecutter.project_name }}"\n',
        },
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "README.md").read_text() == "# demo\n"
    assert (dest / "src" / "demo" / "__init__.py").read_text() == 'NAME = "demo"\n'
    assert (dest / ".diecutter.yml").is_file()


def test_extra_context_overrides_defaults(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        "name: hello\nproject_name: demo\n",
        {"README.md": "{{ diecutter.project_name }}\n"},
    )
    dest = tmp_path / "out"
    generate(
        str(die),
        output_dir=dest,
        no_input=True,
        init_git=False,
        extra_context={"project_name": "other"},
    )
    assert (dest / "README.md").read_text() == "other\n"
