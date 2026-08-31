from pathlib import Path

from typer.testing import CliRunner

from diecutter.cli import app

from helpers import write_die

runner = CliRunner()


def test_cli_describe(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        "name: cli\nproject_name: demo\n",
        {"README.md": "{{ diecutter.project_name }}\n"},
    )
    result = runner.invoke(app, ["describe", str(die)])
    assert result.exit_code == 0, result.output
    assert "project_name" in result.output
    assert "cli" in result.output


def test_cli_create_no_git(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        "name: cli\nproject_name: demo\n",
        {"README.md": "{{ diecutter.project_name }}\n"},
    )
    dest = tmp_path / "out"
    result = runner.invoke(
        app,
        ["create", str(die), "--no-input", "--no-git", "--output-dir", str(dest)],
    )
    assert result.exit_code == 0, result.output
    assert (dest / "README.md").read_text() == "demo\n"
