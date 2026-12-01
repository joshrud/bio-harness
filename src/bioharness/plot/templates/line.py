from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Line plot of a numeric column over an ordered x (time course, dose series), mean ± error per group."
PARAMS = {
    "x": "required: numeric or ordered x (e.g. timepoint_h, dose)",
    "y": "required: numeric column",
    "hue": "optional: one line per value of this column",
    "hue_order": "optional: list giving the order of hue groups (legend and colours)",
    "units": "optional: column identifying repeated subjects; draws one thin line per subject instead of error bands",
    "error": "sd | sem | ci95 (default sem)",
    "markers": "draw a marker at each point (default true)",
    "log_x / log_y": "log10 axes (default false)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    x, y, hue, units = p["x"], p["y"], p.get("hue"), p.get("units")
    require(df, x, y, hue, units)
    summary = {"template": "line"}
    df = drop_na(df, [x, y, hue], summary)
    errorbar = {"sd": "sd", "sem": "se", "ci95": ("ci", 95)}[p.get("error", "sem")]
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4.5))
    kw = dict(data=df, x=x, y=y, ax=ax, marker="o" if p.get("markers", True) else None, seed=0,
              markersize=point_size(6))
    if hue:
        levels = ordered(df[hue], p.get("hue_order"))
        kw.update(hue=hue, hue_order=levels, palette=colors_for(levels))
    else:
        kw.update(color=colors_for([y])[0])
    if units:
        kw.update(units=units, estimator=None, errorbar=None, lw=0.8, alpha=0.6)
    else:
        kw.update(errorbar=errorbar, err_style="bars")
    sns.lineplot(**kw)
    keys = [hue, x] if hue else [x]
    summary["n_per_point"] = {" / ".join(map(str, k if isinstance(k, tuple) else (k,))): int(n) for k, n in df.groupby(keys, observed=True).size().items()}
    if p.get("log_x"):
        ax.set_xscale("log")
    if p.get("log_y"):
        ax.set_yscale("log")
    if hue:
        place_legend(ax, title=hue)
    return finish(fig, ax, p, summary)
