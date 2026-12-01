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
