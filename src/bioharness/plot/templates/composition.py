from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Stacked relative-abundance bars (microbiome taxa per sample, cell-type proportions per sample or condition, "
    "variant classes per patient): each bar sums to 100%, the top-N categories get colours and the rest are pooled "
    "as 'Other'. Bars can be faceted or ordered by a group."
)
PARAMS = {
    "sample": "required: bar column (sample, patient, condition)",
    "category": "required: stacked category column (taxon, cell type)",
    "value": "optional: abundance column (default: count rows)",
    "group": "optional: group column; bars are ordered by group and the group is shown below",
    "top_n": "categories to show (default 10)",
    "normalize": "scale each bar to 100% (default true)",
    "title / ylabel": "optional",
}


def plot(df, p, palette):
    s, c, v, g = p["sample"], p["category"], p.get("value"), p.get("group")
    require(df, s, c, v, g)
    summary = {"template": "composition"}
    df = drop_na(df, [s, c], summary).copy()
    if not v:
        df["_v"] = 1.0
        v = "_v"
    tab = df.pivot_table(index=s, columns=c, values=v, aggfunc="sum", fill_value=0)
    if p.get("normalize", True):
        tab = tab.div(tab.sum(axis=1), axis=0) * 100
    top = tab.mean().sort_values(ascending=False).index[: int(p.get("top_n", 10))]
    other = tab.drop(columns=top).sum(axis=1)
    tab = tab[top]
    if other.sum() > 0:
        tab["Other"] = other
    if g:
        grp = df.drop_duplicates(s).set_index(s)[g]
        order = sorted(tab.index, key=lambda k: (str(grp.get(k)), str(k)))
        tab = tab.loc[order]
    pal = list(palette) + [plt.cm.tab20(i) for i in range(20)]
    cols = colors_for(list(top), pal[: max(len(top), 1)]) + (["0.8"] if "Other" in tab.columns else [])
    fig, ax = plt.subplots(figsize=fig_size(max(4, 0.32 * len(tab) + 3), 4.5))
    bottom = np.zeros(len(tab))
    for col, cc in zip(tab.columns, cols):
        ax.bar(np.arange(len(tab)), tab[col], bottom=bottom, color=cc, width=0.85, label=str(col), lw=0)
        bottom += tab[col].to_numpy()
    ax.set_xticks(np.arange(len(tab)))
    ax.set_xticklabels([str(i) for i in tab.index], rotation=90, fontsize=7)
    ax.set_xlim(-0.6, len(tab) - 0.4)
    if g:
        for lv in ordered(grp.loc[tab.index].astype(str)):
            idx = [i for i, k in enumerate(tab.index) if str(grp.get(k)) == lv]
            ax.annotate(lv, xy=(np.mean(idx), 0), xytext=(0, -50), textcoords="offset points", ha="center",
                        fontsize=8, fontweight="bold", annotation_clip=False)
    ax.set_ylabel(p.get("ylabel") or ("Relative abundance (%)" if p.get("normalize", True) else v))
    place_legend(ax, title=c)
    summary.update({"bars": int(len(tab)), "categories_shown": [str(x) for x in top]})
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
