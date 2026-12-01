from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Box, violin or strip plot of a numeric column by group, with every point shown, n per group "
    "in the tick labels, and an optional significance test (Mann-Whitney / Welch t for 2 groups, "
    "Kruskal-Wallis for more)."
)
PARAMS = {
    "x": "required: grouping column (e.g. treatment)",
    "y": "required: numeric column (e.g. expression)",
    "hue": "optional: second grouping column (e.g. timepoint)",
    "kind": "box | violin | strip (default box)",
    "order": "optional: list giving the order of x groups",
    "hue_order": "optional: list giving the order of hue groups",
    "points": "show individual points (default true)",
    "test": "auto | mannwhitney | ttest | kruskal | none (default auto; ignored when hue is set)",
    "test_label": "where to print the test result: top (inside, default) | title (under the title) | none",
    "show_n": "add (n=...) to the group labels (default true)",
    "log_y": "log10 y axis (default false)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    from scipy import stats

    x, y, hue = p["x"], p["y"], p.get("hue")
    require(df, x, y, hue)
    summary = {"template": "boxplot"}
    df = drop_na(df, [x, y, hue], summary)
    df[y] = pd.to_numeric(df[y], errors="coerce")
    df = drop_na(df, [y], summary)
    order = ordered(df[x], p.get("order"))
    hue_order = ordered(df[hue], p.get("hue_order")) if hue else None
    counts = df.groupby(x, observed=True)[y].size().to_dict()
    summary["n_per_group"] = {str(k): int(counts.get(k, 0)) for k in order}
    if hue:
        summary["n_per_subgroup"] = {
            f"{a} / {b}": int(n) for (a, b), n in df.groupby([x, hue], observed=True).size().items()
        }

    fig, ax = plt.subplots(figsize=fig_size(max(3.5, 1.1 * len(order) * (len(hue_order) if hue else 1) + 1.5), 4.5))
    kind = p.get("kind", "box")
    pal = colors_for(hue_order) if hue else colors_for(order)
    width = STYLE_STATE.get("box_width", 0.6 if kind == "box" else 0.8)
    pts = show_points(p)
    common = dict(data=df, x=x, y=y, order=order, ax=ax)
    if hue:
        common.update(hue=hue, hue_order=hue_order, palette=pal)
    else:
        common.update(hue=x, hue_order=order, palette=pal, legend=False)
    lw = STYLE_STATE.get("linewidth", 1)
    if kind == "violin":
        sns.violinplot(**common, inner="quartile", cut=0, linewidth=lw, width=width)
    elif kind == "box":
        sns.boxplot(**common, showfliers=not pts, width=width, linewidth=lw)
    if kind == "strip" or pts:
        pc = color("points", STYLE_STATE.get("point_color", "0.15"))
        strip = dict(data=df, x=x, y=y, order=order, ax=ax, color=pc, size=point_size(3.5),
                     alpha=point_alpha(0.7), jitter=0.15)
        if hue:
            strip.update(hue=hue, hue_order=hue_order, dodge=True, palette=[pc] * len(hue_order), legend=False)
        elif kind == "strip":
            strip.update(hue=x, hue_order=order, palette=pal, legend=False, color=None)
        sns.stripplot(**strip)
    ax.set_xticks(range(len(order)))
    show_n = p.get("show_n", True)
    ax.set_xticklabels([f"{g}\n(n={counts.get(g, 0)})" if show_n else str(g) for g in order])
    if p.get("log_y"):
        ax.set_yscale("log")

    test = p.get("test", "auto")
    groups = [df.loc[df[x] == g, y].values for g in order]
    if not hue and test != "none" and len(groups) >= 2 and all(len(g) >= 2 for g in groups):
        if len(groups) == 2 and test in ("auto", "mannwhitney"):
            r = stats.mannwhitneyu(*groups, alternative="two-sided")
            name = "Mann-Whitney U"
        elif len(groups) == 2 and test == "ttest":
            r = stats.ttest_ind(*groups, equal_var=False)
            name = "Welch t-test"
        else:
            r = stats.kruskal(*groups)
            name = "Kruskal-Wallis"
        summary["test"] = {"name": name, "statistic": float(r.statistic), "p": float(r.pvalue), "groups": [str(g) for g in order]}
        label = f"{name}, {fmt_p(r.pvalue)}"
        where = p.get("test_label", "top")
        if where == "title":
            p = {**p, "title": f"{p['title']}\n{label}" if p.get("title") else label}
        elif where != "none":
            headroom(ax)
            ax.text(0.02, 0.98, label, transform=ax.transAxes, va="top", ha="left", fontsize="small")
    if hue:
        place_legend(ax, title=hue)
    return finish(fig, ax, p, summary)
