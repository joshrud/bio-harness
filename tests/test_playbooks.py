"""Domain playbooks: served over MCP, installed as Agent Skills, and only name tools that exist."""

import re
from importlib import resources

import pytest

from bioharness.cli import main
from bioharness.playbooks import get_playbook, list_playbooks, skill_dirs

ROOT = resources.files("bioharness")
METHODS = {p.name[:-3] for p in (ROOT / "stats" / "methods").iterdir() if p.name.endswith(".py") and not p.name.startswith("_")}
TEMPLATES = {p.name[:-3] for p in (ROOT / "plot" / "templates").iterdir() if p.name.endswith(".py") and not p.name.startswith("_")}


def test_every_playbook_has_frontmatter():
    books = list_playbooks()
    assert len(books) >= 20
    for b, d in zip(books, skill_dirs()):
        assert b["name"] == d.name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", b["name"])
        assert 40 < len(b["description"]) <= 1024


@pytest.mark.parametrize("name", [d.name for d in skill_dirs()])
def test_playbook_points_at_real_tools(name):
    body = get_playbook(name)
    named = set(re.findall(r"`([a-z][a-z0-9_]+)`", body))
    assert named & (METHODS | TEMPLATES), f"{name} names no analysis or template"


def test_get_playbook_lookup():
    assert "kaplan_meier" in get_playbook("Clinical Trials")
    assert get_playbook("bioharness-gwas") == get_playbook("gwas")
    assert get_playbook("flow_cytometry") == get_playbook("flow-cytometry")
    with pytest.raises(ValueError, match="Available"):
        get_playbook("astrology")


def test_init_installs_skills(tmp_path):
    assert main(["init", str(tmp_path), "--client", "claude-code"]) == 0
    skills = sorted(p.parent.name for p in (tmp_path / ".claude" / "skills").glob("*/SKILL.md"))
    assert skills == [d.name for d in skill_dirs()]
    custom = tmp_path / ".claude" / "skills" / "gwas" / "SKILL.md"
    custom.write_text("mine")
    assert main(["init", str(tmp_path), "--client", "claude-code"]) == 0
    assert custom.read_text() == "mine"


def test_reference_docs_are_current():
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "make_reference_docs.py"
    r = subprocess.run([sys.executable, str(script), "--check"])
    assert r.returncode == 0, "docs/reference.md is stale: run python scripts/make_reference_docs.py"
