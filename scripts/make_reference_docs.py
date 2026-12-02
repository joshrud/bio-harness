"""Regenerate docs/reference.md from the code: every analysis, figure template and playbook.

    python scripts/make_reference_docs.py          # write the file
    python scripts/make_reference_docs.py --check  # exit 1 if it is out of date (used by the tests)
"""

from __future__ import annotations

import sys
from pathlib import Path

from bioharness.playbooks import list_playbooks
from bioharness.plot.sandbox import list_templates
from bioharness.stats.service import list_methods

OUT = Path(__file__).resolve().parents[1] / "docs" / "reference.md"


def _section(title: str, intro: str, items: dict[str, dict]) -> list[str]:
    lines = [f"## {title}", "", intro, ""]
    for name in sorted(items):
        it = items[name]
        lines += [f"### `{name}`", "", it.get("description", "").strip(), ""]
        params = it.get("params") or {}
        if params:
            lines += ["| Parameter | Meaning |", "|---|---|"]
            lines += [f"| `{k}` | {str(v).replace('|', '/')} |" for k, v in params.items()]
            lines.append("")
    return lines


def render() -> str:
    lines = [
        "# Reference: analyses, figures and playbooks",
        "",
        "Generated from the code by `scripts/make_reference_docs.py`; don't edit by hand. You never need to",
        "type these names: ask in plain English and the assistant picks the analysis and figure. This page is",
        "for checking what is available and what each option means.",
        "",
        "- [Analyses](#analyses) (`bioharness-stats` server, `run_analysis`)",
        "- [Figures](#figures) (`bioharness-plot` server, `make_plot`)",
        "- [Playbooks](#playbooks) (domain guidance the assistant loads with `get_playbook`)",
        "",
    ]
    lines += _section("Analyses", "Each analysis saves its result tables in the run folder and makes them queryable as "
                      "`results.<name>` (and `results.<name>_<part>`) for follow-up questions and figures.", list_methods())
    lines += _section("Figures", "Every figure also takes `style` (journal presets, palettes, sizes, fonts; see "
                      "[plot styling](plot-styling.md)).", list_templates())
    lines += ["## Playbooks", "", "| Playbook | When it applies |", "|---|---|"]
    lines += [f"| `{p['name']}` | {p['description'].replace('|', '/')} |" for p in list_playbooks()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text() == text else 1)
    OUT.write_text(text)
    print(f"wrote {OUT}")
