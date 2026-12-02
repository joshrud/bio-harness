"""``bioharness tutorial``: list tutorials, set one up as a project, or verify them against the real data."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import DATASETS, DOMAINS, TUTORIALS, _say, build_project, load_catalog, verify


def _list(domain: str | None = None) -> int:
    load_catalog()
    for key, title in DOMAINS.items():
        ts = [t for t in TUTORIALS.values() if t.domain == key]
        if not ts or (domain and domain != key):
            continue
        _say(f"\n{title}")
        for t in ts:
            ds = DATASETS[t.dataset]
            size = ("bundled" if not ds.remotes else "<0.1 MB download" if ds.download_mb < 0.1
                    else f"{ds.download_mb:g} MB download")
            _say(f"  {t.id:<20} {t.title}  [{len(t.steps)} steps, {size}]")
    _say("\nSet one up:  bioharness tutorial <id>        Check them all:  bioharness tutorial verify")
    return 0


def run(a: argparse.Namespace) -> int:
    from ..cli import _install_clients, _next_steps

    load_catalog()
    action = a.action
    if action == "list":
        return _list(a.ids[0] if a.ids else None)
    if action == "verify":
        work = Path(a.dir or "bioharness-tutorials").expanduser().resolve()
        results = verify(a.ids or None, work)
        bad = [r for r in results if not r.ok]
        _say(f"\n{len(results) - len(bad)} of {len(results)} tutorial steps reproduced"
             + ("" if not bad else ": " + ", ".join(f"{r.tutorial} step {r.step}" for r in bad)))
        return 1 if bad else 0
    if action not in TUTORIALS:
        _say(f"bioharness: no tutorial '{action}'. Run `bioharness tutorial list`.")
        return 2
    t = TUTORIALS[action]
    project = Path(a.dir or f"tutorial-{t.dataset}").expanduser().resolve()
    cfg = build_project(t, project, a.force)
    _install_clients(project, cfg, a)
    _say("")
    _say(f"Tutorial: {t.title}")
    for i, s in enumerate(t.steps, 1):
        _say(f'  {i}. "{s.prompt}"')
    _say(f"Expected results are in {project / 'TUTORIAL.md'}")
    _next_steps(project, a.client)
    return 0
