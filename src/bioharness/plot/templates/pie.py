from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Pie or donut chart of parts of a whole: taxa in a microbiome sample, cell types in a sample, variant classes, "
    "responders vs non-responders. Shows the top-N categories and pools the rest as 'Other'. With `facet`, draws "
    "one pie per group (body site, condition, patient) in a grid with shared colours. Use `value` for abundances; "
    "without it, rows are counted."
)
PARAMS = {
    "category": "required: slice column (taxon, cell type, class)",
    "value": "optional: abundance column (summed per slice; default: count rows)",
    "facet": "optional: one pie per level of this column",
    "top_n": "slices to show before pooling the rest as 'Other' (default 8)",
    "donut": "draw a ring instead of a full pie (default false)",
    "labels": "percent (default) | name | both | none: what to write on the slices",
    "min_label_pct": "don't label slices smaller than this percentage (default 3)",
    "ncols": "pies per row with facet (default up to 4)",
    "title": "optional",
}


def plot(df, p, palette):
    cat, val, facet = p["category"], p.get("value"), p.get("facet")
    require(df, cat, val, facet)
    summary = {"template": "pie"}
    df = drop_na(df, [cat], summary).copy()
    df[cat] = df[cat].astype(str)
    if not val:
        df["_v"] = 1.0
        val = "_v"
    df[val] = pd.to_numeric(df[val], errors="coerce").fillna(0)
    if (df[val] < 0).any():
        raise SystemExit("Pie slices can't be negative; check the value column.")
    if facet:
        df[facet] = df[facet].astype(str)
        tab = df.pivot_table(index=facet, columns=cat, values=val, aggfunc="sum", fill_value=0)
    else:
        tab = df.groupby(cat)[val].sum().to_frame("all").T
    share = tab.div(tab.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    top_n = int(p.get("top_n", 8))
    top = list(share.mean().sort_values(ascending=False).index[:top_n])
    rest = [c for c in share.columns if c not in top]
    if rest:
        share["Other"] = share[rest].sum(axis=1)
    share = share[top + (["Other"] if rest else [])]
    pal = list(palette) + [matplotlib.colors.to_hex(plt.cm.tab20(i)) for i in range(20)]
    cols = colors_for(top, pal[: max(len(top), 1)]) + (["#BBBBBB"] if rest else [])
    n = len(share)
    ncols = int(p.get("ncols", min(n, 4)))
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=fig_size(3.0 * ncols + 2.2, 3.0 * nrows + 0.4), squeeze=False)
    mode = p.get("labels", "percent")
    min_pct = float(p.get("min_label_pct", 3))
    for ax, (name, row) in zip(axes.ravel(), share.iterrows()):
        vals = row.to_numpy(float)

        def lab(pct, _vals=vals):
            return f"{pct:.0f}%" if mode in ("percent", "both") and pct >= min_pct else ""

        wedge = {"linewidth": 0.8, "edgecolor": "white"}
        if p.get("donut"):
            wedge["width"] = 0.45
        names = [c if (mode in ("name", "both") and v * 100 >= min_pct) else "" for c, v in zip(share.columns, vals)]
        ax.pie(vals, labels=names, colors=cols, startangle=90, counterclock=False, wedgeprops=wedge,
               autopct=lab if mode in ("percent", "both") else None, pctdistance=0.78 if p.get("donut") else 0.68,
               textprops={"fontsize": 8})
        ax.set_aspect("equal")
        if facet:
            total = tab.loc[name].sum()
            ax.set_title(f"{name}" + (f"\n(n={int(total)})" if val == "_v" else ""), fontsize=10)
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    handles = [matplotlib.patches.Patch(color=c, label=str(lv)) for c, lv in zip(cols, share.columns)]
    fig.legend(handles=handles, loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=False,
               title=p.get("legend_title") or cat, fontsize=8)
    if p.get("title"):
        fig.suptitle(p["title"])
    fig.tight_layout()
    CURRENT["ax"] = axes.ravel()[0]
    summary["slices_pct"] = {str(k): {c: round(100 * float(v), 2) for c, v in r.items()} for k, r in share.iterrows()}
    summary["top"] = str(share.mean().drop("Other", errors="ignore").idxmax())
    if facet:
        summary["largest_slice_per_facet"] = {str(k): str(r.drop("Other", errors="ignore").idxmax())
                                             for k, r in share.iterrows()}
    summary["pooled_as_other"] = len(rest)
    return fig, summary
