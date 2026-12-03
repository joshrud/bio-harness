from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Single-cell doublet detection with Scrublet (Wolock et al. 2019, as implemented in scanpy): simulates "
    "artificial doublets by adding random pairs of cells and scores each real cell by how many simulated doublets "
    "surround it. Input is raw counts in long format (cell, gene, count), ideally after removing low-quality cells. "
    "Returns one row per cell with doublet_score and predicted_doublet; run it per sample (give `sample`) when "
    "several 10x lanes are mixed. Only detects heterotypic doublets (two different cell types)."
)
PARAMS = {
    "cell": "required: cell / barcode column",
    "gene": "required: gene column",
    "count": "required: raw UMI count column",
    "sample": "optional: run separately per sample / 10x lane",
    "expected_rate": "expected doublet rate (default: 0.8% per 1,000 cells loaded, the 10x guide, i.e. n_cells/1000*0.008)",
    "threshold": "optional doublet_score cut-off; default is chosen automatically from the simulated-doublet histogram",
    "n_pcs": "principal components (default 30)",
}
REQUIRES = ["scanpy"]


def _auto_threshold(sim):
    """Minimum between the two modes of the simulated-doublet score histogram (as Scrublet does), else Otsu."""
    sim = np.asarray(sim, float)
    hist, edges = np.histogram(sim, bins=50)
    centers = (edges[:-1] + edges[1:]) / 2
    sm = hist.astype(float)
    for _ in range(200):  # smooth until at most two peaks remain
        peaks = [i for i in range(1, len(sm) - 1) if sm[i] > sm[i - 1] and sm[i] >= sm[i + 1]]
        if len(peaks) <= 2:
            break
        sm = np.convolve(sm, [1 / 3, 1 / 3, 1 / 3], mode="same")
    if len(peaks) == 2:
        a, b = peaks
        return float(centers[a + int(np.argmin(sm[a:b + 1]))]), "minimum between the two modes of simulated doublets"
    w = hist / max(hist.sum(), 1)  # Otsu
    best, thr = -1.0, float(np.median(sim))
    for i in range(1, len(w)):
        w0, w1 = w[:i].sum(), w[i:].sum()
        if w0 == 0 or w1 == 0:
            continue
        m0, m1 = (w[:i] * centers[:i]).sum() / w0, (w[i:] * centers[i:]).sum() / w1
        var = w0 * w1 * (m0 - m1) ** 2
        if var > best:
            best, thr = var, float(edges[i])
    return thr, "Otsu split of simulated doublet scores"


def run(df, p, tables=None):
    import scanpy as sc

    summary = {"analysis": "sc_doublets", "method": "scrublet (scanpy)"}
    c, g, n, s = p.get("cell"), p.get("gene"), p.get("count"), p.get("sample")
    require(df, c, g, n, s)
    df = drop_na(df, [c, g, n], summary)
    a = anndata_from_long(df[[x for x in (c, g, n, s) if x]], c, g, n)
    out = []
    per_sample = {}
    keys = list(pd.unique(a.obs[s].astype(str))) if s else [None]
    for key in keys:
        sub = a[a.obs[s].astype(str) == key].copy() if key is not None else a.copy()
        sc.pp.filter_genes(sub, min_cells=3)
        rate = p.get("expected_rate")
        rate = float(rate) if rate else max(0.01, min(0.15, sub.n_obs / 1000 * 0.008))
        kw = {"expected_doublet_rate": rate, "n_prin_comps": min(int(p.get("n_pcs", 30)), sub.n_obs - 1),
              "random_state": 0, "threshold": 0.5}
        sc.pp.scrublet(sub, **kw)
        scores = sub.obs["doublet_score"].to_numpy(float)
        if p.get("threshold") is not None:
            thr, how = float(p["threshold"]), "given"
        else:
            thr, how = _auto_threshold(sub.uns["scrublet"]["doublet_scores_sim"])
        res = pd.DataFrame({c: sub.obs_names, "doublet_score": scores.round(5), "predicted_doublet": scores > thr})
        if s:
            res[s] = key
        per_sample[str(key) if key is not None else "all"] = {
            "cells": int(sub.n_obs), "expected_rate": rnd(rate, 3), "threshold": rnd(thr, 4), "threshold_rule": how,
            "predicted_doublets": int(res["predicted_doublet"].sum()),
            "detected_rate": rnd(res["predicted_doublet"].mean(), 4)}
        out.append(res)
    res = pd.concat(out, ignore_index=True)
    summary.update({"cells": int(len(res)), "predicted_doublets": int(res["predicted_doublet"].sum()),
                    "per_sample": per_sample})
    summary.setdefault("notes", []).append(
        "Scrublet misses homotypic doublets (two cells of the same type), so the detected rate is usually below "
        "the expected rate. Look at the doublet_score histogram: a clear second mode supports the threshold")
    return {"main": res}, summary
