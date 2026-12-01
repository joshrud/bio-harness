from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Scatter plot of two numeric columns, optionally coloured by group, with optional linear fit and correlation."
PARAMS = {
    "x": "required: numeric column",
    "y": "required: numeric column",
    "hue": "optional: column to colour points by",
    "fit": "draw a linear fit (default false)",
    "corr": "pearson | spearman | none (default spearman)",
    "label": "optional: column with point labels (only labels up to 30 points)",
    "log_x / log_y": "log10 axes (default false)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    from scipy import stats

    x, y, hue = p["x"], p["y"], p.get("hue")
    require(df, x, y, hue, p.get("label"))
    summary = {"template": "scatter"}
    df = drop_na(df, [x, y], summary)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    kw = dict(data=df, x=x, y=y, ax=ax, s=28, alpha=0.8, edgecolor="none")
    if hue:
        levels = ordered(df[hue].astype(str))
        df = df.assign(**{hue: df[hue].astype(str)})
        kw.update(data=df, hue=hue, hue_order=levels, palette=palette[: len(levels)])
    else:
        kw.update(color=palette[0])
    sns.scatterplot(**kw)
    if p.get("fit"):
        sns.regplot(data=df, x=x, y=y, scatter=False, ax=ax, seed=0, color="0.3", line_kws={"lw": 1})
    corr = p.get("corr", "spearman")
    if corr != "none" and len(df) >= 3:
        f = stats.spearmanr if corr == "spearman" else stats.pearsonr
        r = f(df[x], df[y])
        rho = float(r.statistic if hasattr(r, "statistic") else r[0])
        pv = float(r.pvalue if hasattr(r, "pvalue") else r[1])
        sym = "ρ" if corr == "spearman" else "r"
        summary["correlation"] = {"method": corr, "r": rho, "p": pv, "n": len(df)}
        ax.text(0.02, 0.98, f"{sym} = {rho:.2f}, {fmt_p(pv)}, n = {len(df)}", transform=ax.transAxes, va="top", fontsize=9)
    if p.get("label") and len(df) <= 30:
        for _, r in df.iterrows():
            ax.annotate(str(r[p["label"]]), (r[x], r[y]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    if p.get("log_x"):
        ax.set_xscale("log")
    if p.get("log_y"):
        ax.set_yscale("log")
    if hue:
        ax.legend(title=hue, frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left")
    return finish(fig, ax, p, summary)
