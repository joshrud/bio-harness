from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Dot plot of features by groups (single-cell marker genes by cluster, proteins by condition): dot colour = "
    "mean expression, dot size = fraction of cells/samples where the feature is detected (> 0). Long input: one row "
    "per cell (or sample) x feature."
)
PARAMS = {
    "feature": "required: gene/feature column",
    "group": "required: cluster / cell type column",
    "value": "required: expression column",
    "scale": "standardise each feature's means across groups (default true)",
    "feature_order / group_order": "optional lists",
    "title": "optional",
}


def plot(df, p, palette):
    f, g, v = p["feature"], p["group"], p["value"]
    require(df, f, g, v)
    summary = {"template": "dotplot"}
    df = drop_na(df, [f, g], summary).copy()
    df[v] = pd.to_numeric(df[v], errors="coerce").fillna(0)
    agg = df.groupby([g, f])[v].agg(mean="mean", frac=lambda s: (s > 0).mean()).reset_index()
    feats = ordered(agg[f], p.get("feature_order")) if p.get("feature_order") else list(pd.unique(df[f]))
    groups = ordered(agg[g], p.get("group_order"))
    mat = agg.pivot(index=g, columns=f, values="mean").reindex(index=groups, columns=feats)
    frac = agg.pivot(index=g, columns=f, values="frac").reindex(index=groups, columns=feats).fillna(0)
    if p.get("scale", True):
        mat = (mat - mat.mean()) / mat.std(ddof=0).replace(0, 1)
    fig, ax = plt.subplots(figsize=fig_size(max(4.5, 2.6 + 0.4 * len(feats)), max(3.2, 1.6 + 0.34 * len(groups))))
    xx, yy = np.meshgrid(np.arange(len(feats)), np.arange(len(groups)))
    sc = ax.scatter(xx.ravel(), yy.ravel(), s=(frac.to_numpy().ravel() * 160) + 1, c=mat.to_numpy().ravel(),
                    cmap="RdBu_r" if p.get("scale", True) else "viridis", edgecolors="0.4", linewidths=0.3)
    ax.set_xticks(range(len(feats)))
    ax.set_xticklabels(feats, rotation=90, fontsize=8)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels(groups, fontsize=8)
    ax.set_xlim(-0.6, len(feats) - 0.4)
    ax.set_ylim(-0.6, len(groups) - 0.4)
    ax.invert_yaxis()
    fig.colorbar(sc, ax=ax, orientation="horizontal", shrink=0.5, pad=0.3 if len(feats) else 0.2, aspect=15,
                 label="scaled mean" if p.get("scale", True) else "mean")
    for fr in (0.25, 0.5, 1.0):
        ax.scatter([], [], s=fr * 160 + 1, c="0.5", label=f"{int(fr * 100)}%")
    place_legend(ax, title="detected in", default="right")
    summary.update({"features": len(feats), "groups": len(groups)})
    return finish(fig, ax, {"title": p.get("title")}, summary)
