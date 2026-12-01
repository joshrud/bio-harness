from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Dose-response curves: points (or mean +/- SD per dose) on a log-dose axis with a fitted 4-parameter "
    "logistic curve per group, and the IC50/EC50 for each group in the legend."
)
PARAMS = {
    "dose": "required: concentration column (> 0 for the log axis; 0 = vehicle, drawn at the left edge)",
    "response": "required: response column",
    "group": "optional: one curve per group (compound, cell line)",
    "summary_points": "true to draw mean +/- SD per dose instead of every replicate (default false)",
    "fit": "draw the 4PL fit (default true)",
    "dose_unit": "e.g. 'µM' for the axis label",
    "order": "optional list of groups",
    "title / xlabel / ylabel": "optional labels",
}


def _f4(x, bottom, top, logec50, hill):
    return bottom + (top - bottom) / (1 + 10 ** ((logec50 - np.log10(x)) * hill))


def plot(df, p, palette):
    from scipy.optimize import curve_fit

    d, r, g = p["dose"], p["response"], p.get("group")
    require(df, d, r, g)
    summary = {"template": "dose_response"}
    df = drop_na(df, [d, r, g], summary).copy()
    df[d] = pd.to_numeric(df[d], errors="coerce")
    df[r] = pd.to_numeric(df[r], errors="coerce")
    pos = df.loc[df[d] > 0, d]
    if pos.empty:
        raise SystemExit("No positive doses to put on a log axis.")
    zero_x = pos.min() / 10
    levels = ordered(df[g], p.get("order")) if g else ["all"]
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4.2))
    fits = {}
    for lv, c in zip(levels, colors_for(levels, palette)):
        sub = df if not g else df[df[g] == lv]
        x = sub[d].where(sub[d] > 0, zero_x).to_numpy(float)
        y = sub[r].to_numpy(float)
        label = str(lv)
        if p.get("fit", True) and len(np.unique(x)) >= 4:
            corr = np.corrcoef(np.log10(x), y)[0, 1]
            try:
                popt, pcov = curve_fit(_f4, x, y, p0=[y.min(), y.max(), np.median(np.log10(x)), 1.0 if corr >= 0 else -1.0],
                                       maxfev=20000)
                xs = np.logspace(np.log10(x.min()), np.log10(x.max()), 200)
                ax.plot(xs, _f4(xs, *popt), color=c, lw=1.6)
                ec = 10 ** popt[2]
                fits[str(lv)] = {"ec50": float(ec), "hill": float(popt[3]), "top": float(popt[1]), "bottom": float(popt[0])}
                label += f" (EC50 {ec:.3g})"
            except Exception as e:
                summary.setdefault("warnings", []).append(f"{lv}: fit failed ({e})")
        if p.get("summary_points"):
            agg = pd.DataFrame({"x": x, "y": y}).groupby("x")["y"].agg(["mean", "std"]).reset_index()
            ax.errorbar(agg["x"], agg["mean"], yerr=agg["std"], fmt="o", color=c, ms=5, capsize=2, label=label)
        else:
            ax.scatter(x, y, s=point_area(22), color=c, alpha=0.85, lw=0, label=label)
    ax.set_xscale("log")
    if (df[d] <= 0).any():
        ax.axvline(zero_x * 1.8, color="0.7", lw=0.6, ls=":")
        summary.setdefault("notes", []).append("dose 0 (vehicle) drawn at the left edge")
    unit = p.get("dose_unit")
    ax.set_xlabel(p.get("xlabel") or (f"{d} ({unit})" if unit else d))
    ax.set_ylabel(p.get("ylabel") or r)
    place_legend(ax, default="right")
    summary["fits"] = fits
    summary["n_per_group"] = {str(lv): int(((df[g] == lv) if g else df[d].notna()).sum()) for lv in levels}
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
