from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Bar chart of the mean of a numeric column per group with error bars (SD, SEM or 95% CI) and the individual points overlaid."
PARAMS = {
    "x": "required: grouping column",
    "y": "required: numeric column (raw values; the template computes the mean)",
    "hue": "optional: second grouping column",
    "error": "sd | sem | ci95 (default sem)",
    "order": "optional: list giving the order of x groups",
    "sort": "optional: desc | asc to order the bars by their mean (ignored when order is given)",
    "hue_order": "optional: list giving the order of hue groups",
    "points": "overlay individual points (default true)",
    "show_n": "add (n=...) to the group labels (default true)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    x, y, hue = p["x"], p["y"], p.get("hue")
    require(df, x, y, hue)
    summary = {"template": "bar"}
    df = drop_na(df, [x, y, hue], summary)
    order = ordered(df[x], p.get("order"))
    if p.get("sort") in ("asc", "desc") and not p.get("order"):
        means = df.groupby(x, observed=True)[y].mean().sort_values(ascending=p["sort"] == "asc")
        order = list(means.index)
    hue_order = ordered(df[hue], p.get("hue_order")) if hue else None
    err = p.get("error", "sem")
    errorbar = {"sd": "sd", "sem": "se", "ci95": ("ci", 95)}[err]
    keys = [x, hue] if hue else [x]
    g = df.groupby(keys, observed=True)[y]
    summary["stats"] = [
        {"group": " / ".join(map(str, k if isinstance(k, tuple) else (k,))), "n": int(n), "mean": float(m), "sd": float(s) if s == s else None}
        for (k, n), m, s in zip(g.size().items(), g.mean(), g.std())
    ]
    summary["error_bars"] = err
    fig, ax = plt.subplots(figsize=fig_size(max(3.5, 1.0 * len(order) * (len(hue_order) if hue else 1) + 1.5), 4.5))
    lw = STYLE_STATE.get("linewidth", 1)
    kw = dict(data=df, x=x, y=y, order=order, ax=ax, errorbar=errorbar, capsize=0.15, err_kws={"linewidth": lw},
              width=STYLE_STATE.get("box_width", 0.8))
    if hue:
        kw.update(hue=hue, hue_order=hue_order, palette=colors_for(hue_order))
    else:
        kw.update(hue=x, hue_order=order, palette=colors_for(order), legend=False)
    sns.barplot(**kw, seed=0)
    if show_points(p):
        pc = color("points", STYLE_STATE.get("point_color", "0.15"))
        s = dict(data=df, x=x, y=y, order=order, ax=ax, color=pc, size=point_size(3), alpha=point_alpha(0.7), jitter=0.15)
        if hue:
            s.update(hue=hue, hue_order=hue_order, dodge=True, palette=[pc] * len(hue_order), legend=False)
        sns.stripplot(**s)
    counts = df.groupby(x, observed=True).size().to_dict()
    ax.set_xticks(range(len(order)))
    show_n = p.get("show_n", True)
    ax.set_xticklabels([f"{k}\n(n={counts.get(k, 0)})" if show_n else str(k) for k in order])
    if p.get("ylabel") is None:
        ax.set_ylabel(f"{y} (mean ± {err.upper() if err != 'ci95' else '95% CI'})")
    if hue:
        place_legend(ax, title=hue)
    return finish(fig, ax, p, summary)
