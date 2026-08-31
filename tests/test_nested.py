from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_parent_vars_visible_to_child_not_sibling(tmp_path: Path) -> None:
    parent = tmp_path / "parent"
    write_die(
        parent,
        """
name: parent
shared: from-parent
templates:
  child_a:
    path: ./child_a
    title: A
    when: "true"
  child_b:
    path: ./child_b
    title: B
    when: "true"
""",
        {"parent.txt": "{{ die.shared }}\n"},
    )
    write_die(
        parent / "child_a",
        """
name: child_a
only_a: aaa
""",
        {"a.txt": "{{ die.shared }}-{{ die.only_a }}\n"},
    )
    write_die(
        parent / "child_b",
        """
name: child_b
only_b: bbb
""",
        {"b.txt": "{{ die.shared }}-{{ die.only_b }}\n"},
    )
    dest = tmp_path / "out"
    generate(str(parent), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "parent.txt").read_text() == "from-parent\n"
    assert (dest / "a.txt").read_text() == "from-parent-aaa\n"
    assert (dest / "b.txt").read_text() == "from-parent-bbb\n"
    stored = (dest / ".diecutter.yml").read_text()
    assert "only_a" in stored
    assert "templates" in stored
