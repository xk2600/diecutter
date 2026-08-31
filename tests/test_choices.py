from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_choices_from_jinja(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: dyn
language: python
inputs:
  framework:
    type: choice
    depends_on: [language]
    choices_from:
      jinja: "{{ ['flask', 'fastapi'] if diecutter.language == 'python' else ['express'] }}"
    default: flask
""",
        {"fw.txt": "{{ diecutter.framework }}\n"},
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "fw.txt").read_text() == "flask\n"
