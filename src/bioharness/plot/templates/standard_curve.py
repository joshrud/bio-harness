from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Standard curve (ELISA, MSD, BCA): standards as points with a 4PL (or linear) fit, and unknown samples "
    "overlaid at their back-calculated concentrations, coloured by whether they fall inside the standard range. "
    "Give rows with a known concentration (standards) and rows with a `calculated` concentration (unknowns, e.g. "
    "from the standard_curve analysis, UNION ALL'd in SQL)."
)
PARAMS = {
    "concentration": "required: known concentration (standards; NULL for unknowns)",
    "signal": "required: signal column",
    "calculated": "optional: back-calculated concentration column for unknowns",
    "model": "4pl (default) | linear",
    "log_x": "log x axis (default true for 4pl)",
    "unit": "concentration unit label",
    "title / xlabel / ylabel": "optional",
}


def _4pl(x, a, d, c, b):
    return d + (a - d) / (1 + (np.clip(x, 1e-12, None) / c) ** b)


def plot(df, p, palette):
    from scipy.optimize import curve_fit

    conc, sig, calc = p["concentration"], p["signal"], p.get("calculated")
    require(df, conc, sig, calc)
    summary = {"template": "standard_curve"}
    df = drop_na(df, [sig], summary).copy()
    std = df[df[conc].notna()]
    std = std.assign(**{conc: pd.to_numeric(std[conc])})
    model = p.get("model", "4pl")
    logx = p.get("log_x", model == "4pl")
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4.2))
    x, y = std[conc].to_numpy(float), std[sig].to_numpy(float)
    fx = x if not logx else np.where(x > 0, x, x[x > 0].min() / 3)
    ax.scatter(fx, y, color=palette[0], s=point_area(28), label=f"standards (n={len(x)})", zorder=3)
    xs = np.logspace(np.log10(fx.min()), np.log10(fx.max()), 200) if logx else np.linspace(x.min(), x.max(), 200)
    if model == "linear":
        k, m = np.polyfit(x, y, 1)
        ax.plot(xs, k * xs + m, color=palette[0])
        r2 = 1 - ((y - (k * x + m)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    else:
        popt, _ = curve_fit(_4pl, x, y, p0=[y[np.argmin(x)], y[np.argmax(x)], np.median(x[x > 0]), 1.0], maxfev=50000)
        ax.plot(xs, _4pl(xs, *popt), color=palette[0])
        r2 = 1 - ((y - _4pl(x, *popt)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    summary["r_squared"] = round(float(r2), 5)
    if calc:
        u = df[df[conc].isna() & df[calc].notna()]
        lo, hi = x[x > 0].min(), x.max()
        inr = u[calc].between(lo, hi)
        ax.scatter(u.loc[inr, calc], u.loc[inr, sig], marker="D", color=palette[1], s=point_area(24),
                   label=f"unknowns in range ({int(inr.sum())})", zorder=4)
        if (~inr).any():
            ax.scatter(u.loc[~inr, calc], u.loc[~inr, sig], marker="X", color="#D55E00", s=point_area(34),
                       label=f"outside standards ({int((~inr).sum())})", zorder=4)
        summary["unknowns"] = int(len(u))
        summary["unknowns_out_of_range"] = int((~inr).sum())
    if logx:
        ax.set_xscale("log")
    ax.text(0.03, 0.93, f"R² = {r2:.4f}", transform=ax.transAxes)
    unit = p.get("unit")
    ax.set_xlabel(p.get("xlabel") or (f"Concentration ({unit})" if unit else conc))
    ax.set_ylabel(p.get("ylabel") or sig)
    place_legend(ax, default="lower right")
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
