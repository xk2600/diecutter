from pathlib import Path

from diecutter.gitutil import GitRepo
from diecutter.main import generate, update_layer

from helpers import write_die


def test_update_replays_and_creates_replay_branch(tmp_path: Path) -> None:
    die = tmp_path / "die"
    write_die(
        die,
        "name: base\nproject_name: demo\n",
        {"README.md": "v1 {{ diecutter.project_name }}\n"},
    )
    dest = tmp_path / "repo"
    generate(str(die), output_dir=dest, no_input=True, init_git=True)
    git = GitRepo(dest)
    git.checkout("main")
    (dest / "user.txt").write_text("mine\n", encoding="utf-8")
    git.commit("user change")

    (die / "skel" / "README.md").write_text("v2 {{ diecutter.project_name }}\n", encoding="utf-8")
    update_layer(
        "base",
        output_dir=dest,
        checkout="HEAD",
        no_input=True,
        conflict_strategy="diecutter",
        open_mr=False,
    )
    assert git.has_branch("HEAD-replay") or any("replay" in b for b in _branches(git))


def _branches(git: GitRepo) -> list[str]:
    result = git.run("branch")
    return [line.strip().lstrip("* ") for line in result.stdout.splitlines()]
