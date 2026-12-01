from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Embedding scatter for single-cell / spatial / chemical-space data: UMAP, t-SNE, PCA or tissue coordinates, "
    "coloured by a category (cluster, cell type, sample; labels drawn at cluster centres) or by a continuous value "
    "(gene expression, score). Handles hundreds of thousands of points."
)
PARAMS = {
    "x": "required: first coordinate column (e.g. UMAP_1, spatial_x)",
    "y": "required: second coordinate column",
    "color": "optional: column to colour by (categorical or numeric)",
    "label_clusters": "write category names at their centres (default true for <= 40 categories)",
    "equal_aspect": "same scale on both axes (default true; use for spatial data)",
    "point_size": "marker area (default scales with n)",
    "vmax_quantile": "clip continuous colours at this quantile (default 0.99)",
    "title": "optional",
}


def plot(df, p, palette):
    x, y, col = p["x"], p["y"], p.get("color")
    require(df, x, y, col)
    summary = {"template": "embedding"}
    df = drop_na(df, [x, y], summary)
    n = len(df)
    s = float(p.get("point_size", max(0.5, min(20, 30000 / max(n, 1)))))
    fig, ax = plt.subplots(figsize=fig_size(6, 5))
    numeric = col and pd.api.types.is_numeric_dtype(df[col]) and df[col].nunique() > 12
    if col and numeric:
        v = df[col].astype(float)
        vmax = v.quantile(float(p.get("vmax_quantile", 0.99)))
        order = np.argsort(v.to_numpy())  # high values on top
        sc = ax.scatter(df[x].to_numpy()[order], df[y].to_numpy()[order], c=v.to_numpy()[order], s=s, cmap="viridis",
                        vmax=vmax if vmax > v.min() else None, lw=0, rasterized=n > 5000)
        fig.colorbar(sc, ax=ax, shrink=0.7, label=col)
    elif col:
        levels = ordered(df[col].astype(str))
        cmap = dict(zip(levels, colors_for(levels, palette if len(levels) <= len(palette) else
                                           [plt.cm.tab20(i % 20) for i in range(len(levels))])))
        for lv in levels:
            d = df[df[col].astype(str) == lv]
            ax.scatter(d[x], d[y], s=s, color=cmap[lv], lw=0, label=f"{lv} ({len(d)})", rasterized=n > 5000)
        if p.get("label_clusters", len(levels) <= 40):
            for lv in levels:
                d = df[df[col].astype(str) == lv]
                ax.text(d[x].median(), d[y].median(), lv, fontsize=8, ha="center", va="center", fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.6))
        if len(levels) <= 30:
            leg = place_legend(ax, title=col)
            if leg is not None:
                for h in leg.legend_handles:
                    h.set_sizes([30])
        summary["counts"] = {lv: int((df[col].astype(str) == lv).sum()) for lv in levels[:50]}
    else:
        ax.scatter(df[x], df[y], s=s, color=palette[0], lw=0, rasterized=n > 5000)
    if p.get("equal_aspect", True):
        ax.set_aspect("equal", adjustable="datalim")
    if "spatial" in x.lower():
        ax.invert_yaxis()
    ax.set_xlabel(p.get("xlabel") or x)
    ax.set_ylabel(p.get("ylabel") or y)
    ax.set_xticks([])
    ax.set_yticks([])
    summary["points"] = n
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
