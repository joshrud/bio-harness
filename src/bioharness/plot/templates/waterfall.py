from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Waterfall plot: one bar per subject sorted from largest increase to largest decrease (e.g. best % change in "
    "tumour size), coloured by a group or response category, with optional reference lines (e.g. +20% / -30% "
    "RECIST). Also works for ranked CRISPR/gene scores when there are few enough items."
)
PARAMS = {
    "value": "required: numeric column (e.g. best_pct_change)",
    "id": "optional: subject id column (for the summary)",
    "color_by": "optional: column for bar colours (e.g. arm or best overall response)",
    "lines": "reference lines (default [20, -30] if the value looks like % change, else none)",
    "order": "optional list of colour levels",
    "title / ylabel": "optional",
}


def plot(df, p, palette):
    v, cb = p["value"], p.get("color_by")
    require(df, v, cb, p.get("id"))
    summary = {"template": "waterfall"}
    df = drop_na(df, [v], summary).sort_values(v, ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=fig_size(max(5, min(12, 0.12 * len(df) + 3)), 4))
    if cb:
        levels = ordered(df[cb].astype(str), p.get("order"))
        cmap = dict(zip(levels, colors_for(levels, palette)))
        cols = df[cb].astype(str).map(cmap)
        from matplotlib.patches import Patch

        handles = [Patch(color=cmap[lv], label=f"{lv} (n={int((df[cb].astype(str) == lv).sum())})") for lv in levels]
    else:
        cols = [palette[0]] * len(df)
        handles = None
    ax.bar(np.arange(len(df)), df[v], color=cols, width=0.85)
    pct = "pct" in v.lower() or "%" in v or "percent" in v.lower() or "change" in v.lower()
    for ln in p.get("lines", [20, -30] if pct else []):
        ax.axhline(float(ln), color="0.4", lw=0.8, ls="--")
    ax.axhline(0, color="0.2", lw=0.8)
    ax.set_xticks([])
    ax.set_xlim(-1, len(df))
    ax.spines["bottom"].set_visible(False)
    ax.set_ylabel(p.get("ylabel") or v)
    ax.set_xlabel(f"Subjects (n={len(df)})")
    if handles:
        place_legend(ax, title=cb, handles=handles, labels=[h.get_label() for h in handles])
    summary["n"] = int(len(df))
    if pct:
        summary["below_minus30"] = int((df[v] <= -30).sum())
        summary["above_plus20"] = int((df[v] >= 20).sum())
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
