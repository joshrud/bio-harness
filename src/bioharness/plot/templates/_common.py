# --- bio-harness common helpers (copied verbatim into every figure script) ---
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

# Okabe-Ito: colour-blind-safe categorical palette
OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]


def apply_style(style):
    style = style or {}
    np.random.seed(int(style.get("seed", 0)))  # jitter / bootstrap CIs are reproducible
    sns.set_theme(context=style.get("context", "paper"), style=style.get("theme", "ticks"), font_scale=style.get("font_scale", 1.2))
    plt.rcParams.update({
        "figure.dpi": 100,
        "savefig.dpi": style.get("dpi", 300),
        "axes.spines.top": False,
        "axes.spines.right": False,
        "pdf.fonttype": 42,  # editable text in Illustrator
        "svg.fonttype": "none",
        "svg.hashsalt": "bioharness",  # stable SVG ids -> byte-identical reruns
    })
    return style.get("palette") or OKABE_ITO


def require(df, *cols):
    missing = [c for c in cols if c and c not in df.columns]
    if missing:
        raise SystemExit(f"Columns not in data: {missing}. Available: {list(df.columns)}")


def drop_na(df, cols, summary):
    cols = [c for c in cols if c]
    before = len(df)
    out = df.dropna(subset=cols)
    if len(out) < before:
        summary.setdefault("warnings", []).append(f"dropped {before - len(out)} rows with missing {cols}")
    summary["rows_plotted"] = len(out)
    return out


def ordered(values, order=None):
    seen = list(pd.unique(values))
    if order:
        return [o for o in order if o in seen] + [v for v in seen if v not in order]
    try:
        return sorted(seen)
    except TypeError:
        return seen


def fmt_p(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "p = n/a"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3g}"


def finish(fig, ax, p, summary):
    if p.get("title"):
        ax.set_title(p["title"])
    if p.get("xlabel") is not None:
        ax.set_xlabel(p["xlabel"])
    if p.get("ylabel") is not None:
        ax.set_ylabel(p["ylabel"])
    fig.tight_layout()
    return fig, summary


def save(fig, fmt):
    """Save without timestamps so a rerun produces byte-identical files."""
    meta = {"png": {"Software": None}, "svg": {"Date": None}, "pdf": {"CreationDate": None, "ModDate": None}}
    fig.savefig(f"figure.{fmt}", bbox_inches="tight", metadata=meta.get(fmt))


def emit_summary(summary):
    print("BIOHARNESS_SUMMARY " + json.dumps(summary, default=str))
    sys.stdout.flush()


# Minimal styling helpers (same names and signatures as the full plot-styling layer, which
# replaces them): templates call these so per-call and journal styles apply once it's in.
def fig_size(w, h):
    return (w, h)


def colors_for(levels, palette=None):
    pal = list(palette or OKABE_ITO)
    return [pal[i % len(pal)] for i in range(len(levels))]


def color(name, default):
    return default


def point_area(default):
    return default


def place_legend(ax, title=None, default="right", handles=None, labels=None):
    if handles is None:
        handles, labels = ax.get_legend_handles_labels()
    if ax.get_legend() is not None:
        ax.get_legend().remove()
    if not handles:
        return None
    if default == "right":
        return ax.legend(handles, labels, title=title, frameon=False, loc="upper left", bbox_to_anchor=(1.02, 1),
                         borderaxespad=0)
    return ax.legend(handles, labels, title=title, frameon=False, loc="best" if default == "inside" else default)


def headroom(ax, frac=0.12):
    lo, hi = ax.get_ylim()
    if ax.get_yscale() == "log" and lo > 0:
        ax.set_ylim(lo, hi * (hi / lo) ** frac)
    else:
        ax.set_ylim(lo, hi + (hi - lo) * frac)
