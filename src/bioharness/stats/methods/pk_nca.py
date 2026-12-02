from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Non-compartmental pharmacokinetics per subject from concentration-time data: Cmax, Tmax, Clast, Tlast, "
    "AUC0-last (linear-up/log-down), AUC0-inf, % extrapolated, terminal rate constant lambda_z (best adjusted R² "
    "over the last >= 3 points after Cmax), half-life, and CL/F and Vz/F when dose is given. Also summarises each "
    "group with geometric means and CV%. Exploratory; not a validated NCA."
)
PARAMS = {
    "subject": "required: subject id column",
    "time": "required: nominal or actual time after dose",
    "conc": "required: concentration column (BLQ as 0 or NULL)",
    "dose": "optional: dose column (same for every row of a subject) for CL/F and Vz/F",
    "group": "optional: dose group / cohort column for the summary",
    "auc_method": "linear-up-log-down (default) | linear",
    "min_lambda_points": "minimum points for lambda_z (default 3)",
}
REQUIRES = ["numpy"]


def _auc(t, c, method):
    a = 0.0
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        if method != "linear" and c[i] < c[i - 1] and c[i] > 0 and c[i - 1] > 0:
            a += dt * (c[i - 1] - c[i]) / np.log(c[i - 1] / c[i])
        else:
            a += dt * (c[i] + c[i - 1]) / 2
    return a


def _lambda_z(t, c, imax, nmin):
    best = None
    pos = [(ti, ci) for ti, ci in zip(t[imax + 1:], c[imax + 1:]) if ci > 0]
    for k in range(nmin, len(pos) + 1):
        tt = np.array([x[0] for x in pos[-k:]])
        lc = np.log([x[1] for x in pos[-k:]])
        slope, icpt = np.polyfit(tt, lc, 1)
        pred = slope * tt + icpt
        ss_res, ss_tot = ((lc - pred) ** 2).sum(), ((lc - lc.mean()) ** 2).sum()
        r2 = 1 - ss_res / ss_tot if ss_tot else 0
        r2a = 1 - (1 - r2) * (k - 1) / (k - 2) if k > 2 else r2
        if slope < 0 and (best is None or r2a > best[1] + 1e-4):
            best = (-slope, r2a, k, tt[0])
    return best


def run(df, p, tables=None):
    summary = {"analysis": "pk_nca"}
    sj, t, c, d, g = p.get("subject"), p.get("time"), p.get("conc"), p.get("dose"), p.get("group")
    require(df, sj, t, c, d, g)
    df = df.copy()
    df[t] = numeric(df, t, summary)
    df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df = drop_na(df, [sj, t], summary)
    nmin = int(p.get("min_lambda_points", 3))
    method = p.get("auc_method", "linear-up-log-down")
    rows = []
    for subj, sub in df.groupby(sj, sort=True):
        sub = sub.groupby(t, as_index=False)[c].mean().sort_values(t)
        tt, cc = sub[t].to_numpy(float), sub[c].to_numpy(float)
        if len(tt) < 3 or cc.max() <= 0:
            summary.setdefault("warnings", []).append(f"{subj}: too few measurable points")
            continue
        imax = int(np.argmax(cc))
        nz = np.where(cc > 0)[0]
        ilast = int(nz[-1])
        auclast = _auc(tt[: ilast + 1], cc[: ilast + 1], method)
        row = {"subject": subj, "cmax": rnd(cc[imax]), "tmax": rnd(tt[imax]), "clast": rnd(cc[ilast]),
               "tlast": rnd(tt[ilast]), "auc_last": rnd(auclast), "n_points": int(len(tt))}
        lz = _lambda_z(tt[: ilast + 1], cc[: ilast + 1], imax, nmin)
        if lz:
            lam, r2a, k, tstart = lz
            aucinf = auclast + cc[ilast] / lam
            row.update({"lambda_z": rnd(lam), "half_life": rnd(np.log(2) / lam), "lambda_z_r2_adj": rnd(r2a, 4),
                        "lambda_z_points": k, "lambda_z_start": rnd(tstart), "auc_inf": rnd(aucinf),
                        "auc_pct_extrap": rnd(100 * (aucinf - auclast) / aucinf, 4)})
            if row["auc_pct_extrap"] > 20:
                row["flag"] = "AUC extrapolation > 20%"
            if r2a < 0.8:
                row["flag"] = (row.get("flag", "") + "; " if row.get("flag") else "") + "lambda_z adj R2 < 0.8"
            if d:
                dose = float(pd.to_numeric(df.loc[df[sj] == subj, d], errors="coerce").dropna().iloc[0])
                row.update({"dose": dose, "cl_f": rnd(dose / aucinf), "vz_f": rnd(dose / (lam * aucinf))})
        if g:
            row[g] = df.loc[df[sj] == subj, g].iloc[0]
        rows.append(row)
    out = pd.DataFrame(rows)
    res = {"main": out}
    if g and len(out):
        summ = []
        for lv, sub in out.groupby(g):
            for par in ["cmax", "auc_last", "auc_inf", "half_life", "tmax"]:
                if par not in sub:
                    continue
                x = pd.to_numeric(sub[par], errors="coerce").dropna()
                if x.empty:
                    continue
                gm = float(np.exp(np.log(x[x > 0]).mean())) if (x > 0).any() else None
                gcv = float(100 * np.sqrt(np.exp(np.log(x[x > 0]).var(ddof=1)) - 1)) if (x > 0).sum() > 1 else None
                summ.append({g: lv, "parameter": par, "n": len(x), "mean": rnd(x.mean()), "sd": rnd(x.std(ddof=1)),
                             "median": rnd(x.median()), "geo_mean": rnd(gm), "geo_cv_pct": rnd(gcv, 4)})
        res["summary"] = pd.DataFrame(summ)
        if d and "auc_inf" in out:
            ok = out.dropna(subset=["dose", "auc_inf"])
            if ok["dose"].nunique() >= 2:
                sl = stats.linregress(np.log(ok["dose"]), np.log(ok["auc_inf"]))
                lo, hi = sl.slope - 1.96 * sl.stderr, sl.slope + 1.96 * sl.stderr
                summary["dose_proportionality"] = {"power_model_slope": rnd(sl.slope, 4), "ci": [rnd(lo, 4), rnd(hi, 4)],
                                                   "note": "slope ~1 suggests dose-proportional AUC"}
    summary["subjects"] = int(len(out))
    return res, summary
