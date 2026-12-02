from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Single-cell RNA-seq quality control from raw counts in long format (cell, gene, count). Per cell: total UMIs, "
    "genes detected, % mitochondrial (genes starting MT-/mt-), % ribosomal (RPS/RPL) and % haemoglobin reads. "
    "Flags outliers with the scverse-recommended median absolute deviation (MAD) rule on log counts, log genes and "
    "% mito (computed per sample when `sample` is given), plus optional hard limits. Returns one row per cell with "
    "`qc_pass` and the reason a cell failed, ready to plot (violin/histogram/scatter) or to filter on in SQL."
)
PARAMS = {
    "cell": "required: cell / barcode column",
    "gene": "required: gene symbol column (mitochondrial genes must start with MT- or mt-)",
    "count": "required: raw UMI count column (not log-normalised)",
    "sample": "optional: sample column; thresholds are then computed per sample",
    "nmads": "MADs from the median that count as an outlier for log counts and log genes (default 5)",
    "mito_nmads": "MADs for % mito (default 3)",
    "max_pct_mito": "hard upper limit on % mito (default 20; set null to use only the MAD rule)",
    "min_genes": "hard lower limit on genes detected (default 200)",
    "min_cells_per_gene": "report genes seen in fewer cells than this (default 3)",
}
REQUIRES = ["scipy"]


def _mad_outlier(x, n, side="both"):
    med = np.median(x)
    mad = np.median(np.abs(x - med)) * 1.4826
    lo, hi = med - n * mad, med + n * mad
    out = np.zeros(len(x), bool)
    if side in ("both", "low"):
        out |= x < lo
    if side in ("both", "high"):
        out |= x > hi
    return out, lo, hi


def run(df, p, tables=None):
    summary = {"analysis": "sc_qc"}
    c, g, n, s = p.get("cell"), p.get("gene"), p.get("count"), p.get("sample")
    require(df, c, g, n, s)
    df = df[[x for x in (c, g, n, s) if x]].copy()
    df[n] = numeric(df, n, summary)
    df = drop_na(df, [c, g, n], summary)
    vals = df[n].to_numpy(float)
    if len(vals) and (np.abs(vals - np.round(vals)) > 1e-6).mean() > 0.01:
        summary.setdefault("warnings", []).append(
            "counts are not whole numbers: QC metrics assume raw UMI counts, not normalised values")
    gene = df[g].astype(str)
    up = gene.str.upper()
    df["_mt"] = up.str.startswith("MT-")
    df["_ribo"] = up.str.match(r"^RP[SL]\d")
    df["_hb"] = up.str.match(r"^HB[ABDEGMQZ]\d?$|^HB[AB]$")
    df["_n"] = df[n]
    agg = df.groupby(c, sort=False).agg(total_counts=("_n", "sum"), n_genes=("_n", lambda v: int((v > 0).sum())))
    for k, col in (("pct_mito", "_mt"), ("pct_ribo", "_ribo"), ("pct_hb", "_hb")):
        part = df[df[col]].groupby(c)["_n"].sum()
        agg[k] = (100 * part.reindex(agg.index).fillna(0) / agg["total_counts"].replace(0, np.nan)).fillna(0)
    if not df["_mt"].any():
        summary.setdefault("warnings", []).append(
            "no genes start with MT-/mt-: % mito is 0 for every cell (are these gene symbols, not Ensembl ids?)")
    agg = agg.reset_index()
    if s:
        agg[s] = agg[c].map(df.drop_duplicates(c).set_index(c)[s])
    nm, mnm = float(p.get("nmads", 5)), float(p.get("mito_nmads", 3))
    max_mt = p.get("max_pct_mito", 20)
    min_genes = p.get("min_genes", 200)
    groups = agg.groupby(s) if s else [("all", agg)]
    reasons = pd.Series([""] * len(agg), index=agg.index, dtype=object)
    thresholds = {}
    for key, sub in groups:
        lc, lclo, lchi = _mad_outlier(np.log1p(sub["total_counts"].to_numpy(float)), nm)
        lg, lglo, lghi = _mad_outlier(np.log1p(sub["n_genes"].to_numpy(float)), nm)
        mt, _, mthi = _mad_outlier(sub["pct_mito"].to_numpy(float), mnm, side="high")
        thresholds[str(key)] = {"total_counts": [rnd(np.expm1(lclo), 4), rnd(np.expm1(lchi), 4)],
                                "n_genes": [rnd(np.expm1(lglo), 4), rnd(np.expm1(lghi), 4)],
                                "pct_mito_max": rnd(min(mthi, max_mt) if max_mt is not None else mthi, 4)}
        for mask, why in ((lc, "counts outlier"), (lg, "genes outlier"), (mt, "high mito")):
            idx = sub.index[mask]
            reasons.loc[idx] = reasons.loc[idx].map(lambda r, w=why: (r + "; " + w) if r else w)
    if max_mt is not None:
        idx = agg.index[agg["pct_mito"] > float(max_mt)]
        reasons.loc[idx] = reasons.loc[idx].map(lambda r: r if "high mito" in r else ((r + "; " if r else "") + "high mito"))
    if min_genes is not None:
        idx = agg.index[agg["n_genes"] < float(min_genes)]
        reasons.loc[idx] = reasons.loc[idx].map(lambda r: (r + "; " if r else "") + "too few genes")
    agg["qc_fail_reason"] = reasons.replace("", None)
    agg["qc_pass"] = reasons == ""
    for k in ("pct_mito", "pct_ribo", "pct_hb"):
        agg[k] = agg[k].round(4)
    agg["total_counts"] = agg["total_counts"].round(0).astype("int64")
    cells_per_gene = df[df[n] > 0].groupby(g)[c].nunique()
    summary.update({
        "cells": int(len(agg)), "genes": int(df[g].nunique()),
        "cells_passing": int(agg["qc_pass"].sum()), "cells_failing": int((~agg["qc_pass"]).sum()),
        "fail_reasons": {k: int(v) for k, v in agg["qc_fail_reason"].dropna().str.split("; ").explode().value_counts().items()},
        "median_total_counts": rnd(agg["total_counts"].median()), "median_genes": rnd(agg["n_genes"].median()),
        "median_pct_mito": rnd(agg["pct_mito"].median(), 4),
        "thresholds": thresholds,
        "genes_in_fewer_than_min_cells": int((cells_per_gene < int(p.get("min_cells_per_gene", 3))).sum()
                                             + (df[g].nunique() - len(cells_per_gene))),
    })
    summary.setdefault("notes", []).append(
        "filter in SQL with qc_pass = true (join on the cell column) before clustering; check the violin plots "
        "before trusting automatic thresholds")
    return {"main": agg}, summary
