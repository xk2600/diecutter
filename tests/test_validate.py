from pathlib import Path

import pytest

from diecutter.exceptions import ValidationError
from diecutter.main import generate

from helpers import write_die


def test_regex_rejects(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: val
inputs:
  slug:
    type: str
    default: "Bad Name"
    validate:
      regex: "^[a-z0-9-]+$"
""",
        {"x.txt": "{{ diecutter.slug }}\n"},
    )
    with pytest.raises(ValidationError):
        generate(str(die), output_dir=tmp_path / "out", no_input=True, init_git=False)


def test_numeric_range(tmp_path: Path) -> None:
    die = write_die(
        tmp_path / "die",
        """
name: val
inputs:
  port:
    type: int
    default: 8080
    validate:
      min: 1
      max: 65535
""",
        {"port.txt": "{{ diecutter.port }}\n"},
    )
    dest = tmp_path / "out"
    generate(str(die), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "port.txt").read_text() == "8080\n"
