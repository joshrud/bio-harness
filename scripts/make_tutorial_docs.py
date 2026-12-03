"""Regenerate docs/tutorials/ from the tutorial catalog.

Replays every tutorial on its real data (downloads on first use), copies each figure into docs/img/tutorials/
and writes one Markdown page per domain plus an index. Needs network the first time.

    python scripts/make_tutorial_docs.py [tutorial ids...]
"""

from __future__ import annotations

import sys
from pathlib import Path

from bioharness.tutorials import DATASETS, DOMAINS, TUTORIALS, load_catalog, verify

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "tutorials"
IMG = ROOT / "docs" / "img" / "tutorials"


def _shrink(src: Path, dest: Path, width: int = 900) -> None:
    """Keep the repository light: resize and save as a 256-colour PNG."""
    from PIL import Image

    im = Image.open(src).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(dest, optimize=True)


def main(ids: list[str]) -> int:
    load_catalog()
    DOCS.mkdir(parents=True, exist_ok=True)
    IMG.mkdir(parents=True, exist_ok=True)
    results = verify(ids or None, Path.home() / ".cache" / "bioharness" / "tutorial-docs")
    figs: dict[tuple[str, int], str] = {}
    for r in results:
        if r.ok and r.figure and TUTORIALS[r.tutorial].steps[r.step - 1].figure:
            name = f"{r.tutorial}-{r.step}.png"
            _shrink(Path(r.figure), IMG / name)
            figs[(r.tutorial, r.step)] = name
    failed = [r for r in results if not r.ok]
    if failed and not ids:
        for r in failed:
            print(f"FAILED {r.tutorial} step {r.step}: {r.detail}", file=sys.stderr)
        return 1
    if not ids:
        for f in IMG.glob("*.png"):  # drop figures of steps that no longer exist
            stem, _, step = f.stem.rpartition("-")
            if (stem, int(step)) not in figs:
                f.unlink()
    index = ["# Tutorials", "",
             "Guided walk-throughs on real, openly licensed public data. Each one is a list of plain-English "
             "requests you type into the assistant, with the result you should see. Data is downloaded on first "
             "use (checked against a SHA-256 hash) and cached, never bundled.", "",
             "```bash", "bioharness tutorial list            # what is available",
             "bioharness tutorial sc-qc           # download the data and set up a project for one tutorial",
             "cd tutorial-pbmc3k && opencode      # then type the prompts from TUTORIAL.md", "```", "",
             "Every step is replayed against the real data by `bioharness tutorial verify`, so the expected "
             "results below are what the tools actually produce.", "",
             "| Area | Tutorials | Data |", "|---|---|---|"]
    for key, title in DOMAINS.items():
        ts = [t for t in TUTORIALS.values() if t.domain == key]
        if not ts:
            continue
        data = sorted({DATASETS[t.dataset].title for t in ts})
        index.append(f"| [{title}]({key}.md) | " + "<br>".join(f"[{t.title}]({key}.md#{t.id})" for t in ts)
                     + " | " + "<br>".join(data) + " |")
        page = [f"# {title}", ""]
        for t in ts:
            ds = DATASETS[t.dataset]
            size = "bundled with bio-harness" if not ds.remotes else f"~{max(ds.download_mb, 0.1):g} MB download"
            page += [f'<a id="{t.id}"></a>', f"## {t.title}", "", t.summary, "",
                     f"**Data:** {ds.title} ({size}). {ds.description}  ",
                     f"**Source:** {ds.citation}. **Licence:** {ds.license}. [More]({ds.homepage})", "",
                     f"**You will learn:** {'; '.join(t.learn)}.", "",
                     "```bash", f"bioharness tutorial {t.id}", "```", ""]
            for i, s in enumerate(t.steps, 1):
                page += [f"{i}. **Ask:** \"{s.prompt}\"", "", f"   **Expect:** {s.expect}", ""]
                if (t.id, i) in figs:
                    page += [f"   ![{t.title}, step {i}](../img/tutorials/{figs[(t.id, i)]})", ""]
        (DOCS / f"{key}.md").write_text("\n".join(page).rstrip() + "\n")
    (DOCS / "README.md").write_text("\n".join(index) + "\n")
    print(f"{len(results) - len(failed)} of {len(results)} steps ok; {len(figs)} figures; docs in {DOCS}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
