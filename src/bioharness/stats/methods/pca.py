from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Principal component analysis of samples. Long input (feature, sample, value) for omics, or `columns` (a list "
    "of numeric columns, one row per sample) for clinical/lab panels. Options: log2, scaling, keep the top-N most "
    "variable features. Returns sample scores (with other per-sample columns carried along for colouring), "
    "variance explained and top loadings."
)
PARAMS = {
    "feature / sample / value": "long-format input",
    "columns": "wide-format input: list of numeric columns (one row per sample); give `id` too",
    "id": "wide-format sample id column",
    "log2": "log2(x+1) first (default false)",
    "scale": "standardise each feature to unit variance (default true)",
    "top_n": "keep the N most variable features (default all; 500 is typical for RNA-seq)",
    "n_components": "default 5",
}
REQUIRES = ["numpy"]


def run(df, p, tables=None):
    summary = {"analysis": "pca"}
    if p.get("columns"):
        cols = as_list(p["columns"])
        sid = p.get("id")
        require(df, sid, *cols)
        X = df[cols].apply(pd.to_numeric, errors="coerce")
        ids = df[sid].astype(str) if sid else pd.Series(range(len(df))).astype(str)
        X.index = ids
        carry = df.drop(columns=cols).set_index(ids)
    else:
        f, s, v = p.get("feature"), p.get("sample"), p.get("value")
        require(df, f, s, v)
        df = df.copy()
        df[v] = numeric(df, v, summary)
        X = df.pivot_table(index=s, columns=f, values=v, aggfunc="mean")
        X.index = X.index.astype(str)
        others = [c for c in df.columns if c not in (f, v)]
        per = df[others].drop_duplicates(s)
        const = [c for c in others if c != s and df.groupby(s)[c].nunique(dropna=False).max() == 1]
        carry = per[[s] + const].assign(**{s: per[s].astype(str)}).set_index(s)
    na = int(X.isna().any(axis=0).sum())
    if na:
        X = X.dropna(axis=1)
        summary.setdefault("warnings", []).append(f"{na} features with missing values left out")
    if p.get("log2"):
        X = np.log2(X.clip(lower=0) + 1)
    var = X.var(axis=0)
    X = X.loc[:, var > 0]
    if p.get("top_n"):
        X = X[X.var(axis=0).sort_values(ascending=False).index[: int(p["top_n"])]]
    if X.shape[0] < 3 or X.shape[1] < 2:
        raise AnalysisError(f"Need >= 3 samples and >= 2 features; have {X.shape}")
    Z = X - X.mean()
    if p.get("scale", True):
        Z = Z / X.std(ddof=1)
    U, S, Vt = np.linalg.svd(Z.to_numpy(float), full_matrices=False)
    k = min(int(p.get("n_components", 5)), len(S))
    ev = S ** 2 / (S ** 2).sum()
    scores = pd.DataFrame(U[:, :k] * S[:k], columns=[f"PC{i + 1}" for i in range(k)], index=X.index)
    scores = scores.join(carry, how="left").reset_index().rename(columns={"index": "sample"})
    load = pd.DataFrame(Vt[:k].T, index=X.columns, columns=[f"PC{i + 1}" for i in range(k)])
    top = []
    for c in load.columns[:3]:
        for feat in load[c].abs().sort_values(ascending=False).index[:20]:
            top.append({"component": c, "feature": feat, "loading": load.loc[feat, c]})
    summary.update({"samples": int(X.shape[0]), "features_used": int(X.shape[1]),
                    "variance_explained": {f"PC{i + 1}": rnd(ev[i], 4) for i in range(k)}})
    return {"main": scores, "variance": pd.DataFrame({"component": [f"PC{i + 1}" for i in range(len(ev))],
                                                      "variance_explained": ev}),
            "loadings": pd.DataFrame(top)}, summary
