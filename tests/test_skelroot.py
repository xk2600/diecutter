import os
from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_skelroot_env(tmp_path: Path, monkeypatch) -> None:
    die = tmp_path / "die"
    die.mkdir()
    (die / "die.yml").write_text("name: envdie\nlabel: ok\n", encoding="utf-8")
    alt = die / "alt-skel"
    alt.mkdir()
    (alt / "from_env.txt").write_text("{{ diecutter.label }}\n", encoding="utf-8")
    monkeypatch.setenv("SKELROOT", "alt-skel")
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "from_env.txt").read_text() == "ok\n"
    monkeypatch.delenv("SKELROOT", raising=False)


def test_skelroot_in_die_yml(tmp_path: Path) -> None:
    die = tmp_path / "die"
    die.mkdir()
    (die / "die.yml").write_text("name: custom\nskelroot: body\nlabel: z\n", encoding="utf-8")
    body = die / "body"
    body.mkdir()
    (body / "z.txt").write_text("{{ diecutter.label }}\n", encoding="utf-8")
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "z.txt").read_text() == "z\n"
