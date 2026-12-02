from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Microbiome / ecology diversity from a long count table (sample, taxon, count): alpha diversity per sample "
    "(observed, Shannon, Simpson, Chao1, depth) with a Kruskal-Wallis test across groups, beta diversity "
    "(Bray-Curtis or Jaccard) with PCoA coordinates and PERMANOVA. Optional rarefying to an even depth. Also works "
    "for TCR/BCR clonotype repertoires and any community-count data."
)
PARAMS = {
    "sample": "required: sample id column",
    "taxon": "required: taxon / OTU / ASV / clonotype column",
    "count": "required: count (or relative abundance) column",
    "group": "optional: column for group tests (joined sample metadata)",
    "metric": "bray (default) | jaccard",
    "rarefy": "optional: depth to rarefy to (samples below it are dropped), seeded",
    "permutations": "PERMANOVA permutations (default 999)",
}
REQUIRES = ["scipy"]


def _alpha(c):
    c = c[c > 0]
    n = c.sum()
    pr = c / n if n else c
    f1, f2 = (c == 1).sum(), (c == 2).sum()
    chao = len(c) + (f1 * (f1 - 1) / (2 * (f2 + 1)))
    return {"depth": rnd(n), "observed": int(len(c)), "shannon": rnd(-(pr * np.log(pr)).sum(), 5),
            "simpson": rnd(1 - (pr ** 2).sum(), 5), "chao1": rnd(chao, 5),
            "pielou_evenness": rnd(-(pr * np.log(pr)).sum() / np.log(len(c)), 5) if len(c) > 1 else None}


def _pcoa(D, k=3):
    n = D.shape[0]
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ (D ** 2) @ J
    w, v = np.linalg.eigh(B)
    idx = np.argsort(w)[::-1]
    w, v = w[idx], v[:, idx]
    pos = w > 1e-10
    coords = v[:, :k] * np.sqrt(np.clip(w[:k], 0, None))
    expl = w[:k] / w[pos].sum() if pos.any() else np.zeros(k)
    return coords, expl


def _permanova(D, groups, perms, rng):
    n = len(groups)
    labs = np.asarray(groups)
    uniq = np.unique(labs)
    a = len(uniq)
    D2 = D ** 2

    def fstat(lb):
        sst = D2[np.triu_indices(n, 1)].sum() / n
        ssw = 0.0
        for u in uniq:
            idx = np.where(lb == u)[0]
            if len(idx) > 1:
                sub = D2[np.ix_(idx, idx)]
                ssw += sub[np.triu_indices(len(idx), 1)].sum() / len(idx)
        ssa = sst - ssw
        return (ssa / (a - 1)) / (ssw / (n - a)), ssa / sst

    F, r2 = fstat(labs)
    cnt = sum(fstat(rng.permutation(labs))[0] >= F for _ in range(perms))
    return F, r2, (cnt + 1) / (perms + 1)


def run(df, p, tables=None):
    from scipy.spatial.distance import pdist, squareform

    summary = {"analysis": "diversity"}
    s, t, c, g = p.get("sample"), p.get("taxon"), p.get("count"), p.get("group")
    require(df, s, t, c, g)
    df = df.copy()
    df[c] = numeric(df, c, summary)
    df = drop_na(df, [s, t, c], summary)
    mat = df.pivot_table(index=s, columns=t, values=c, aggfunc="sum", fill_value=0)
    rng = np.random.default_rng(0)
    depth = p.get("rarefy")
    if depth:
        depth = int(depth)
        if not np.allclose(mat.to_numpy(), np.round(mat.to_numpy())):
            raise AnalysisError("rarefy needs integer counts")
        keep = mat.sum(axis=1) >= depth
        if (~keep).any():
            summary.setdefault("warnings", []).append(f"{int((~keep).sum())} samples below depth {depth} dropped: {list(mat.index[~keep])[:10]}")
        mat = mat[keep]
        rows = []
        for _, r in mat.iterrows():
            pool = np.repeat(np.arange(len(r)), r.to_numpy().astype(int))
            pick = rng.choice(pool, depth, replace=False)
            rows.append(np.bincount(pick, minlength=len(r)))
        mat = pd.DataFrame(rows, index=mat.index, columns=mat.columns)
    meta = df.drop_duplicates(s).set_index(s)
    alpha = pd.DataFrame([{s: idx, **_alpha(r.to_numpy(float))} for idx, r in mat.iterrows()])
    if g:
        alpha[g] = alpha[s].map(meta[g])
    res = {"main": alpha}
    rel = mat.div(mat.sum(axis=1), axis=0).fillna(0)
    metric = p.get("metric", "bray")
    if metric == "bray":
        D = squareform(pdist(rel.to_numpy(), "braycurtis"))
    elif metric == "jaccard":
        D = squareform(pdist(rel.to_numpy() > 0, "jaccard"))
    else:
        raise AnalysisError(f"Unknown metric {metric}")
    D = np.nan_to_num(D)
    coords, expl = _pcoa(D)
    pc = pd.DataFrame(coords, columns=[f"PCo{i + 1}" for i in range(coords.shape[1])])
    pc.insert(0, s, mat.index)
    if g:
        pc[g] = pc[s].map(meta[g])
    res["pcoa"] = pc
    summary["pcoa_variance_explained"] = [rnd(x, 4) for x in expl]
    summary["samples"] = int(len(mat))
    summary["taxa"] = int(mat.shape[1])
    if g:
        labs = mat.index.map(meta[g]).to_numpy()
        tests = []
        for m in ["observed", "shannon", "simpson", "chao1"]:
            grp = [alpha.loc[alpha[g] == lv, m].dropna().to_numpy(float) for lv in ordered(alpha[g])]
            grp = [x for x in grp if len(x)]
            if len(grp) >= 2:
                r = stats.kruskal(*grp)
                tests.append({"metric": m, "test": "Kruskal-Wallis", "statistic": rnd(r.statistic), "p": float(r.pvalue)})
        res["alpha_tests"] = pd.DataFrame(tests)
        if len(set(labs)) >= 2:
            F, r2, pv = _permanova(D, labs, int(p.get("permutations", 999)), rng)
            summary["permanova"] = {"metric": metric, "pseudo_F": rnd(F), "R2": rnd(r2, 4), "p": pv,
                                    "permutations": int(p.get("permutations", 999))}
            res["permanova"] = pd.DataFrame([summary["permanova"]])
            summary.setdefault("notes", []).append(
                "PERMANOVA is sensitive to differences in spread as well as location; check the PCoA for dispersion differences")
        summary["alpha_tests"] = tests
    return res, summary
