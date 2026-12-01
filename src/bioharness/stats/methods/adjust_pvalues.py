from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Multiple-testing correction for a column of p-values (e.g. many genes, many endpoints, many subgroups): "
    "Benjamini-Hochberg FDR (default), Benjamini-Yekutieli, Holm or Bonferroni. Returns the input with p_adj added, "
    "optionally within groups (`by`)."
)
PARAMS = {
    "p": "required: p-value column",
    "method": "bh (default) | by | holm | bonferroni",
    "by": "optional: correct separately within each level of this column",
}
REQUIRES = ["statsmodels"]


def run(df, p, tables=None):
    from statsmodels.stats.multitest import multipletests

    summary = {"analysis": "adjust_pvalues"}
    col = p.get("p")
    require(df, col, p.get("by"))
    df = df.copy()
    df[col] = numeric(df, col, summary)
    m = {"bh": "fdr_bh", "by": "fdr_by", "holm": "holm", "bonferroni": "bonferroni"}.get(p.get("method", "bh"))
    if m is None:
        raise AnalysisError("method must be bh, by, holm or bonferroni")

    def adj(s):
        out = pd.Series(np.nan, index=s.index)
        ok = s.notna()
        if ok.any():
            out[ok] = multipletests(s[ok], method=m)[1]
        return out

    df["p_adj"] = df.groupby(p["by"])[col].transform(adj) if p.get("by") else adj(df[col])
    summary.update({"method": m, "tests": int(df[col].notna().sum()), "p_adj_below_0.05": int((df["p_adj"] < 0.05).sum())})
    return {"main": df}, summary
