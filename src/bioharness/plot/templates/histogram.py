from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Histogram or density curve of a numeric column, optionally overlaid by group (e.g. VAF distribution, "
    "read lengths, marker intensity per sample, age by arm), with medians marked."
)
PARAMS = {
    "x": "required: numeric column",
    "hue": "optional: group column (overlaid)",
    "kind": "hist (default) | density | both",
    "bins": "number of bins (default auto)",
    "log_x": "log10 x axis (default false)",
    "stat": "count (default) | density | percent",
    "title / xlabel": "optional",
}


def plot(df, p, palette):
    x, hue = p["x"], p.get("hue")
    require(df, x, hue)
    summary = {"template": "histogram"}
    df = drop_na(df, [x, hue], summary).copy()
    df[x] = pd.to_numeric(df[x], errors="coerce")
    df = df.dropna(subset=[x])
    if p.get("log_x"):
        df = df[df[x] > 0]
    levels = ordered(df[hue]) if hue else None
    kind = p.get("kind", "hist")
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4))
    kw = dict(data=df, x=x, hue=hue, hue_order=levels, ax=ax, log_scale=bool(p.get("log_x")),
              palette=colors_for(levels, palette) if hue else None)
    if kind in ("hist", "both"):
        sns.histplot(**kw, bins=p.get("bins", "auto"), stat=p.get("stat", "density" if kind == "both" else "count"),
                     element="step", common_norm=False, kde=kind == "both", color=None if hue else palette[0])
    else:
        sns.kdeplot(**kw, common_norm=False, fill=True, alpha=0.25, color=None if hue else palette[0])
    meds = {}
    for lv, c in zip(levels or [None], colors_for(levels, palette) if hue else [palette[0]]):
        vals = df[x] if lv is None else df.loc[df[hue] == lv, x]
        m = float(vals.median())
        meds[str(lv) if lv is not None else "all"] = m
        ax.axvline(m, color=c, lw=0.9, ls="--")
    summary["median"] = meds
    summary["n"] = {k: int(((df[hue] == k) if hue else df[x].notna()).sum()) for k in (levels or ["all"])} if hue else int(len(df))
    if hue and ax.get_legend() is not None:
        place_legend(ax, title=hue)
    ax.set_xlabel(p.get("xlabel") or x)
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
