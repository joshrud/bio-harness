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
    "cluster": "cluster rows and columns (default true); or cluster_rows / cluster_cols separately",
    "col_annotation": "optional: column (constant per heatmap column) used to colour a bar above, e.g. treatment",
    "annotation_order": "optional: list giving the order of col_annotation groups (legend and colours)",
    "col_order": "optional: list giving the column order (used when columns aren't clustered)",
    "vmin / vmax": "optional: colour scale limits",
    "max_rows": "refuse to draw more than this many rows (default 200)",
    "title": "optional title",
}
# colour maps: style.cmap (raw values) / style.diverging_cmap (z-scores)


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
    if p.get("col_order"):
        m = m[ordered(m.columns, p["col_order"])]
    summary["shape"] = list(m.shape)
    z = p.get("zscore", True)
    if z:
        sd = m.std(axis=1).replace(0, np.nan)
        m = m.sub(m.mean(axis=1), axis=0).div(sd, axis=0).fillna(0)
    col_colors, lut = None, {}
    if ann:
        a = df.drop_duplicates(c).set_index(c)[ann].reindex(m.columns)
        levels = ordered(a.astype(str), p.get("annotation_order"))
        lut = dict(zip(levels, colors_for(levels)))
        col_colors = a.astype(str).map(lut).rename(ann)
        summary["annotation"] = {k: str(val) for k, val in lut.items()}
    big = min(m.shape) >= 2
    row_cluster = bool(p.get("cluster_rows", p.get("cluster", True))) and big
    col_cluster = bool(p.get("cluster_cols", p.get("cluster", True))) and big
    size = fig_size(max(5, 0.25 * m.shape[1] + 3), max(4, 0.18 * m.shape[0] + 2.5))
    g = sns.clustermap(
        m, cmap=cmap_for(bool(z)), center=0 if z else None, vmin=p.get("vmin"), vmax=p.get("vmax"),
        row_cluster=row_cluster, col_cluster=col_cluster, col_colors=col_colors, figsize=size,
        yticklabels=m.shape[0] <= 80, xticklabels=True, cbar_kws={"label": "row z-score" if z else v},
        dendrogram_ratio=0.12, colors_ratio=0.03,
    )
    fig, hm = g.figure, g.ax_heatmap
    hm.set_xlabel(c)
    hm.set_ylabel(r)
    style_axes(fig, hm, skip={"xscale", "yscale", "xlim", "ylim", "xticks", "yticks", "legend"})
    # Put the colour bar (and the annotation legend above it) to the right of the row labels, clear of
    # the dendrograms and the title.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    pos = hm.get_position()
    right = pos.x1
    for t in [*hm.get_yticklabels(), hm.yaxis.label]:
        if t.get_text() and t.get_visible():
            right = max(right, fig.transFigure.inverted().transform((t.get_window_extent(rend).x1, 0))[0])
    x0 = right + 0.03
    cb_h = min(0.3, pos.height * 0.45)
    g.ax_cbar.set_position([x0, pos.y0, 0.025, cb_h])
    if ann and STYLE_STATE.get("legend") is not False:
        from matplotlib.patches import Patch

        title = STYLE_STATE.get("legend_title", ann)
        fig.legend(handles=[Patch(color=col, label=k) for k, col in lut.items()], title=None if title is False else title,
                   frameon=bool(STYLE_STATE.get("legend_frame", False)), loc="lower left",
                   bbox_to_anchor=(x0 - 0.01, pos.y0 + cb_h + 0.06), bbox_transform=fig.transFigure, borderaxespad=0)
    top = max(a.get_position().y1 for a in fig.axes if a.get_visible())
    if p.get("title"):
        fig.suptitle(p["title"], y=top + 0.02, va="bottom")
    CURRENT["ax"] = hm
    panel_label(fig, g.ax_row_dendrogram if row_cluster else hm, top=top)
    return fig, summary
