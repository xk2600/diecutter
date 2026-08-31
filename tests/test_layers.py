from pathlib import Path

from diecutter.gitutil import GitRepo
from diecutter.main import apply_layer, generate

from helpers import write_die


def test_create_makes_diecutter_branches(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        "name: base\nproject_name: demo\n",
        {"README.md": "{{ diecutter.project_name }}\n"},
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=True)
    git = GitRepo(dest)
    assert git.has_branch("main")
    assert git.has_branch("diecutter/stack")
    assert git.has_branch("diecutter/base")
    assert git.current_branch() == "main"


def test_apply_adds_second_layer(tmp_path: Path) -> None:
    base = write_die(
        tmp_path / "base",
        "name: base\nproject_name: demo\n",
        {"README.md": "{{ diecutter.project_name }}\n"},
    )
    overlay = write_die(
        tmp_path / "overlay",
        "name: extra\nflag: on\n",
        {"extra.txt": "{{ diecutter.flag }}\n"},
    )
    dest = tmp_path / "out"
    generate(str(base), output_dir=dest, no_input=True, init_git=True)
    apply_layer(str(overlay), output_dir=dest, no_input=True)
    git = GitRepo(dest)
    assert git.has_branch("diecutter/extra")
    assert (dest / "extra.txt").is_file()
    state = (dest / ".diecutter.yml").read_text()
    assert "base" in state
    assert "extra" in state
