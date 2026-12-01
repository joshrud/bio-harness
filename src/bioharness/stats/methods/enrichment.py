from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Over-representation analysis (hypergeometric test, BH-adjusted) of a gene/protein/metabolite hit list against "
    "gene sets (GO, KEGG, Reactome, MSigDB hallmarks, your own lists). The main query is the tested feature list "
    "(the background): one row per feature, with a selection column or p/fold-change columns to threshold. Gene "
    "sets come from `sets_sql`, a second query returning (set, gene) rows, e.g. from a .gmt file in the data folder."
)
PARAMS = {
    "feature": "required: feature id column in the main query (must use the same ids as the gene sets)",
    "sets_sql": "required: SQL returning gene sets as rows with columns `set` and `gene` (see the .gmt reader)",
    "selected": "optional: boolean/0-1 column marking hits; otherwise thresholds below are used",
    "padj": "optional: adjusted p column for thresholding (default padj_threshold 0.05)",
    "log2fc": "optional: fold-change column; with direction 'up'/'down' or abs threshold",
    "padj_threshold": "default 0.05",
    "fc_threshold": "absolute log2 fold-change threshold (default 0)",
    "direction": "both (default) | up | down",
    "min_size / max_size": "gene-set size limits after intersecting with the background (default 5 / 500)",
}
REQUIRES = ["scipy"]


def run(df, p, tables=None):
    summary = {"analysis": "enrichment"}
    f = p.get("feature")
    require(df, f, p.get("selected"), p.get("padj"), p.get("log2fc"))
    sets = (tables or {}).get("sets")
    if sets is None:
        raise AnalysisError("Give sets_sql: a query returning gene sets as (set, gene) rows.")
    if not {"set", "gene"} <= set(sets.columns):
        raise AnalysisError(f"sets_sql must return columns `set` and `gene`; got {list(sets.columns)}")
    bg = df.dropna(subset=[f]).copy()
    bg[f] = bg[f].astype(str)
    if p.get("selected"):
        sel = bg[p["selected"]].astype(str).str.lower().isin(["true", "1", "yes", "1.0"])
    elif p.get("padj"):
        pa = pd.to_numeric(bg[p["padj"]], errors="coerce")
        sel = pa < float(p.get("padj_threshold", 0.05))
        if p.get("log2fc"):
            fc = pd.to_numeric(bg[p["log2fc"]], errors="coerce")
            thr = float(p.get("fc_threshold", 0))
            d = p.get("direction", "both")
            sel &= (fc > thr) if d == "up" else (fc < -thr) if d == "down" else (fc.abs() > thr)
    else:
        raise AnalysisError("Give `selected`, or `padj` (and optionally log2fc) to define hits.")
    universe = set(bg[f])
    hits = set(bg.loc[sel.fillna(False).astype(bool), f])
    N, n = len(universe), len(hits)
    if n == 0:
        raise AnalysisError("No features pass the hit thresholds.")
    sets = sets.dropna(subset=["set", "gene"]).astype({"gene": str})
    unmatched = 1 - len(set(sets["gene"]) & universe) / max(len(set(sets["gene"])), 1)
    lo, hi = int(p.get("min_size", 5)), int(p.get("max_size", 500))
    rows = []
    for name, grp in sets.groupby("set"):
        members = set(grp["gene"]) & universe
        K = len(members)
        if K < lo or K > hi:
            continue
        ov = members & hits
        k = len(ov)
        pv = stats.hypergeom.sf(k - 1, N, K, n) if k else 1.0
        rows.append({"set": name, "set_size": K, "overlap": k, "expected": rnd(K * n / N, 4),
                     "fold_enrichment": rnd((k / n) / (K / N) if K else np.nan, 4), "p": float(pv),
                     "genes": ",".join(sorted(ov)[:200])})
    out = pd.DataFrame(rows)
    if out.empty:
        raise AnalysisError(f"No gene sets of size {lo}-{hi} overlap the background. Are the ids the same type (symbols vs Ensembl)?")
    out["padj"] = bh(out["p"])
    out["gene_ratio"] = out["overlap"] / n
    out = out.sort_values("p").reset_index(drop=True)
    summary.update({"background": N, "hits": n, "sets_tested": len(out),
                    "sets_padj_0.05": int((out["padj"] < 0.05).sum()),
                    "top": out.head(10)[["set", "overlap", "fold_enrichment", "padj"]].to_dict("records")})
    if unmatched > 0.5:
        summary.setdefault("warnings", []).append(
            f"{unmatched:.0%} of gene-set members are not in the background: check that ids match (symbols vs Ensembl, case)")
    return {"main": out}, summary
