from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Ordination scatter (PCoA/NMDS/PCA scores, e.g. results.<name>_pcoa from the diversity analysis or "
    "results.<name> from pca): samples coloured by group with 95% confidence ellipses and group centroids, "
    "variance explained in the axis labels when given."
)
PARAMS = {
    "x": "required: first axis column (e.g. PCo1)",
    "y": "required: second axis column (e.g. PCo2)",
    "group": "optional: colour/ellipse group column",
    "label": "optional: point label column (sample)",
    "ellipses": "draw 95% ellipses per group (default true, groups with n >= 3)",
    "x_var / y_var": "optional fraction of variance explained, e.g. 0.31, added to axis labels",
    "title": "optional",
}


def _ellipse(ax, x, y, c):
    from matplotlib.patches import Ellipse

    cov = np.cov(x, y)
    vals, vecs = np.linalg.eigh(cov)
    order = vals.argsort()[::-1]
    vals, vecs = vals[order], vecs[:, order]
    ang = np.degrees(np.arctan2(*vecs[:, 0][::-1]))
    w, h = 2 * np.sqrt(vals * 5.991)
    ax.add_patch(Ellipse((x.mean(), y.mean()), w, h, angle=ang, fc=c, ec=c, alpha=0.12, lw=1.2))


def plot(df, p, palette):
    x, y, g, lab = p["x"], p["y"], p.get("group"), p.get("label")
    require(df, x, y, g, lab)
    summary = {"template": "ordination"}
    df = drop_na(df, [x, y], summary)
    fig, ax = plt.subplots(figsize=fig_size(5.6, 4.6))
    levels = ordered(df[g].astype(str)) if g else ["all"]
    for lv, c in zip(levels, colors_for(levels, palette)):
        d = df if not g else df[df[g].astype(str) == lv]
        ax.scatter(d[x], d[y], s=point_area(36), color=c, edgecolors="white", lw=0.5,
                   label=f"{lv} (n={len(d)})" if g else None, zorder=3)
        if g and p.get("ellipses", True) and len(d) >= 3:
            _ellipse(ax, d[x].to_numpy(float), d[y].to_numpy(float), c)
            ax.scatter(d[x].mean(), d[y].mean(), marker="+", s=80, color=c, zorder=4)
    if lab:
        for _, r in df.iterrows():
            ax.annotate(str(r[lab]), (r[x], r[y]), fontsize=6, xytext=(3, 2), textcoords="offset points")
    xv, yv = p.get("x_var"), p.get("y_var")
    ax.set_xlabel(p.get("xlabel") or (f"{x} ({float(xv) * 100:.1f}%)" if xv is not None else x))
    ax.set_ylabel(p.get("ylabel") or (f"{y} ({float(yv) * 100:.1f}%)" if yv is not None else y))
    ax.axhline(0, color="0.85", lw=0.6, zorder=0)
    ax.axvline(0, color="0.85", lw=0.6, zorder=0)
    if g:
        place_legend(ax, title=g)
    summary["n"] = int(len(df))
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
