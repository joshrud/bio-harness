from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Pooled CRISPR (or shRNA) screen hit calling from raw guide read counts, MAGeCK-style: median-ratio "
    "normalisation, guide log2 fold changes between two conditions (e.g. final vs initial time point, drug vs "
    "vehicle), then robust rank aggregation (alpha-RRA) of each gene's guides with permutation p-values and FDR, "
    "separately for depletion (essential / sensitising genes) and enrichment (resistance genes). Also reports "
    "screen QC per sample: reads, zero-count guides and Gini index. Input: long table of guide, gene, sample, count "
    "plus a condition column (join a sample sheet)."
)
PARAMS = {
    "guide": "required: sgRNA id column",
    "gene": "required: gene column (controls such as NonTargeting are kept as genes)",
    "sample": "required: sample column",
    "count": "required: raw read count column",
    "group": "required: condition column (e.g. timepoint or treatment)",
    "case": "required: level of group to test (e.g. final, drug)",
    "control": "required: reference level (e.g. initial, vehicle, plasmid)",
    "min_count": "drop guides whose mean control count is below this (default 10)",
    "alpha": "RRA: only guides in the top alpha fraction count towards a gene's score (default 0.25)",
    "permutations": "null draws per guide number for RRA p-values (default 20000)",
}
REQUIRES = ["scipy"]


def _gini(x):
    x = np.sort(np.asarray(x, float))
    n = len(x)
    if n == 0 or x.sum() == 0:
        return None
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


def _rho(u_sorted, alpha):
    """alpha-RRA score: min over the guides in the top alpha of the beta order-statistic p-value."""
    m = len(u_sorted)
    k = int((u_sorted <= alpha).sum())
    if k == 0:
        return 1.0
    ks = np.arange(1, k + 1)
    return float(np.min(stats.beta.cdf(u_sorted[:k], ks, m - ks + 1)))


def _rra(lfc, genes, alpha, n_perm, rng):
    n = len(lfc)
    u = (stats.rankdata(lfc, method="average")) / n  # small u = most depleted
    out = {}
    by_gene = pd.Series(u).groupby(np.asarray(genes)).apply(lambda s: np.sort(s.to_numpy()))
    sizes = sorted({len(v) for v in by_gene})
    null = {}
    for m in sizes:
        draws = np.sort(rng.random((n_perm, m)), axis=1)
        null[m] = np.sort([_rho(d, alpha) for d in draws])
    for g, us in by_gene.items():
        r = _rho(us, alpha)
        nl = null[len(us)]
        out[g] = (r, (np.searchsorted(nl, r, side="right") + 1) / (len(nl) + 1))
    return out


def run(df, p, tables=None):
    summary = {"analysis": "crispr_screen", "method": "median-ratio normalisation, guide log2FC, alpha-RRA"}
    gd, gn, sm, ct, gr = (p.get(k) for k in ("guide", "gene", "sample", "count", "group"))
    require(df, gd, gn, sm, ct, gr)
    case, ctrl = p.get("case"), p.get("control")
    if case is None or ctrl is None:
        raise AnalysisError("Give case and control levels of the group column.")
    df = df.copy()
    df[ct] = numeric(df, ct, summary)
    df = drop_na(df, [gd, gn, sm, ct, gr], summary)
    df[gr] = df[gr].astype(str)
    if str(case) not in set(df[gr]) or str(ctrl) not in set(df[gr]):
        raise AnalysisError(f"case/control must be levels of {gr}: {sorted(set(df[gr]))}")
    mat = df.pivot_table(index=gd, columns=sm, values=ct, aggfunc="sum").fillna(0)
    gene_of = df.drop_duplicates(gd).set_index(gd)[gn].astype(str).reindex(mat.index)
    grp = df.drop_duplicates(sm).set_index(sm)[gr].reindex(mat.columns)
    qc = pd.DataFrame({"sample": mat.columns, "group": grp.to_numpy(), "reads": mat.sum().astype("int64").to_numpy(),
                       "zero_count_guides": (mat == 0).sum().astype(int).to_numpy(),
                       "gini": [rnd(_gini(mat[c]), 4) for c in mat.columns]})
    qc["zero_pct"] = (100 * qc["zero_count_guides"] / len(mat)).round(2)
    # median-ratio size factors over guides with no zero
    pos = mat[(mat > 0).all(axis=1)]
    if len(pos) < 50:
        raise AnalysisError("Too few guides with counts in every sample to normalise.")
    logg = np.log(pos).mean(axis=1)
    sf = np.exp((np.log(pos).sub(logg, axis=0)).median())
    norm = mat / sf
    qc["size_factor"] = sf.round(4).to_numpy()
    cs, cc = grp.index[grp == str(case)], grp.index[grp == str(ctrl)]
    mc, mt = norm[cc].mean(axis=1), norm[cs].mean(axis=1)
    keep = mc >= float(p.get("min_count", 10))
    dropped = int((~keep).sum())
    if dropped:
        summary.setdefault("notes", []).append(f"{dropped} guides with mean control count < {p.get('min_count', 10)} dropped")
    mc, mt, genes = mc[keep], mt[keep], gene_of[keep]
    lfc = np.log2((mt + 0.5) / (mc + 0.5))
    guides = pd.DataFrame({"guide": lfc.index, "gene": genes.to_numpy(), "control_mean": mc.round(2).to_numpy(),
                           "case_mean": mt.round(2).to_numpy(), "lfc": lfc.round(4).to_numpy()})
    rng = np.random.default_rng(0)
    alpha, nperm = float(p.get("alpha", 0.25)), int(p.get("permutations", 20000))
    neg = _rra(lfc.to_numpy(), genes.to_numpy(), alpha, nperm, rng)
    posr = _rra(-lfc.to_numpy(), genes.to_numpy(), alpha, nperm, rng)
    g = guides.groupby("gene").agg(guides=("guide", "size"), lfc=("lfc", "median")).reset_index()
    g["neg_score"] = g["gene"].map(lambda x: neg[x][0])
    g["neg_p"] = g["gene"].map(lambda x: neg[x][1])
    g["pos_score"] = g["gene"].map(lambda x: posr[x][0])
    g["pos_p"] = g["gene"].map(lambda x: posr[x][1])
    g["neg_fdr"], g["pos_fdr"] = bh(g["neg_p"].to_numpy()), bh(g["pos_p"].to_numpy())
    g = g.sort_values(["neg_score", "lfc"]).reset_index(drop=True)
    g["neg_rank"] = np.arange(1, len(g) + 1)
    g["pos_rank"] = g["pos_score"].rank(method="first").astype(int)
    g["direction"] = np.where(g["neg_fdr"] < 0.1, "depleted", np.where(g["pos_fdr"] < 0.1, "enriched", "ns"))
    g["minus_log10_fdr"] = -np.log10(np.clip(np.where(g["lfc"] < 0, g["neg_fdr"], g["pos_fdr"]), 1e-300, 1))
    floor = 1 / (nperm + 1)
    summary.update({
        "comparison": f"{case} vs {ctrl}", "samples": {"case": list(map(str, cs)), "control": list(map(str, cc))},
        "guides_tested": int(len(guides)), "genes_tested": int(len(g)),
        "depleted_fdr_0.1": int((g["neg_fdr"] < 0.1).sum()), "enriched_fdr_0.1": int((g["pos_fdr"] < 0.1).sum()),
        "top_depleted": g.head(15)[["gene", "lfc", "neg_fdr"]].round(4).to_dict("records"),
        "top_enriched": g.sort_values("pos_score").head(10)[["gene", "lfc", "pos_fdr"]].round(4).to_dict("records"),
        "qc": qc.to_dict("records"), "p_floor": rnd(floor, 6),
    })
    if (qc["gini"].dropna() > 0.2).any():
        summary.setdefault("warnings", []).append("Gini index > 0.2 in some samples: uneven library representation")
    summary.setdefault("notes", []).append(
        f"p-values come from {nperm} permutations, so the smallest possible p is ~{floor:.1e}; compare ranks, not "
        "p-values, among the top hits. This is a simplified MAGeCK RRA (no mean-variance model)")
    return {"main": g, "guides": guides, "qc": qc}, summary
