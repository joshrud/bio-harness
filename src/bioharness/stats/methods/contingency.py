from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Association between two categorical columns (e.g. response by arm, mutation A vs mutation B, adverse event "
    "by treatment): counts and row percentages, chi-square or Fisher's exact test (chosen automatically when "
    "expected counts are small), and for 2x2 tables the odds ratio and risk difference with 95% CIs. Works on one "
    "row per subject, or on pre-counted data with `count`. With `by`, tests within each level (e.g. per AE term)."
)
PARAMS = {
    "row": "required: categorical column (e.g. treatment arm)",
    "col": "required: categorical outcome column (e.g. responder yes/no)",
    "count": "optional: column with counts if the data are already aggregated",
    "test": "auto (default) | chisq | fisher",
    "by": "optional: run separately within each level (e.g. per adverse-event term), BH-adjusted",
    "row_order / col_order": "optional lists; for 2x2 the first row/col are 'exposed'/'event'",
}
REQUIRES = ["scipy"]


def _test(tab, test, summary):
    obs = tab.to_numpy(float)
    res = {}
    if obs.shape[0] < 2 or obs.shape[1] < 2:
        return {"test": "none", "p": None, "note": "need at least 2 rows and 2 columns"}
    chi = stats.chi2_contingency(obs, correction=False)
    small = (chi.expected_freq < 5).any()
    if test == "auto":
        test = "fisher" if (small and obs.shape == (2, 2)) else "chisq"
        if small and obs.shape != (2, 2):
            summary.setdefault("warnings", []).append("expected counts < 5 in a table larger than 2x2: chi-square p is approximate")
    if test == "fisher":
        if obs.shape != (2, 2):
            r = stats.chi2_contingency(obs)
            res.update(test="chi-square (Fisher needs 2x2)", statistic=rnd(r.statistic), p=float(r.pvalue))
        else:
            r = stats.fisher_exact(obs)
            res.update(test="Fisher exact", p=float(r.pvalue))
    else:
        res.update(test="chi-square", statistic=rnd(chi.statistic), dof=int(chi.dof), p=float(chi.pvalue))
    if obs.shape == (2, 2):
        a, b, c, d = obs.ravel()
        if min(a, b, c, d) == 0:
            a, b, c, d = a + .5, b + .5, c + .5, d + .5
            res["note"] = "0.5 added to each cell for the odds ratio (a zero cell)"
        or_ = (a * d) / (b * c)
        se = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
        res.update(odds_ratio=rnd(or_), or_ci_low=rnd(np.exp(np.log(or_) - 1.96 * se)),
                   or_ci_high=rnd(np.exp(np.log(or_) + 1.96 * se)))
        a, b, c, d = obs.ravel()
        p1, p2 = a / (a + b), c / (c + d)
        se_rd = np.sqrt(p1 * (1 - p1) / (a + b) + p2 * (1 - p2) / (c + d))
        res.update(risk_row1=rnd(p1), risk_row2=rnd(p2), risk_difference=rnd(p1 - p2),
                   rd_ci_low=rnd(p1 - p2 - 1.96 * se_rd), rd_ci_high=rnd(p1 - p2 + 1.96 * se_rd))
    return res


def _table(sub, p):
    r, c, cnt = p["row"], p["col"], p.get("count")
    if cnt:
        tab = sub.pivot_table(index=r, columns=c, values=cnt, aggfunc="sum", fill_value=0)
    else:
        tab = pd.crosstab(sub[r], sub[c])
    rows = ordered(tab.index, p.get("row_order"))
    cols = ordered(tab.columns, p.get("col_order"))
    return tab.reindex(index=rows, columns=cols, fill_value=0)


def run(df, p, tables=None):
    summary = {"analysis": "contingency"}
    by = as_list(p.get("by"))
    require(df, p.get("row"), p.get("col"), p.get("count"), *by)
    df = drop_na(df, [p["row"], p["col"], *by], summary)
    test = p.get("test", "auto")
    groups = df.groupby(by, sort=True) if by else [((), df)]
    rows, cells = [], []
    for key, sub in groups:
        key = key if isinstance(key, tuple) else (key,)
        tag = dict(zip(by, key))
        tab = _table(sub, p)
        rows.append({**tag, "rows": len(tab.index), "cols": len(tab.columns), "n": int(tab.to_numpy().sum()),
                     **_test(tab, test, summary)})
        pct = tab.div(tab.sum(axis=1), axis=0) * 100
        for ri in tab.index:
            for ci in tab.columns:
                cells.append({**tag, p["row"]: ri, p["col"]: ci, "count": int(tab.loc[ri, ci]),
                              "row_percent": rnd(pct.loc[ri, ci], 4)})
        if not by:
            summary["table"] = {str(k): {str(kk): int(vv) for kk, vv in v.items()} for k, v in tab.to_dict("index").items()}
    out = pd.DataFrame(rows)
    if len(out) > 1:
        out["p_adj_bh"] = bh(out["p"])
    if len(out) == 1:
        summary["result"] = out.iloc[0].to_dict()
    return {"main": out, "counts": pd.DataFrame(cells)}, summary
