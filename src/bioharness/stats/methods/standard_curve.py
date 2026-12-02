from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Standard curve for ELISA, MSD, BCA, Bradford, AlphaLISA or qPCR absolute quantification: fit the standards "
    "(linear, log-log linear, 4PL or 5PL), back-calculate every unknown, multiply by dilution, average replicates "
    "with %CV, and flag results outside the standard range. Also reports % recovery of each standard."
)
PARAMS = {
    "signal": "required: measured signal column (OD, RLU, Ct ...)",
    "concentration": "required: known concentration column; NULL/empty for unknown samples",
    "sample": "optional: sample id column used to average replicate wells of unknowns",
    "is_standard": "optional: boolean/text column marking standards (default: rows with a concentration)",
    "dilution": "optional: dilution-factor column applied to back-calculated unknowns",
    "blank": "optional: signal to subtract, or 'auto' to subtract the mean signal of concentration-0 standards",
    "model": "4pl (default) | 5pl | linear | loglog",
    "plate": "optional: fit one curve per plate column",
}
REQUIRES = ["scipy"]


def _4pl(x, a, d, c, b):
    return d + (a - d) / (1 + (np.clip(x, 1e-12, None) / c) ** b)


def _5pl(x, a, d, c, b, g):
    return d + (a - d) / (1 + (np.clip(x, 1e-12, None) / c) ** b) ** g


def _fit(x, y, model):
    from scipy.optimize import brentq, curve_fit

    if model == "linear":
        k, m = np.polyfit(x, y, 1)
        return (lambda v: k * v + m), (lambda s: (s - m) / k), {"slope": k, "intercept": m}
    if model == "loglog":
        ok = (x > 0) & (y > 0)
        k, m = np.polyfit(np.log10(x[ok]), np.log10(y[ok]), 1)
        return (lambda v: 10 ** (k * np.log10(v) + m)), (lambda s: 10 ** ((np.log10(s) - m) / k)), {"slope": k, "intercept": m}
    pos = x > 0
    c0 = np.median(x[pos]) if pos.any() else 1.0
    a0, d0 = y[np.argmin(x)], y[np.argmax(x)]
    if model == "4pl":
        f, p0 = _4pl, [a0, d0, c0, 1.0]
    elif model == "5pl":
        f, p0 = _5pl, [a0, d0, c0, 1.0, 1.0]
    else:
        raise AnalysisError(f"Unknown model '{model}'")
    popt, _ = curve_fit(f, x, y, p0=p0, maxfev=50000)
    lo, hi = (x[pos].min() / 100 if pos.any() else 1e-9), x.max() * 100

    def inv(s):
        try:
            return brentq(lambda v: f(v, *popt) - s, lo, hi)
        except ValueError:
            return np.nan

    names = ["a_zero_dose", "d_infinite_dose", "c_inflection", "b_slope", "g_asymmetry"]
    return (lambda v: f(v, *popt)), np.vectorize(inv), dict(zip(names, popt))


def _one(sub, p, summary, tag):
    sig, conc = p["signal"], p["concentration"]
    std_mask = sub[p["is_standard"]].astype(str).str.lower().isin(["true", "1", "yes", "std", "standard"]) \
        if p.get("is_standard") else sub[conc].notna()
    std, unk = sub[std_mask].copy(), sub[~std_mask].copy()
    blank = p.get("blank")
    if blank == "auto":
        z = std.loc[std[conc] == 0, sig]
        blank = float(z.mean()) if len(z) else 0.0
        summary.setdefault("notes", []).append(f"{tag or 'all'}: blank = mean of 0-concentration standards = {blank:.4g}")
    blank = float(blank or 0)
    std["_s"] = std[sig] - blank
    unk["_s"] = unk[sig] - blank
    model = p.get("model", "4pl")
    fit_std = std if model in ("4pl", "5pl", "linear") else std[std[conc] > 0]
    if fit_std[conc].nunique() < (4 if model in ("4pl", "5pl") else 2):
        raise AnalysisError(f"{tag or 'all'}: too few distinct standard concentrations for a {model} fit")
    fwd, inv, params = _fit(fit_std[conc].to_numpy(float), fit_std["_s"].to_numpy(float), model)
    pred = fwd(fit_std[conc].to_numpy(float))
    y = fit_std["_s"].to_numpy(float)
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    std["back_calculated"] = inv(std["_s"].to_numpy(float))
    std["recovery_pct"] = 100 * std["back_calculated"] / std[conc].where(std[conc] != 0)
    lo_c = std.loc[std[conc] > 0, conc].min()
    hi_c = std[conc].max()
    unk["conc_in_well"] = inv(unk["_s"].to_numpy(float)) if len(unk) else []
    dil = pd.to_numeric(unk[p["dilution"]], errors="coerce").fillna(1.0) if p.get("dilution") else 1.0
    unk["concentration_calc"] = unk["conc_in_well"] * dil
    unk["range_flag"] = np.where(unk["conc_in_well"].isna(), "outside curve (no solution)",
                                 np.where(unk["conc_in_well"] < lo_c, "below lowest standard",
                                          np.where(unk["conc_in_well"] > hi_c, "above highest standard", "in range")))
    fitinfo = {**(tag or {}), "model": model, "r_squared": rnd(r2, 5), "blank": rnd(blank),
               "lowest_standard": rnd(lo_c), "highest_standard": rnd(hi_c), **{k: rnd(v) for k, v in params.items()}}
    return std, unk, fitinfo


def run(df, p, tables=None):
    summary = {"analysis": "standard_curve"}
    require(df, p.get("signal"), p.get("concentration"), p.get("sample"), p.get("dilution"),
            p.get("is_standard"), p.get("plate"))
    df = df.copy()
    df[p["signal"]] = numeric(df, p["signal"], summary)
    df[p["concentration"]] = pd.to_numeric(df[p["concentration"]], errors="coerce")
    df = drop_na(df, [p["signal"]], summary)
    plate = p.get("plate")
    groups = df.groupby(plate, sort=True) if plate else [(None, df)]
    stds, unks, fits = [], [], []
    for key, sub in groups:
        tag = {plate: key} if plate else {}
        s, u, f = _one(sub, p, summary, tag)
        stds.append(s.drop(columns=["_s"]))
        unks.append(u.drop(columns=["_s"]))
        fits.append(f)
    unk = pd.concat(unks, ignore_index=True)
    res = {"main": unk, "standards": pd.concat(stds, ignore_index=True), "fit": pd.DataFrame(fits)}
    sid = p.get("sample")
    if sid and len(unk):
        keys = [k for k in [plate, sid] if k]
        agg = unk.groupby(keys).agg(n_wells=("concentration_calc", "size"),
                                    mean_concentration=("concentration_calc", "mean"),
                                    sd=("concentration_calc", "std"),
                                    any_out_of_range=("range_flag", lambda s: bool((s != "in range").any()))).reset_index()
        agg["cv_pct"] = 100 * agg["sd"] / agg["mean_concentration"]
        res["samples"] = agg
        hi_cv = int((agg["cv_pct"] > 20).sum())
        if hi_cv:
            summary.setdefault("warnings", []).append(f"{hi_cv} samples have replicate CV > 20%")
        res["main"], res["wells"] = agg, unk
    summary["fit"] = fits
    summary["unknowns_out_of_range"] = int((unk["range_flag"] != "in range").sum()) if len(unk) else 0
    return res, summary
