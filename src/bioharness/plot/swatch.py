"""Palette swatches simulated for each vision type (for check_palette)."""

from __future__ import annotations

import io

from .palettes import VISION_TYPES, simulate, to_rgb_array

TITLES = {"normal": "Normal vision", "deuteranopia": "Deuteranopia", "protanopia": "Protanopia",
          "tritanopia": "Tritanopia", "greyscale": "Greyscale"}


def swatch_png(colors: list[str], labels: list[str] | None = None) -> bytes:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    rgb = to_rgb_array(colors)
    labels = [str(x) for x in (labels or colors)]
    n = len(colors)
    fig = Figure(figsize=(max(4.0, 0.75 * n + 1.6), 0.45 * len(VISION_TYPES) + 0.6), dpi=110)
    ax = fig.add_axes((0.2, 0.02, 0.78, 0.8))
    for r, v in enumerate(VISION_TYPES):
        sim = simulate(rgb, v)
        for i in range(n):
            ax.add_patch(Rectangle((i, -r - 1), 0.92, 0.85, color=tuple(sim[i])))
        ax.text(-0.15, -r - 0.57, TITLES[v], ha="right", va="center", fontsize=8)
    for i, lab in enumerate(labels):
        ax.text(i + 0.46, 0.15, lab, ha="center", va="bottom", fontsize=7, rotation=30 if n > 6 else 0)
    ax.set_xlim(0, n)
    ax.set_ylim(-len(VISION_TYPES) - 0.1, 0.9)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", metadata={"Software": None})
    return buf.getvalue()
