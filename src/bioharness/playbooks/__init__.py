"""Domain playbooks: one Agent Skill per domain (``<name>/SKILL.md`` with name/description frontmatter).

They are served over MCP (``list_playbooks`` / ``get_playbook`` on the stats server) for any client, and
``bioharness init`` also copies them into ``.claude/skills`` and ``.opencode/skills`` so clients that
support Agent Skills load them on demand.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml


def _root() -> Path:
    return Path(str(resources.files("bioharness") / "playbooks"))


def _parse(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        return yaml.safe_load(fm) or {}, body.lstrip()
    return {}, text


def skill_dirs() -> list[Path]:
    return sorted(d for d in _root().iterdir() if d.is_dir() and (d / "SKILL.md").exists())


def list_playbooks() -> list[dict[str, str]]:
    out = []
    for d in skill_dirs():
        fm, _ = _parse((d / "SKILL.md").read_text())
        out.append({"name": fm.get("name", d.name), "description": fm.get("description", "")})
    return out


def get_playbook(name: str) -> str:
    key = name.strip().lower().replace(" ", "-").replace("_", "-").removeprefix("bioharness-")
    for d in skill_dirs():
        fm, body = _parse((d / "SKILL.md").read_text())
        if key in (d.name, str(fm.get("name", "")).removeprefix("bioharness-")):
            return body
    raise ValueError(f"No playbook '{name}'. Available: {[p['name'] for p in list_playbooks()]}")
