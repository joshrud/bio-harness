from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Correlation between numeric columns: Pearson (with 95% CI), Spearman or Kendall. Give x and y for one pair, or "
    "`columns` for every pair (a matrix, BH-adjusted). With `by`, correlates within each level (e.g. per gene)."
)
PARAMS = {
    "x": "numeric column (one-pair mode)",
    "y": "numeric column (one-pair mode)",
    "columns": "list of numeric columns (matrix mode; all pairs)",
    "method": "pearson (default) | spearman | kendall",
    "by": "optional: column to correlate within, e.g. gene",
}
REQUIRES = ["scipy"]


def _corr(x, y, method):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 3:
        return {"n": n, "r": None, "p": None}
    if method == "pearson":
        r, pv = stats.pearsonr(x, y)
        lo = hi = None
        if n > 3 and abs(r) < 1:
            z, se = np.arctanh(r), 1 / np.sqrt(n - 3)
            lo, hi = np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)
        return {"n": n, "r": rnd(r), "ci_low": rnd(lo), "ci_high": rnd(hi), "p": float(pv)}
    if method == "spearman":
        r, pv = stats.spearmanr(x, y)
    elif method == "kendall":
        r, pv = stats.kendalltau(x, y)
    else:
        raise AnalysisError(f"Unknown method {method}")
    return {"n": n, "r": rnd(r), "p": float(pv)}


def run(df, p, tables=None):
    summary = {"analysis": "correlation"}
    method = p.get("method", "pearson")
    cols = as_list(p.get("columns")) or [p.get("x"), p.get("y")]
    if len(cols) < 2 or not all(cols):
        raise AnalysisError("Give x and y, or a list of `columns`.")
    by = as_list(p.get("by"))
    require(df, *cols, *by)
    df = df.copy()
    for c in cols:
        df[c] = numeric(df, c, summary)
    groups = df.groupby(by, sort=True) if by else [((), df)]
    rows = []
    for key, sub in groups:
        key = key if isinstance(key, tuple) else (key,)
        tag = dict(zip(by, key))
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                rows.append({**tag, "x": cols[i], "y": cols[j], "method": method,
                             **_corr(sub[cols[i]], sub[cols[j]], method)})
    out = pd.DataFrame(rows)
    if len(out) > 1:
        out["p_adj_bh"] = bh(out["p"])
    summary["pairs"] = len(out)
    if len(out) == 1:
        summary["result"] = out.iloc[0].to_dict()
    return {"main": out}, summary
