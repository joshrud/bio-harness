from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Time-to-event analysis (lifelines): Kaplan-Meier median survival with 95% CI and survival at chosen times per "
    "group, log-rank test, and a Cox proportional-hazards model (hazard ratios with CI, adjusted for covariates, "
    "with a proportional-hazards check). CDISC ADTTE data: pass censor='CNSR' instead of event."
)
PARAMS = {
    "time": "required: follow-up time column",
    "event": "event indicator column (1/True = event happened, 0 = censored); or give censor",
    "censor": "censoring indicator column (1 = censored), e.g. CNSR in ADTTE",
    "event_value": "optional: the value in `event` that means an event, e.g. 'Dead'",
    "group": "optional: column to compare (e.g. arm). The first level in group_order is the Cox reference",
    "group_order": "optional list of group levels",
    "covariates": "optional list of extra Cox covariates (numeric or categorical)",
    "strata": "optional: column for a stratified Cox model / stratified log-rank",
    "timepoints": "optional list of times for survival-rate estimates, e.g. [12, 24]",
}
REQUIRES = ["lifelines", "scipy"]


def run(df, p, tables=None):
    from lifelines import CoxPHFitter, KaplanMeierFitter
    from lifelines.statistics import logrank_test, multivariate_logrank_test, proportional_hazard_test
    from lifelines.utils import median_survival_times

    summary = {"analysis": "survival"}
    t, grp = p.get("time"), p.get("group")
    if not (p.get("event") or p.get("censor")):
        raise AnalysisError("Give `event` (1 = event) or `censor` (1 = censored).")
    covs = as_list(p.get("covariates"))
    strata = p.get("strata")
    require(df, t, p.get("event"), p.get("censor"), grp, *covs, strata)
    df = df.copy()
    df["_T"] = numeric(df, t, summary)
    ecol = p.get("event") or p.get("censor")
    n0 = len(df)
    df = df[df[ecol].notna()].copy()
    if len(df) < n0:
        summary.setdefault("warnings", []).append(f"dropped {n0 - len(df)} rows with missing {ecol}")
    if p.get("event"):
        df["_E"] = to_bool_event(df[ecol], p.get("event_value"))
    else:
        df["_E"] = 1 - to_bool_event(df[ecol])
    df = drop_na(df, ["_T", "_E", grp, *covs, strata], summary)
    if (df["_T"] < 0).any():
        raise AnalysisError("Negative follow-up times found; check the time column.")
    levels = ordered(df[grp], p.get("group_order")) if grp else ["all"]
    tps = [float(x) for x in as_list(p.get("timepoints"))]
    rows, curves = [], []
    for g in levels:
        sub = df if not grp else df[df[grp] == g]
        if sub.empty:
            continue
        km = KaplanMeierFitter().fit(sub["_T"], sub["_E"], label=str(g))
        med = km.median_survival_time_
        ci = median_survival_times(km.confidence_interval_)
        row = {"group": str(g), "n": int(len(sub)), "events": int(sub["_E"].sum()),
               "median": rnd(med) if np.isfinite(med) else None,
               "median_ci_low": rnd(ci.iloc[0, 0]) if np.isfinite(ci.iloc[0, 0]) else None,
               "median_ci_high": rnd(ci.iloc[0, 1]) if np.isfinite(ci.iloc[0, 1]) else None}
        for tp in tps:
            s = km.survival_function_at_times(tp).iloc[0]
            cil = km.confidence_interval_survival_function_
            idx = cil.index[cil.index <= tp]
            row[f"surv_at_{tp:g}"] = rnd(s, 4)
            if len(idx):
                row[f"surv_at_{tp:g}_ci_low"] = rnd(cil.loc[idx[-1]].iloc[0], 4)
                row[f"surv_at_{tp:g}_ci_high"] = rnd(cil.loc[idx[-1]].iloc[1], 4)
        rows.append(row)
        sf = km.survival_function_.join(km.confidence_interval_survival_function_)
        sf.columns = ["survival", "ci_low", "ci_high"]
        sf = sf.reset_index().rename(columns={"timeline": "time"})
        sf["at_risk"] = [int((sub["_T"] >= x).sum()) for x in sf["time"]]
        sf["group"] = str(g)
        curves.append(sf)
    out = {"main": pd.DataFrame(rows), "curve": pd.concat(curves, ignore_index=True)}
    if grp and len(levels) >= 2:
        if len(levels) == 2 and not strata:
            a, b = (df[df[grp] == lv] for lv in levels)
            lr = logrank_test(a["_T"], b["_T"], a["_E"], b["_E"])
        else:
            lr = multivariate_logrank_test(df["_T"], df[grp], df["_E"])
        summary["logrank"] = {"statistic": rnd(lr.test_statistic), "p": float(lr.p_value), "groups": [str(x) for x in levels]}
    if grp or covs:
        X = df[["_T", "_E"]].copy()
        if grp:
            for lv in levels[1:]:
                X[f"{grp}[{lv} vs {levels[0]}]"] = (df[grp] == lv).astype(int)
        for c in covs:
            if (pd.api.types.is_object_dtype(df[c]) or pd.api.types.is_string_dtype(df[c])) or str(df[c].dtype) == "category":
                lv = ordered(df[c])
                for v in lv[1:]:
                    X[f"{c}[{v} vs {lv[0]}]"] = (df[c] == v).astype(int)
            else:
                X[c] = pd.to_numeric(df[c], errors="coerce")
        if strata:
            X[strata] = df[strata]
        try:
            cph = CoxPHFitter().fit(X, "_T", "_E", strata=[strata] if strata else None)
            s = cph.summary
            cox = pd.DataFrame({
                "term": s.index.astype(str), "hazard_ratio": s["exp(coef)"].values,
                "hr_ci_low": s["exp(coef) lower 95%"].values, "hr_ci_high": s["exp(coef) upper 95%"].values,
                "coef": s["coef"].values, "se": s["se(coef)"].values, "p": s["p"].values,
            })
            try:
                ph = proportional_hazard_test(cph, X, time_transform="rank")
                cox["ph_test_p"] = ph.summary["p"].reindex(s.index).values
                if (cox["ph_test_p"] < 0.05).any():
                    summary.setdefault("warnings", []).append(
                        "proportional-hazards assumption looks violated for: "
                        + ", ".join(cox.loc[cox["ph_test_p"] < 0.05, "term"]))
            except Exception:
                pass
            out["cox"] = cox
            summary["cox"] = cox[["term", "hazard_ratio", "hr_ci_low", "hr_ci_high", "p"]].round(4).to_dict("records")
            summary["concordance"] = rnd(cph.concordance_index_, 3)
        except Exception as e:
            summary.setdefault("warnings", []).append(f"Cox model failed: {e}")
    summary["groups"] = rows
    return out, summary
