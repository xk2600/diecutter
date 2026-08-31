from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_renderif_skips_file(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: cond
include_docs: false
""",
        {
            "{{ 'README.md' | renderif(diecutter.include_docs) }}": "docs\n",
            "keep.txt": "kept\n",
        },
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "keep.txt").is_file()
    assert not (dest / "README.md").exists()


def test_renderif_keeps_file_when_true(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: cond
include_docs: true
""",
        {"{{ 'README.md' | renderif(diecutter.include_docs) }}": "docs\n"},
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "README.md").read_text() == "docs\n"
