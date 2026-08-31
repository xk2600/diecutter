from pathlib import Path

from diecutter.main import generate

from helpers import write_die


def test_pre_and_post_imports_layer_skels_and_vars(tmp_path: Path) -> None:
    pre = write_die(
        tmp_path / "pre",
        """
name: pre
from_pre: pre-value
project: default
""",
        {"pre.txt": "{{ diecutter.from_pre }}\n", "overlap.txt": "pre\n"},
    )
    post = write_die(
        tmp_path / "post",
        """
name: post
from_post: post-value
project: from-post
""",
        {"post.txt": "{{ diecutter.from_post }}\n", "overlap.txt": "post\n"},
    )
    active = write_die(
        tmp_path / "active",
        f"""
name: active
pre_imports:
  - {pre}
post_imports:
  - {post}
project: from-active
from_active: mid
""",
        {"mid.txt": "{{ diecutter.from_active }}\n", "overlap.txt": "active\n"},
    )
    dest = tmp_path / "out"
    generate(str(active), output_dir=dest, no_input=True, init_git=False)
    assert (dest / "pre.txt").read_text() == "pre-value\n"
    assert (dest / "mid.txt").read_text() == "mid\n"
    assert (dest / "post.txt").read_text() == "post-value\n"
    assert (dest / "overlap.txt").read_text() == "post\n"
