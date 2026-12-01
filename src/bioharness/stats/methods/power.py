from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Sample size or power for study planning (statsmodels): two-sample t-test, paired t-test, one-way ANOVA, two "
    "proportions, correlation, and log-rank (events needed, Schoenfeld). Give everything but the unknown (n or "
    "power). Effect sizes can come from pilot data: pass means and SD instead of Cohen's d. Needs no data query; "
    "use `SELECT 1` as the SQL."
)
PARAMS = {
    "test": "t2 (default) | paired_t | anova | proportions | correlation | logrank",
    "effect_size": "Cohen's d (t-tests), Cohen's f (anova), r (correlation)",
    "mean1 / mean2 / sd": "alternative to effect_size for t-tests",
    "p1 / p2": "proportions for the proportions test",
    "hazard_ratio": "for logrank (also give power; returns events needed)",
    "groups": "number of groups (anova)",
    "n": "sample size per group (leave out to solve for it)",
    "power": "target power, e.g. 0.8 (leave out to solve for it)",
    "alpha": "default 0.05",
    "ratio": "n2/n1 allocation ratio (default 1)",
}
REQUIRES = ["statsmodels"]


def run(df, p, tables=None):
    from statsmodels.stats import power as smp
    from statsmodels.stats.proportion import proportion_effectsize

    summary = {"analysis": "power"}
    test = p.get("test", "t2")
    alpha = float(p.get("alpha", 0.05))
    ratio = float(p.get("ratio", 1))
    n, pw = p.get("n"), p.get("power")
    if (n is None) == (pw is None) and test != "logrank":
        raise AnalysisError("Give exactly one of n (to get power) or power (to get n).")
    es = p.get("effect_size")
    if es is None and test in ("t2", "paired_t") and p.get("sd") is not None:
        es = abs(float(p["mean1"]) - float(p["mean2"])) / float(p["sd"])
        summary.setdefault("notes", []).append(f"Cohen's d = |mean1 - mean2| / sd = {es:.3g}")
    if test == "proportions":
        es = proportion_effectsize(float(p["p1"]), float(p["p2"]))
        summary.setdefault("notes", []).append(f"Cohen's h = {es:.3g}")
    if test == "correlation":
        r = float(es)
        es = np.arctanh(r)
    if test == "logrank":
        hr = float(p["hazard_ratio"])
        pw = float(pw or 0.8)
        za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(pw)
        pa = 1 / (1 + ratio)
        events = (za + zb) ** 2 / (pa * (1 - pa) * np.log(hr) ** 2)
        out = {"test": "log-rank (Schoenfeld)", "hazard_ratio": hr, "alpha": alpha, "power": pw,
               "events_needed": int(np.ceil(events))}
        summary["result"] = out
        return {"main": pd.DataFrame([out])}, summary
    if es is None:
        raise AnalysisError("Give effect_size (or mean1, mean2 and sd; or p1 and p2).")
    es = float(es)
    if test in ("t2", "proportions"):
        eng = smp.TTestIndPower() if test == "t2" else smp.NormalIndPower()
        kw = {"ratio": ratio}
    elif test == "paired_t":
        eng, kw = smp.TTestPower(), {}
    elif test == "anova":
        eng, kw = smp.FTestAnovaPower(), {"k_groups": int(p.get("groups", 3))}
    elif test == "correlation":
        eng, kw = smp.NormalIndPower(), {"ratio": 0}
    else:
        raise AnalysisError(f"Unknown test '{test}'")
    if test == "correlation":
        # Fisher z: n = ((za+zb)/z)^2 + 3
        za = stats.norm.ppf(1 - alpha / 2)
        if n is None:
            zb = stats.norm.ppf(float(pw))
            n_ = ((za + zb) / es) ** 2 + 3
            out = {"n": int(np.ceil(n_)), "power": float(pw)}
        else:
            out = {"n": int(n), "power": float(stats.norm.cdf(es * np.sqrt(float(n) - 3) - za))}
    elif n is None:
        n_ = eng.solve_power(effect_size=es, alpha=alpha, power=float(pw), **kw)
        out = {"n_per_group" if test != "paired_t" else "n_pairs": int(np.ceil(n_)), "power": float(pw)}
        if test == "anova":
            out = {"n_total": int(np.ceil(n_)), "n_per_group": int(np.ceil(n_ / kw["k_groups"])), "power": float(pw)}
    else:
        nn = float(n) * (kw["k_groups"] if test == "anova" else 1)
        out = {"n": int(n), "power": rnd(eng.power(effect_size=es, nobs1=nn, alpha=alpha, **kw) if test != "anova"
                                         else eng.power(effect_size=es, nobs=nn, alpha=alpha, k_groups=kw["k_groups"]), 4)}
    out = {"test": test, "effect_size": rnd(es, 4), "alpha": alpha, **out}
    if test in ("t2", "proportions") and ratio != 1:
        out["ratio_n2_n1"] = ratio
    summary["result"] = out
    # power curve for plotting
    curve = []
    if test in ("t2", "paired_t", "proportions"):
        for nn in range(3, 201):
            pv = eng.power(effect_size=es, nobs1=nn, alpha=alpha, **kw)
            curve.append({"n": nn, "power": pv})
    return {"main": pd.DataFrame([out]), "curve": pd.DataFrame(curve) if curve else None}, summary
