import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Keep every test away from the real cache, log and configuration."""
    monkeypatch.setenv("SKILLFIND_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("SKILLFIND_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.delenv("SKILLFIND_NO_LOG", raising=False)


def write_skill(directory, name=None, description=None, body="", raw=None):
    """Create ``directory/SKILL.md`` and return its path."""
    os.makedirs(str(directory), exist_ok=True)
    path = os.path.join(str(directory), "SKILL.md")
    if raw is None:
        head = ["---"]
        if name is not None:
            head.append("name: %s" % name)
        if description is not None:
            head.append("description: %s" % description)
        head.append("---")
        raw = "\n".join(head) + "\n" + body
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(raw)
    return path


@pytest.fixture
def make_skill():
    return write_skill
