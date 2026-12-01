from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Fit dose-response or kinetic curves per group: 4-parameter logistic (Hill) giving IC50/EC50 with 95% CI, "
    "Hill slope, top, bottom and R²; 3PL (bottom fixed at 0); Michaelis-Menten (Vmax, Km); exponential growth "
    "(rate, doubling time). Also returns a fitted-curve table for plotting. Concentrations of 0 are kept for the "
    "fit's baseline but can't sit on a log axis."
)
PARAMS = {
    "dose": "required: concentration/dose (or substrate, or time for growth) column",
    "response": "required: response column (e.g. % viability, signal, rate, OD)",
    "group": "optional: fit one curve per group (compound, cell line ...)",
    "model": "4pl (default) | 3pl | mm (Michaelis-Menten) | exp (exponential growth)",
    "compare": "true to test whether EC50s differ between groups (extra sum-of-squares F test vs shared EC50)",
}
REQUIRES = ["scipy"]


def _f4(x, bottom, top, logec50, hill):
    return bottom + (top - bottom) / (1 + 10 ** ((logec50 - np.log10(x)) * hill))


def _f3(x, top, logec50, hill):
    return _f4(x, 0.0, top, logec50, hill)


def _mm(x, vmax, km):
    return vmax * x / (km + x)


def _exp(x, y0, k):
    return y0 * np.exp(k * x)


def _fit(x, y, model):
    from scipy.optimize import curve_fit

    pos = x > 0
    if model in ("4pl", "3pl"):
        lx = np.log10(x[pos]) if pos.any() else np.array([0.0])
        mid = np.median(lx)
        corr = np.corrcoef(np.log10(x[pos]), y[pos])[0, 1] if pos.sum() > 2 else 0
        top, bot = (y.max(), y.min())
        h0 = 1.0 if corr >= 0 else -1.0
        if model == "4pl":
            f, p0 = _f4, [bot, top, mid, h0]
        else:
            f, p0 = _f3, [top, mid, h0]
        xf = np.where(pos, x, np.min(x[pos]) / 1e3 if pos.any() else 1e-9)
        popt, pcov = curve_fit(f, xf, y, p0=p0, maxfev=20000)
        return f, popt, pcov, xf
    if model == "mm":
        popt, pcov = curve_fit(_mm, x, y, p0=[y.max(), np.median(x) or 1.0], maxfev=20000)
        return _mm, popt, pcov, x
    if model == "exp":
        yy = np.clip(y, 1e-12, None)
        k0 = np.polyfit(x, np.log(yy), 1)[0]
        popt, pcov = curve_fit(_exp, x, y, p0=[max(yy.min(), 1e-6), k0], maxfev=20000)
        return _exp, popt, pcov, x
    raise AnalysisError(f"Unknown model '{model}'")


def _row(g, x, y, model, summary):
    n = len(x)
    need = {"4pl": 5, "3pl": 4, "mm": 3, "exp": 3}[model]
    if n < need:
        summary.setdefault("warnings", []).append(f"{g}: only {n} points, need >= {need} to fit {model}")
        return None, None
    try:
        f, popt, pcov, xf = _fit(x, y, model)
    except Exception as e:
        summary.setdefault("warnings", []).append(f"{g}: fit failed ({e})")
        return None, None
    perr = np.sqrt(np.diag(pcov)) if np.all(np.isfinite(pcov)) else np.full(len(popt), np.nan)
    pred = f(xf, *popt)
    ss_res = float(((y - pred) ** 2).sum())
    r2 = 1 - ss_res / float(((y - y.mean()) ** 2).sum()) if n > 1 else None
    dof = max(n - len(popt), 1)
    tcrit = stats.t.ppf(0.975, dof)
    row = {"group": str(g), "n": n, "model": model, "r_squared": rnd(r2, 4), "sse": rnd(ss_res)}
    if model in ("4pl", "3pl"):
        names = ["bottom", "top", "log_ec50", "hill"] if model == "4pl" else ["top", "log_ec50", "hill"]
        vals = dict(zip(names, popt))
        errs = dict(zip(names, perr))
        if model == "3pl":
            vals["bottom"] = 0.0
        le, se = vals["log_ec50"], errs["log_ec50"]
        row.update({"ec50": rnd(10 ** le), "ec50_ci_low": rnd(10 ** (le - tcrit * se)),
                    "ec50_ci_high": rnd(10 ** (le + tcrit * se)), "hill": rnd(vals["hill"]),
                    "top": rnd(vals["top"]), "bottom": rnd(vals["bottom"]),
                    "direction": "decreasing" if (vals["top"] - vals["bottom"]) * vals["hill"] < 0 else "increasing"})
        xs = x[x > 0]
        if len(xs) and not (xs.min() <= 10 ** le <= xs.max()):
            row["flag"] = "EC50 outside tested range (extrapolated)"
    elif model == "mm":
        row.update({"vmax": rnd(popt[0]), "vmax_se": rnd(perr[0]), "km": rnd(popt[1]), "km_se": rnd(perr[1]),
                    "km_ci_low": rnd(popt[1] - tcrit * perr[1]), "km_ci_high": rnd(popt[1] + tcrit * perr[1])})
    else:
        row.update({"y0": rnd(popt[0]), "rate": rnd(popt[1]), "rate_se": rnd(perr[1]),
                    "doubling_time": rnd(np.log(2) / popt[1]) if popt[1] > 0 else None})
    if model in ("4pl", "3pl"):
        lo, hi = (x[x > 0].min(), x.max()) if (x > 0).any() else (1e-3, 1)
        grid = np.logspace(np.log10(lo), np.log10(hi), 100)
    else:
        grid = np.linspace(x.min(), x.max(), 100)
    curve = pd.DataFrame({"group": str(g), "dose": grid, "fitted": f(grid, *popt)})
    return row, (curve, ss_res, dof, f, popt)


def run(df, p, tables=None):
    summary = {"analysis": "dose_response"}
    d, r, g = p.get("dose"), p.get("response"), p.get("group")
    require(df, d, r, g)
    model = p.get("model", "4pl")
    df = df.copy()
    df[d] = numeric(df, d, summary)
    df[r] = numeric(df, r, summary)
    df = drop_na(df, [d, r, g], summary)
    if model in ("4pl", "3pl") and (df[d] < 0).any():
        raise AnalysisError("Negative doses can't be fitted on a log scale.")
    rows, curves, fits = [], [], {}
    levels = ordered(df[g]) if g else ["all"]
    for lv in levels:
        sub = df if not g else df[df[g] == lv]
        row, extra = _row(lv, sub[d].to_numpy(float), sub[r].to_numpy(float), model, summary)
        if row:
            rows.append(row)
            curves.append(extra[0])
            fits[lv] = extra
    out = {"main": pd.DataFrame(rows), "curve": pd.concat(curves, ignore_index=True) if curves else None}
    if p.get("compare") and model in ("4pl", "3pl") and len(fits) >= 2:
        # Shared-EC50 model: each group keeps its own top/bottom/hill, one common log EC50.
        from scipy.optimize import least_squares

        subs = [(df[df[g] == lv][d].to_numpy(float), df[df[g] == lv][r].to_numpy(float), fits[lv][4]) for lv in fits]
        x0 = [np.mean([s[2][-2] for s in subs])]
        for _, _, popt in subs:
            x0 += list(np.delete(popt, len(popt) - 2))

        def resid(th):
            le, rest, k = th[0], th[1:], len(subs[0][2]) - 1
            res = []
            for i, (x, y, _) in enumerate(subs):
                pr = list(rest[i * k:(i + 1) * k])
                pr.insert(len(pr) - 1, le)
                xf = np.where(x > 0, x, x[x > 0].min() / 1e3)
                res.append(y - (_f4(xf, *pr) if k == 3 else _f3(xf, *pr)))
            return np.concatenate(res)

        sh = least_squares(resid, x0)
        ss_shared = float((sh.fun ** 2).sum())
        ss_sep = sum(v[1] for v in fits.values())
        df_sep = sum(v[2] for v in fits.values())
        df_diff = len(fits) - 1
        F = ((ss_shared - ss_sep) / df_diff) / (ss_sep / df_sep)
        summary["ec50_comparison"] = {"test": "extra sum-of-squares F (shared vs separate EC50)",
                                      "F": rnd(F), "df": [df_diff, df_sep], "p": float(stats.f.sf(F, df_diff, df_sep))}
    summary["fits"] = rows
    return out, summary
