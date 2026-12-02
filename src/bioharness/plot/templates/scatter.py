from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Scatter plot of two numeric columns, optionally coloured by group, with optional linear fit and correlation."
PARAMS = {
    "x": "required: numeric column",
    "y": "required: numeric column",
    "hue": "optional: column to colour points by (a numeric column with many values gets a colour scale)",
    "hue_order": "optional: list giving the order of hue groups",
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
    fig, ax = plt.subplots(figsize=fig_size(5, 4.5))
    kw = dict(data=df, x=x, y=y, ax=ax, s=point_area(28), alpha=point_alpha(0.8), edgecolor="none")
    continuous = bool(hue) and pd.api.types.is_numeric_dtype(df[hue]) and df[hue].nunique() > 12
    if continuous:
        v = df[hue].astype(float)
        kw.update(hue=hue, palette=cmap_for(False), hue_norm=(float(v.min()), float(v.quantile(0.99))), legend=False)
        sm = plt.cm.ScalarMappable(cmap=cmap_for(False), norm=plt.Normalize(float(v.min()), float(v.quantile(0.99))))
        fig.colorbar(sm, ax=ax, shrink=0.8, label=hue)
    elif hue:
        df = df.assign(**{hue: df[hue].astype(str)})
        levels = ordered(df[hue], p.get("hue_order"))
        kw.update(data=df, hue=hue, hue_order=levels, palette=colors_for(levels))
    else:
        kw.update(color=colors_for([y])[0])
    sns.scatterplot(**kw)
    if p.get("fit"):
        sns.regplot(data=df, x=x, y=y, scatter=False, ax=ax, seed=0, color=color("fit", "0.3"),
                    line_kws={"lw": STYLE_STATE.get("linewidth", 1)})
    corr = p.get("corr", "spearman")
    if corr != "none" and len(df) >= 3:
        f = stats.spearmanr if corr == "spearman" else stats.pearsonr
        r = f(df[x], df[y])
        rho = float(r.statistic if hasattr(r, "statistic") else r[0])
        pv = float(r.pvalue if hasattr(r, "pvalue") else r[1])
        sym = "ρ" if corr == "spearman" else "r"
        summary["correlation"] = {"method": corr, "r": rho, "p": pv, "n": len(df)}
        headroom(ax, 0.1)
        ax.text(0.02, 0.98, f"{sym} = {rho:.2f}, {fmt_p(pv)}, n = {len(df)}", transform=ax.transAxes, va="top",
                fontsize="small")
    if p.get("log_x"):
        ax.set_xscale("log")
    if p.get("log_y"):
        ax.set_yscale("log")
    if hue and not continuous:
        place_legend(ax, title=hue)
    if p.get("label") and len(df) <= 30:
        label_points(ax, df[x], df[y], df[p["label"]])
    return finish(fig, ax, p, summary)
