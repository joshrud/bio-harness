from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Heatmap of a matrix (e.g. genes x samples) from long data (row, column, value), optionally z-scored "
    "per row and hierarchically clustered, with an optional annotation colour bar for columns."
)
PARAMS = {
    "row": "required: column giving heatmap rows (e.g. gene)",
    "col": "required: column giving heatmap columns (e.g. sample_id)",
    "value": "required: numeric column",
    "zscore": "z-score each row (default true)",
    "cluster": "cluster rows and columns (default true)",
    "col_annotation": "optional: column (constant per heatmap column) used to colour a bar above, e.g. treatment",
    "max_rows": "refuse to draw more than this many rows (default 200)",
    "title": "optional title",
}


def plot(df, p, palette):
    r, c, v, ann = p["row"], p["col"], p["value"], p.get("col_annotation")
    require(df, r, c, v, ann)
    summary = {"template": "heatmap"}
    df = drop_na(df, [r, c, v], summary)
    m = df.pivot_table(index=r, columns=c, values=v, aggfunc="mean")
    if m.shape[0] > int(p.get("max_rows", 200)):
        raise SystemExit(f"{m.shape[0]} rows is too many for a readable heatmap; filter to the top genes first.")
    if m.isna().any().any():
        summary.setdefault("warnings", []).append(f"{int(m.isna().sum().sum())} empty cells filled with row means")
        m = m.apply(lambda s: s.fillna(s.mean()), axis=1)
    summary["shape"] = list(m.shape)
    z = p.get("zscore", True)
    if z:
        sd = m.std(axis=1).replace(0, np.nan)
        m = m.sub(m.mean(axis=1), axis=0).div(sd, axis=0).fillna(0)
    col_colors = None
    if ann:
        a = df.drop_duplicates(c).set_index(c)[ann].reindex(m.columns)
        levels = ordered(a.astype(str))
        lut = dict(zip(levels, palette))
        col_colors = a.astype(str).map(lut)
        summary["annotation"] = {k: str(val) for k, val in lut.items()}
    cluster = p.get("cluster", True) and min(m.shape) >= 2
    g = sns.clustermap(
        m, cmap="RdBu_r" if z else "viridis", center=0 if z else None, row_cluster=cluster, col_cluster=cluster,
        col_colors=col_colors, figsize=(max(5, 0.25 * m.shape[1] + 3), max(4, 0.18 * m.shape[0] + 2.5)),
        yticklabels=m.shape[0] <= 80, xticklabels=True, cbar_kws={"label": "row z-score" if z else v},
        dendrogram_ratio=0.12,
    )
    if ann:
        from matplotlib.patches import Patch

        g.ax_heatmap.legend(handles=[Patch(color=col, label=k) for k, col in lut.items()], title=ann, frameon=False,
                            bbox_to_anchor=(1.15, 1.25), loc="upper left")
    if p.get("title"):
        g.figure.suptitle(p["title"], y=1.02)
    g.ax_heatmap.set_xlabel(c)
    g.ax_heatmap.set_ylabel(r)
    return g.figure, summary
