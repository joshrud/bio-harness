from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Agreement between two measurement methods on the same samples (assay comparison, method transfer, "
    "inter-rater): Bland-Altman bias and 95% limits of agreement with CIs, proportional-bias check, Lin's "
    "concordance correlation coefficient and Pearson r. Returns per-sample mean and difference for plotting."
)
PARAMS = {
    "method1": "required: column with measurements from method 1",
    "method2": "required: column with measurements from method 2",
    "id": "optional: sample id column carried into the per-sample table",
    "log": "true to compare on the log scale (ratio limits), useful when error grows with the level",
}
REQUIRES = ["scipy"]


def run(df, p, tables=None):
    summary = {"analysis": "agreement"}
    a, b = p.get("method1"), p.get("method2")
    require(df, a, b, p.get("id"))
    df = df.copy()
    df[a], df[b] = numeric(df, a, summary), numeric(df, b, summary)
    df = drop_na(df, [a, b], summary)
    x, y = df[a].to_numpy(float), df[b].to_numpy(float)
    if p.get("log"):
        if (x <= 0).any() or (y <= 0).any():
            raise AnalysisError("log=true needs positive values")
        x, y = np.log(x), np.log(y)
    n = len(x)
    if n < 3:
        raise AnalysisError("Need at least 3 paired measurements.")
    d, m = x - y, (x + y) / 2
    bias, sd = d.mean(), d.std(ddof=1)
    tc = stats.t.ppf(0.975, n - 1)
    se_b, se_l = sd / np.sqrt(n), sd * np.sqrt(3 / n)
    lo, hi = bias - 1.96 * sd, bias + 1.96 * sd
    sxy = np.cov(x, y, ddof=1)[0, 1]
    ccc = 2 * sxy / (x.var(ddof=1) + y.var(ddof=1) + (x.mean() - y.mean()) ** 2)
    slope = stats.linregress(m, d)
    r = stats.pearsonr(x, y)
    res = {"n": n, "bias": bias, "bias_ci_low": bias - tc * se_b, "bias_ci_high": bias + tc * se_b, "sd_diff": sd,
           "loa_low": lo, "loa_low_ci": [lo - tc * se_l, lo + tc * se_l], "loa_high": hi,
           "loa_high_ci": [hi - tc * se_l, hi + tc * se_l], "lins_ccc": ccc, "pearson_r": r.statistic,
           "proportional_bias_slope": slope.slope, "proportional_bias_p": slope.pvalue,
           "scale": "log (exp(bias) is the ratio method1/method2)" if p.get("log") else "original units"}
    if p.get("log"):
        res.update(ratio=np.exp(bias), ratio_loa_low=np.exp(lo), ratio_loa_high=np.exp(hi))
    res = {k: ([rnd(v) for v in val] if isinstance(val, list) else rnd(val) if isinstance(val, (float, np.floating)) else val)
           for k, val in res.items()}
    if res["proportional_bias_p"] is not None and res["proportional_bias_p"] < 0.05:
        summary.setdefault("warnings", []).append("difference changes with the level (proportional bias); consider log=true")
    per = pd.DataFrame({"mean": m, "difference": d, "method1": df[a].values, "method2": df[b].values})
    if p.get("id"):
        per.insert(0, p["id"], df[p["id"]].values)
    main = pd.DataFrame([{k: (str(v) if isinstance(v, list) else v) for k, v in res.items()}])
    summary["result"] = res
    return {"main": main, "points": per}, summary
