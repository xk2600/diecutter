from pathlib import Path

import yaml

from diecutter.main import describe_die

from helpers import write_die


def test_describe_lists_inputs_and_children(tmp_path: Path) -> None:
    parent = tmp_path / "parent"
    write_die(
        parent,
        """
name: parent
project_name: demo
templates:
  nested:
    path: ./nested
    title: Nested
""",
        {"{{ 'docs.md' | renderif(diecutter.include_docs) }}": "x\n"},
    )
    write_die(
        parent / "nested",
        """
name: nested
child_only: yes
""",
        {"c.txt": "c\n"},
    )
    text = describe_die(str(parent))
    data = yaml.safe_load(text)
    assert data["name"] == "parent"
    names = [item["name"] for item in data["inputs"]]
    assert "project_name" in names
    assert data["children"]
    assert data["children"][0]["name"] == "nested"
    assert any("renderif" in str(data["logic"]).lower() for _ in [0])
