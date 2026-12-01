from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Bland-Altman agreement plot: difference between two methods against their mean, with the mean bias and "
    "95% limits of agreement drawn and labelled."
)
PARAMS = {
    "method1": "required: column with method 1 values",
    "method2": "required: column with method 2 values",
    "percent": "plot the difference as % of the mean (default false)",
    "hue": "optional: colour points by this column",
    "title / xlabel / ylabel": "optional",
}


def plot(df, p, palette):
    a, b, hue = p["method1"], p["method2"], p.get("hue")
    require(df, a, b, hue)
    summary = {"template": "bland_altman"}
    df = drop_na(df, [a, b], summary).copy()
    x, y = df[a].astype(float), df[b].astype(float)
    m = (x + y) / 2
    d = (x - y) / m * 100 if p.get("percent") else x - y
    bias, sd = d.mean(), d.std(ddof=1)
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4.2))
    if hue:
        levels = ordered(df[hue])
        for lv, c in zip(levels, colors_for(levels, palette)):
            k = df[hue] == lv
            ax.scatter(m[k], d[k], s=point_area(22), color=c, label=str(lv), alpha=0.85, lw=0)
        place_legend(ax, title=hue)
    else:
        ax.scatter(m, d, s=point_area(22), color=palette[0], alpha=0.85, lw=0)
    for v, lab, ls in [(bias, "bias", "-"), (bias + 1.96 * sd, "+1.96 SD", "--"), (bias - 1.96 * sd, "-1.96 SD", "--")]:
        ax.axhline(v, color="0.3", lw=0.9, ls=ls)
        ax.text(1.0, v, f" {lab}: {v:.3g}", transform=ax.get_yaxis_transform(), va="center", fontsize=8)
    ax.axhline(0, color="0.8", lw=0.6)
    ax.set_xlabel(p.get("xlabel") or f"Mean of {a} and {b}")
    ax.set_ylabel(p.get("ylabel") or (f"({a} - {b}) / mean, %" if p.get("percent") else f"{a} - {b}"))
    summary.update({"n": int(len(d)), "bias": float(bias), "loa_low": float(bias - 1.96 * sd), "loa_high": float(bias + 1.96 * sd)})
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
