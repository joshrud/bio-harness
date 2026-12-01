from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Assay quality per plate from control wells: Z' (Z-prime), signal/background, signal/noise and %CV of positive "
    "and negative controls. Optionally normalises every well to percent of control (0% = negative, 100% = positive) "
    "and computes a robust Z-score per well for hit calling."
)
PARAMS = {
    "value": "required: signal column",
    "well_type": "required: column saying what each well is",
    "positive": "label of positive-control wells in well_type (e.g. 'pos')",
    "negative": "label of negative-control wells (e.g. 'neg' or 'DMSO')",
    "plate": "optional: plate id column (QC per plate)",
    "normalize": "true to add percent_activity and robust_z for every well",
}
REQUIRES = ["scipy"]


def _qc(sub, p):
    v = p["value"]
    pos = sub.loc[sub[p["well_type"]].astype(str) == str(p["positive"]), v].astype(float)
    neg = sub.loc[sub[p["well_type"]].astype(str) == str(p["negative"]), v].astype(float)
    out = {"n_pos": len(pos), "n_neg": len(neg)}
    if len(pos) < 2 or len(neg) < 2:
        out["note"] = "need >= 2 positive and 2 negative control wells"
        return out, pos, neg
    mp, mn, sp, sn = pos.mean(), neg.mean(), pos.std(ddof=1), neg.std(ddof=1)
    z = 1 - 3 * (sp + sn) / abs(mp - mn) if mp != mn else np.nan
    out.update({"mean_pos": rnd(mp), "mean_neg": rnd(mn), "sd_pos": rnd(sp), "sd_neg": rnd(sn),
                "cv_pos_pct": rnd(100 * sp / mp if mp else np.nan, 4), "cv_neg_pct": rnd(100 * sn / mn if mn else np.nan, 4),
                "z_prime": rnd(z, 4), "signal_to_background": rnd(mp / mn if mn else np.nan, 4),
                "signal_to_noise": rnd((mp - mn) / sn if sn else np.nan, 4),
                "quality": "excellent" if z >= 0.5 else ("marginal" if z > 0 else "unusable")})
    return out, pos, neg


def run(df, p, tables=None):
    summary = {"analysis": "plate_qc"}
    require(df, p.get("value"), p.get("well_type"), p.get("plate"))
    if p.get("positive") is None or p.get("negative") is None:
        labels = sorted(df[p["well_type"]].dropna().astype(str).unique())[:30]
        raise AnalysisError(f"Say which well_type labels are the controls (positive, negative). Labels: {labels}")
    df = df.copy()
    df[p["value"]] = numeric(df, p["value"], summary)
    df = drop_na(df, [p["value"]], summary)
    plate = p.get("plate")
    rows, normed = [], []
    for key, sub in (df.groupby(plate, sort=True) if plate else [("all", df)]):
        q, pos, neg = _qc(sub, p)
        rows.append({"plate": str(key), **q})
        if p.get("normalize") and len(pos) and len(neg):
            s = sub.copy()
            s["percent_activity"] = 100 * (s[p["value"]] - neg.mean()) / (pos.mean() - neg.mean())
            samp = s[p["value"]]
            mad = stats.median_abs_deviation(samp, scale="normal")
            s["robust_z"] = (samp - samp.median()) / mad if mad else np.nan
            normed.append(s)
    out = pd.DataFrame(rows)
    summary["plates"] = rows
    bad = [r["plate"] for r in rows if r.get("z_prime") is not None and r["z_prime"] < 0.5]
    if bad:
        summary.setdefault("warnings", []).append(f"Z' below 0.5 on plates {bad[:20]}")
    res = {"main": out}
    if normed:
        res["wells"] = pd.concat(normed, ignore_index=True)
    return res, summary
