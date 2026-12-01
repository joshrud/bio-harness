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
    "points": "show individual points (default true)",
    "test": "auto | mannwhitney | ttest | kruskal | none (default auto; ignored when hue is set)",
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
    hue_order = ordered(df[hue]) if hue else None
    counts = df.groupby(x, observed=True)[y].size().to_dict()
    summary["n_per_group"] = {str(k): int(counts.get(k, 0)) for k in order}
    if hue:
        summary["n_per_subgroup"] = {
            f"{a} / {b}": int(n) for (a, b), n in df.groupby([x, hue], observed=True).size().items()
        }

    fig, ax = plt.subplots(figsize=(max(3.5, 1.1 * len(order) * (len(hue_order) if hue else 1) + 1.5), 4.5))
    kind = p.get("kind", "box")
    pal = palette[: len(hue_order)] if hue else palette[: len(order)]
    common = dict(data=df, x=x, y=y, order=order, ax=ax)
    if hue:
        common.update(hue=hue, hue_order=hue_order, palette=pal)
    else:
        common.update(hue=x, hue_order=order, palette=pal, legend=False)
    if kind == "violin":
        sns.violinplot(**common, inner="quartile", cut=0, linewidth=1)
    elif kind == "box":
        sns.boxplot(**common, showfliers=not p.get("points", True), width=0.6, linewidth=1)
    if kind == "strip" or p.get("points", True):
        strip = dict(data=df, x=x, y=y, order=order, ax=ax, color="0.15", size=3.5, alpha=0.7, jitter=0.15)
        if hue:
            strip.update(hue=hue, hue_order=hue_order, dodge=True, palette=["0.15"] * len(hue_order), legend=False)
        sns.stripplot(**strip)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([f"{g}\n(n={counts.get(g, 0)})" for g in order])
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
        ax.text(0.02, 0.98, f"{name}, {fmt_p(r.pvalue)}", transform=ax.transAxes, va="top", ha="left", fontsize=9)
    if hue:
        ax.legend(title=hue, frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left")
    return finish(fig, ax, p, summary)
