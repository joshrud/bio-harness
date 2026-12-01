from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Bar chart of the mean of a numeric column per group with error bars (SD, SEM or 95% CI) and the individual points overlaid."
PARAMS = {
    "x": "required: grouping column",
    "y": "required: numeric column (raw values; the template computes the mean)",
    "hue": "optional: second grouping column",
    "error": "sd | sem | ci95 (default sem)",
    "order": "optional: list giving the order of x groups",
    "points": "overlay individual points (default true)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    x, y, hue = p["x"], p["y"], p.get("hue")
    require(df, x, y, hue)
    summary = {"template": "bar"}
    df = drop_na(df, [x, y, hue], summary)
    order = ordered(df[x], p.get("order"))
    hue_order = ordered(df[hue]) if hue else None
    err = p.get("error", "sem")
    errorbar = {"sd": "sd", "sem": "se", "ci95": ("ci", 95)}[err]
    keys = [x, hue] if hue else [x]
    g = df.groupby(keys, observed=True)[y]
    summary["stats"] = [
        {"group": " / ".join(map(str, k if isinstance(k, tuple) else (k,))), "n": int(n), "mean": float(m), "sd": float(s) if s == s else None}
        for (k, n), m, s in zip(g.size().items(), g.mean(), g.std())
    ]
    summary["error_bars"] = err
    fig, ax = plt.subplots(figsize=(max(3.5, 1.0 * len(order) * (len(hue_order) if hue else 1) + 1.5), 4.5))
    kw = dict(data=df, x=x, y=y, order=order, ax=ax, errorbar=errorbar, capsize=0.15, err_kws={"linewidth": 1})
    if hue:
        kw.update(hue=hue, hue_order=hue_order, palette=palette[: len(hue_order)])
    else:
        kw.update(hue=x, hue_order=order, palette=palette[: len(order)], legend=False)
    sns.barplot(**kw, seed=0)
    if p.get("points", True):
        s = dict(data=df, x=x, y=y, order=order, ax=ax, color="0.15", size=3, alpha=0.7, jitter=0.15)
        if hue:
            s.update(hue=hue, hue_order=hue_order, dodge=True, palette=["0.15"] * len(hue_order), legend=False)
        sns.stripplot(**s)
    counts = df.groupby(x, observed=True).size().to_dict()
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([f"{k}\n(n={counts.get(k, 0)})" for k in order])
    if p.get("ylabel") is None:
        ax.set_ylabel(f"{y} (mean ± {err.upper() if err != 'ci95' else '95% CI'})")
    if hue:
        ax.legend(title=hue, frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left")
    return finish(fig, ax, p, summary)
