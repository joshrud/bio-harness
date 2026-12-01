from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "MA plot of differential results: log2 fold change against mean abundance (log scale), significant features "
    "coloured, top hits labelled. Complements the volcano plot for RNA-seq and proteomics."
)
PARAMS = {
    "mean": "required: mean abundance column (e.g. baseMean, or mean of log intensities)",
    "fc": "required: log2 fold-change column",
    "p": "required: adjusted p column",
    "label": "optional: feature name column",
    "p_threshold": "default 0.05",
    "log_x": "log x axis (default true when all means > 0)",
    "top_n": "label this many (default 10)",
    "title": "optional",
}


def plot(df, p, palette):
    m, fc, pv, lab = p["mean"], p["fc"], p["p"], p.get("label")
    require(df, m, fc, pv, lab)
    summary = {"template": "ma"}
    df = drop_na(df, [m, fc], summary).copy()
    pt = float(p.get("p_threshold", 0.05))
    sig = df[pv].fillna(1) < pt
    fig, ax = plt.subplots(figsize=fig_size(5.8, 4.4))
    ax.scatter(df.loc[~sig, m], df.loc[~sig, fc], s=point_area(6), c="0.75", lw=0, rasterized=len(df) > 5000,
               label=f"ns ({int((~sig).sum())})")
    up, dn = sig & (df[fc] > 0), sig & (df[fc] < 0)
    ax.scatter(df.loc[up, m], df.loc[up, fc], s=point_area(10), c=color("up", "#D55E00"), lw=0, label=f"up ({int(up.sum())})")
    ax.scatter(df.loc[dn, m], df.loc[dn, fc], s=point_area(10), c=color("down", "#0072B2"), lw=0, label=f"down ({int(dn.sum())})")
    ax.axhline(0, color="0.3", lw=0.8)
    if p.get("log_x", (df[m] > 0).all()):
        ax.set_xscale("log")
    if lab:
        top = df[sig].nsmallest(int(p.get("top_n", 10)), pv)
        for _, r in top.iterrows():
            ax.annotate(str(r[lab]), (r[m], r[fc]), fontsize=7, xytext=(3, 2), textcoords="offset points")
        summary["labelled"] = top[lab].astype(str).tolist()
    ax.set_xlabel(p.get("xlabel") or m)
    ax.set_ylabel(p.get("ylabel") or f"log2 fold change ({fc})")
    place_legend(ax, default="upper right")
    summary.update({"up": int(up.sum()), "down": int(dn.sum()), "total": int(len(df))})
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
