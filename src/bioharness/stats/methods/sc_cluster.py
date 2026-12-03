from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Standard single-cell RNA-seq workflow on raw counts (scanpy): normalise to 10,000 counts per cell and log1p, "
    "pick highly variable genes, PCA, nearest-neighbour graph, Leiden clusters and a UMAP. Also finds marker genes "
    "per cluster (Wilcoxon, cluster vs rest) and, if you give known marker genes per cell type, labels each cluster "
    "with the best-matching cell type. Input is long format (cell, gene, count); filter low-quality cells and "
    "doublets in SQL first. Output: one row per cell with cluster, cell_type, UMAP_1/UMAP_2 and PC_1..PC_n "
    "(part `markers` holds the marker genes; part `cluster_scores` the marker-set scores)."
)
PARAMS = {
    "cell": "required: cell / barcode column",
    "gene": "required: gene column",
    "count": "required: raw UMI count column",
    "resolution": "Leiden resolution; higher gives more clusters (default 0.5)",
    "n_top_genes": "highly variable genes (default 2000)",
    "n_pcs": "principal components for the neighbour graph (default 30)",
    "n_neighbors": "neighbours per cell (default 15)",
    "batch": "optional per-cell batch/sample column for highly-variable-gene selection",
    "marker_sets": "optional {cell_type: [marker genes]}; each cluster gets the cell type whose markers score highest",
    "n_markers": "marker genes reported per cluster (default 25)",
    "seed": "random seed (default 0)",
}
REQUIRES = ["scanpy", "igraph"]


def run(df, p, tables=None):
    import scanpy as sc

    summary = {"analysis": "sc_cluster"}
    c, g, n, b = p.get("cell"), p.get("gene"), p.get("count"), p.get("batch")
    require(df, c, g, n, b)
    df = drop_na(df, [c, g, n], summary)
    a = anndata_from_long(df[[x for x in (c, g, n, b) if x]], c, g, n)
    seed = int(p.get("seed", 0))
    sc.pp.filter_genes(a, min_cells=3)
    a.layers["counts"] = a.X.copy()
    sc.pp.normalize_total(a, target_sum=1e4)
    sc.pp.log1p(a)
    ntop = min(int(p.get("n_top_genes", 2000)), a.n_vars)
    sc.pp.highly_variable_genes(a, n_top_genes=ntop, batch_key=b if b else None, flavor="seurat")
    npcs = min(int(p.get("n_pcs", 30)), a.n_obs - 1, int(a.var["highly_variable"].sum()) - 1)
    sub = a[:, a.var["highly_variable"]].copy()
    sc.pp.scale(sub, max_value=10)
    sc.tl.pca(sub, n_comps=max(npcs, 2), random_state=seed)
    a.obsm["X_pca"] = sub.obsm["X_pca"]
    sc.pp.neighbors(a, n_neighbors=int(p.get("n_neighbors", 15)), n_pcs=npcs, random_state=seed)
    sc.tl.leiden(a, resolution=float(p.get("resolution", 0.5)), flavor="igraph", n_iterations=2,
                 directed=False, random_state=seed, key_added="cluster")
    sc.tl.umap(a, random_state=seed)
    sc.tl.rank_genes_groups(a, "cluster", method="wilcoxon", pts=True)
    k = int(p.get("n_markers", 25))
    mk = []
    rg = a.uns["rank_genes_groups"]
    for cl in rg["names"].dtype.names:
        names = rg["names"][cl][:k]
        pts = rg["pts"][cl] if "pts" in rg else None
        pts_rest = rg["pts_rest"][cl] if "pts_rest" in rg else None
        for i, gname in enumerate(names):
            mk.append({"cluster": cl, "rank": i + 1, "gene": gname, "score": rnd(rg["scores"][cl][i], 5),
                       "log2fc": rnd(rg["logfoldchanges"][cl][i], 4), "padj": float(rg["pvals_adj"][cl][i]),
                       "pct_in_cluster": rnd(100 * pts.loc[gname], 4) if pts is not None else None,
                       "pct_other_cells": rnd(100 * pts_rest.loc[gname], 4) if pts_rest is not None else None})
    markers = pd.DataFrame(mk)
    out = pd.DataFrame({c: a.obs_names, "cluster": a.obs["cluster"].astype(str).to_numpy()})
    out["UMAP_1"], out["UMAP_2"] = a.obsm["X_umap"][:, 0].round(5), a.obsm["X_umap"][:, 1].round(5)
    for i in range(min(10, a.obsm["X_pca"].shape[1])):
        out[f"PC_{i + 1}"] = a.obsm["X_pca"][:, i].round(5)
    res = {"main": out, "markers": markers}
    sets = p.get("marker_sets") or {}
    if sets:
        scores = {}
        missing = {}
        for ct, genes in sets.items():
            genes = [x for x in as_list(genes)]
            have = [x for x in genes if x in a.var_names]
            missing[ct] = [x for x in genes if x not in a.var_names]
            if not have:
                continue
            sc.tl.score_genes(a, have, score_name=f"_s_{ct}", random_state=seed)
            scores[ct] = a.obs.groupby("cluster", observed=True)[f"_s_{ct}"].mean()
        if scores:
            tab = pd.DataFrame(scores)
            best = tab.idxmax(axis=1)
            out["cell_type"] = out["cluster"].map(best.to_dict())
            st = tab.round(4).reset_index().rename(columns={"index": "cluster"})
            st["cell_type"] = st["cluster"].map(best.to_dict())
            res["cluster_scores"] = st
            summary["cluster_labels"] = {str(k2): v for k2, v in best.items()}
            gone = {k2: v for k2, v in missing.items() if v}
            if gone:
                summary.setdefault("warnings", []).append(f"marker genes not in the data: {gone}")
    sizes = out["cluster"].value_counts()
    summary.update({
        "cells": int(a.n_obs), "genes": int(a.n_vars), "highly_variable_genes": int(a.var["highly_variable"].sum()),
        "n_pcs": npcs, "resolution": float(p.get("resolution", 0.5)), "clusters": int(len(sizes)),
        "cluster_sizes": {str(k2): int(v) for k2, v in sizes.sort_index(key=lambda x: x.astype(int)).items()},
        "top_markers": {cl: list(markers.loc[markers["cluster"] == cl, "gene"].head(5))
                        for cl in sorted(markers["cluster"].unique(), key=int)},
    })
    if "cell_type" in out:
        summary["cell_type_counts"] = {k2: int(v) for k2, v in out["cell_type"].value_counts().items()}
    summary.setdefault("notes", []).append(
        "plot with the embedding template on the result (x=UMAP_1, y=UMAP_2, color=cluster or cell_type); marker "
        "tests treat cells as replicates, so use them to name clusters, not as evidence between conditions")
    return res, summary
