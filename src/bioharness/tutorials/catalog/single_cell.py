"""Single-cell RNA-seq: 10x Genomics PBMC 3k and the human/mouse 'barnyard' mix (doublet ground truth)."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, close, has, true

domain("single-cell", "Single-cell RNA-seq")

TENX = "https://s3-us-west-2.amazonaws.com/10x.files/samples"


def _prep_pbmc3k(files, data: Path) -> None:
    import tarfile

    import anndata as ad
    import pandas as pd
    import scipy.io
    import scipy.sparse as sp

    with tarfile.open(files["pbmc3k_filtered_gene_bc_matrices.tar.gz"]) as tar:
        def member(name):
            return tar.extractfile(f"filtered_gene_bc_matrices/hg19/{name}")

        X = sp.csr_matrix(scipy.io.mmread(member("matrix.mtx")).T).astype("float32")
        genes = pd.read_csv(member("genes.tsv"), sep="\t", header=None, names=["gene_id", "gene"])
        cells = pd.read_csv(member("barcodes.tsv"), sep="\t", header=None)[0]
    var = genes.set_index(ad.utils.make_index_unique(pd.Index(genes["gene"].astype(str))))
    a = ad.AnnData(X=X, obs=pd.DataFrame({"sample": "pbmc3k"}, index=cells.astype(str).to_numpy()),
                   var=var[["gene_id"]])
    a.write_h5ad(data / "pbmc3k.h5ad", compression="gzip")


def _prep_barnyard(files, data: Path) -> None:
    import anndata as ad
    import h5py
    import numpy as np
    import pandas as pd
    import scipy.sparse as sp

    with h5py.File(files["hgmm_5k_v3_filtered_feature_bc_matrix.h5"], "r") as f:
        g = f["matrix"]
        X = sp.csc_matrix((g["data"][:], g["indices"][:], g["indptr"][:]), shape=tuple(g["shape"][:])).T.tocsr()
        cells = [b.decode() for b in g["barcodes"][:]]
        names = [b.decode() for b in g["features"]["name"][:]]
        genome = [b.decode() for b in g["features"]["genome"][:]]
    genome = np.asarray(genome)
    human = np.asarray(X[:, genome == "hg19"].sum(1)).ravel()
    mouse = np.asarray(X[:, genome == "mm10"].sum(1)).ravel()
    frac = human / np.maximum(human + mouse, 1)
    rng = np.random.default_rng(0)
    keep = np.sort(rng.choice(X.shape[0], 1500, replace=False))  # a 1,500-cell sample keeps the table small
    X, human, mouse, frac = X[keep], human[keep], mouse[keep], frac[keep]
    detected = np.asarray((X > 0).sum(0)).ravel() >= 15
    obs = pd.DataFrame({"human_umis": human, "mouse_umis": mouse, "human_fraction": frac.round(4),
                        "species": np.where(frac > 0.9, "human", np.where(frac < 0.1, "mouse", "mixed"))},
                       index=np.asarray(cells)[keep])
    var = pd.DataFrame({"genome": genome[detected]}, index=ad.utils.make_index_unique(pd.Index(np.asarray(names)[detected])))
    ad.AnnData(X=X[:, detected].astype("float32"), obs=obs, var=var).write_h5ad(data / "barnyard.h5ad",
                                                                                 compression="gzip")


PBMC_MARKERS = {
    "CD4 T": ["IL7R", "CCR7", "CD3E", "LDHB"], "CD8 T": ["CD8A", "CD8B", "CD3D", "CCL5"],
    "NK": ["GNLY", "GZMB", "PRF1", "KLRF1", "SPON2"], "B": ["MS4A1", "CD79A", "CD79B"], "CD14 monocyte": ["CD14", "LYZ", "S100A9"],
    "FCGR3A monocyte": ["FCGR3A", "MS4A7"], "Dendritic": ["FCER1A", "CST3"], "Platelet": ["PPBP", "PF4"],
}

dataset(Dataset(
    key="pbmc3k",
    title="10x Genomics PBMC 3k (single-cell RNA-seq)",
    description=("2,700 peripheral blood mononuclear cells from one healthy donor, sequenced on the 10x Chromium "
                 "v1. Raw UMI counts as an .h5ad file. It is the dataset of the Seurat and scanpy tutorials, so "
                 "the cell types are well known: T, NK and B cells, two kinds of monocyte, dendritic cells and "
                 "platelets."),
    citation="10x Genomics, '3k PBMCs from a Healthy Donor' (Cell Ranger 1.1.0)",
    license="CC BY 4.0 (10x Genomics datasets)",
    homepage="https://www.10xgenomics.com/datasets/3-k-pbm-cs-from-a-healthy-donor-1-standard-1-1-0",
    remotes=[Remote("pbmc3k_filtered_gene_bc_matrices.tar.gz",
                    f"{TENX}/cell/pbmc3k/pbmc3k_filtered_gene_bc_matrices.tar.gz",
                    "847d6ebd9a1ec9a768f2be7e40ca42cbfe75ebeb6d76a4c24167041699dc28b5", 7.6)],
    prepare=_prep_pbmc3k,
    dictionary={"tables": {
        "pbmc3k_expression": {
            "description": "RAW UMI counts, long format: one row per cell x gene with a non-zero count (zeros left out). "
                           "Use for QC, doublets and clustering (sc_qc, sc_doublets, sc_cluster). For plots of a "
                           "gene, log-normalise: ln(1 + 10000 * value / cell total).",
            "columns": {"cell": "10x cell barcode", "gene": "gene symbol (mitochondrial genes start with MT-)",
                        "value": "raw UMI count"}},
        "pbmc3k_obs": {"description": "one row per cell (2,700); no clusters yet: run sc_cluster to get them"},
        "pbmc3k_var": {"description": "one row per gene: symbol and Ensembl id"},
    }},
))

dataset(Dataset(
    key="barnyard",
    title="10x Genomics human/mouse cell mix (doublet ground truth)",
    description=("A 1:1 mix of human HEK293T and mouse NIH3T3 cells (10x Chromium v3, ~5,000 cells); 1,500 "
                 "cells are kept. Each droplet's reads are counted against both genomes, so a droplet holding a "
                 "human and a mouse cell (a doublet) shows up with both kinds of reads. That gives a real answer "
                 "key for doublet detection. Gene names start with hg19_ or mm10_."),
    citation="10x Genomics, '5k 1:1 Mixture of Fresh Frozen Human (HEK293T) and Mouse (NIH3T3) Cells' (v3 chemistry)",
    license="CC BY 4.0 (10x Genomics datasets)",
    homepage="https://www.10xgenomics.com/datasets/5-k-1-1-mixture-of-fresh-frozen-human-hek-293-t-and-mouse-nih-3-t-3-cells-v-3-chemistry-3-standard-3-0-0",
    remotes=[Remote("hgmm_5k_v3_filtered_feature_bc_matrix.h5",
                    f"{TENX}/cell-exp/3.0.0/hgmm_5k_v3/hgmm_5k_v3_filtered_feature_bc_matrix.h5",
                    "40de2fad9a217dde4acc4d5177a26e57e340e274e676b79fb116d665b23c617d", 45.3)],
    prepare=_prep_barnyard,
    dictionary={"tables": {
        "barnyard_expression": {"description": "RAW UMI counts, long (cell, gene, value); gene names start with hg19_ (human) or mm10_ (mouse)"},
        "barnyard_obs": {
            "description": "one row per cell with the species answer key",
            "columns": {"human_umis": "UMIs on human genes", "mouse_umis": "UMIs on mouse genes",
                        "human_fraction": "human_umis / (human_umis + mouse_umis)",
                        "species": "human (>90% human UMIs), mouse (<10%) or mixed: a mixed droplet is a known "
                                   "human+mouse doublet"}},
    }},
))

_EXPR = "SELECT cell, gene, value FROM pbmc3k_expression"
_QC_OK = ("SELECT e.cell, e.gene, e.value FROM pbmc3k_expression e JOIN results.pbmc_qc q USING (cell) "
          "WHERE q.qc_pass")

tutorial(Tutorial(
    id="sc-qc", domain="single-cell", dataset="pbmc3k",
    title="Quality control: which cells are good?",
    summary="Compute per-cell QC metrics on raw 10x counts, see the distributions and drop dying or empty cells.",
    learn=["genes per cell, UMIs per cell and % mitochondrial reads", "MAD-based outlier thresholds",
           "violin and scatter QC plots"],
    steps=[
        Step("Run single-cell QC on the PBMC counts and tell me how many cells fail. Save it as pbmc_qc.",
             "2,700 cells; about 100 (4%) fail, almost all for high mitochondrial reads (MAD cut-off ~4.4%). "
             "Median ~2,200 UMIs and ~820 genes per cell.",
             {"analysis": "sc_qc", "sql": _EXPR, "save_as": "pbmc_qc",
              "params": {"cell": "cell", "gene": "gene", "count": "value"}},
             lambda s: (close(s["cells"], 2700, 0), between(s["cells_failing"], 30, 150),
                        between(s["median_pct_mito"], 1, 4), has(s["fail_reasons"], "high mito"))),
        Step("Show violin plots of genes per cell, UMIs per cell and percent mito.",
             "Three violins (or one per metric). Most cells sit at 500-1,500 genes and under 5% mito, with a "
             "tail of high-mito cells.",
             {"plot": "boxplot", "sql": "SELECT 'all cells' AS sample, pct_mito FROM results.pbmc_qc",
              "params": {"x": "sample", "y": "pct_mito", "kind": "violin", "test": "none",
                         "ylabel": "% mitochondrial UMIs"}}, figure=True),
        Step("Scatter UMIs against genes per cell, coloured by percent mito.",
             "A tight curve: genes rise with UMIs. High-mito cells cluster at low genes per cell (damaged cells).",
             {"plot": "scatter", "sql": "SELECT total_counts, n_genes, pct_mito FROM results.pbmc_qc",
              "params": {"x": "total_counts", "y": "n_genes", "hue": "pct_mito"}}, figure=True),
        Step("Which thresholds did you use, and what would change with a hard 5% mito cut-off?",
             "MAD thresholds from the summary (counts/genes within 5 MADs, mito within 3 MADs and <= 20%); a 5% "
             "cut-off removes a few dozen more cells.",
             {"query": "SELECT count(*) FILTER (WHERE pct_mito > 5) AS over_5pct, count(*) AS cells FROM results.pbmc_qc"},
             lambda df: between(int(df["over_5pct"][0]), 40, 120)),
    ]))

tutorial(Tutorial(
    id="sc-doublets", domain="single-cell", dataset="barnyard",
    title="Find doublets, and check them against a known answer",
    summary=("Score every droplet with Scrublet, then use the human/mouse mix to see how many real doublets it "
             "caught."),
    learn=["simulated-doublet scores", "how to pick and sanity-check a threshold",
           "why homotypic doublets are invisible"],
    steps=[
        Step("Find doublets in the barnyard data and save the result as barnyard_doublets.",
             "About 50 of the 1,500 droplets (3%) are flagged, with the threshold set automatically between "
             "the two modes of the simulated-doublet scores.",
             {"analysis": "sc_doublets", "sql": "SELECT cell, gene, value FROM barnyard_expression",
              "save_as": "barnyard_doublets", "params": {"cell": "cell", "gene": "gene", "count": "value"}},
             lambda s: (close(s["cells"], 1500, 0), between(s["predicted_doublets"], 20, 200))),
        Step("Histogram of doublet scores.",
             "Most droplets score low; a second bump of high scores holds the doublets.",
             {"plot": "histogram", "sql": "SELECT doublet_score FROM results.barnyard_doublets",
              "params": {"x": "doublet_score", "bins": 50}}, figure=True),
        Step("How many of the predicted doublets are really mixed human+mouse droplets? Make a table and a bar chart.",
             "82 droplets are mixed human+mouse. Roughly 4 in 5 flagged droplets are mixed, and about half "
             "of the mixed droplets are caught; pure human or mouse droplets are rarely flagged.",
             {"query": "SELECT o.species, count(*) AS cells, sum(d.predicted_doublet::INT) AS flagged, "
                       "avg(d.doublet_score) AS mean_score FROM barnyard_obs o JOIN results.barnyard_doublets d "
                       "USING (cell) GROUP BY 1 ORDER BY 1"},
             lambda df: (true(df.set_index("species").loc["mixed", "mean_score"]
                              > 2 * df.set_index("species").loc["human", "mean_score"]),
                         true(df.set_index("species").loc["mixed", "flagged"] / df.set_index("species").loc["mixed", "cells"]
                              > 5 * df.set_index("species").drop("mixed")["flagged"].sum()
                              / df.set_index("species").drop("mixed")["cells"].sum()))),
        Step("Box plot of doublet score by species call.",
             "Mixed (known doublet) droplets score far higher than pure human or mouse droplets.",
             {"plot": "boxplot", "sql": "SELECT o.species, d.doublet_score FROM barnyard_obs o "
                                        "JOIN results.barnyard_doublets d USING (cell)",
              "params": {"x": "species", "y": "doublet_score", "order": ["human", "mouse", "mixed"]}}, figure=True),
    ]))

tutorial(Tutorial(
    id="sc-umap", domain="single-cell", dataset="pbmc3k",
    title="Cluster cells and plot a UMAP",
    summary="Go from raw counts to clusters, a UMAP and named cell types, using only the cells that passed QC.",
    learn=["normalisation, variable genes, PCA, Leiden clustering, UMAP", "marker genes per cluster",
           "labelling clusters with known markers"],
    steps=[
        Step("Run QC on the PBMC counts and save it as pbmc_qc.",
             "Same as the QC tutorial: about 2,650 cells pass.",
             {"analysis": "sc_qc", "sql": _EXPR, "save_as": "pbmc_qc",
              "params": {"cell": "cell", "gene": "gene", "count": "value"}}),
        Step("Cluster the cells that passed QC, make a UMAP, and label clusters with standard PBMC markers. "
             "Save it as pbmc_clusters.",
             "About 9 clusters on ~2,600 cells. Labels: CD4 T (largest, ~1,150 cells), CD14 monocytes, B, "
             "CD8 T, NK, FCGR3A monocytes, dendritic cells and platelets.",
             {"analysis": "sc_cluster", "sql": _QC_OK, "save_as": "pbmc_clusters",
              "params": {"cell": "cell", "gene": "gene", "count": "value", "resolution": 1.0,
                         "marker_sets": PBMC_MARKERS}},
             lambda s: (between(s["clusters"], 6, 12),
                        true({"CD4 T", "B", "CD14 monocyte", "NK"} <= set(s["cell_type_counts"])),
                        true(max(s["cell_type_counts"], key=s["cell_type_counts"].get) in ("CD4 T", "CD14 monocyte")))),
        Step("UMAP coloured by cell type.",
             "Separated islands: T/NK cells together, monocytes and dendritic cells together, B cells apart.",
             {"plot": "embedding", "sql": "SELECT UMAP_1, UMAP_2, cell_type FROM results.pbmc_clusters",
              "params": {"x": "UMAP_1", "y": "UMAP_2", "color": "cell_type"}}, figure=True),
        Step("Colour the UMAP by MS4A1 expression.",
             "MS4A1 (CD20) lights up only the B-cell island.",
             {"plot": "embedding", "sql": (
                 "WITH tot AS (SELECT cell, sum(value) AS n FROM pbmc3k_expression GROUP BY cell) "
                 "SELECT c.UMAP_1, c.UMAP_2, coalesce(ln(1 + 1e4 * e.value / t.n), 0) AS MS4A1 "
                 "FROM results.pbmc_clusters c JOIN tot t USING (cell) "
                 "LEFT JOIN pbmc3k_expression e ON e.cell = c.cell AND e.gene = 'MS4A1'"),
              "params": {"x": "UMAP_1", "y": "UMAP_2", "color": "MS4A1"}}, figure=True),
        Step("Dot plot of the classic markers by cell type.",
             "Each cell type lights up its own markers (CD3E in T cells, LYZ in monocytes, GNLY in NK ...).",
             {"plot": "dotplot", "sql": (
                 "WITH tot AS (SELECT cell, sum(value) AS n FROM pbmc3k_expression GROUP BY cell), "
                 "g AS (SELECT unnest(['IL7R','CD8A','GNLY','MS4A1','CD14','LYZ','FCGR3A','FCER1A','PPBP']) AS gene) "
                 "SELECT c.cell_type, g.gene, coalesce(ln(1 + 1e4 * e.value / t.n), 0) AS expr "
                 "FROM results.pbmc_clusters c CROSS JOIN g JOIN tot t ON t.cell = c.cell "
                 "LEFT JOIN pbmc3k_expression e ON e.cell = c.cell AND e.gene = g.gene"),
              "params": {"feature": "gene", "group": "cell_type", "value": "expr",
                         "feature_order": ["IL7R", "CD8A", "GNLY", "MS4A1", "CD14", "LYZ", "FCGR3A", "FCER1A", "PPBP"]}},
             figure=True),
        Step("What are the top marker genes of each cluster?",
             "A table from the markers result, e.g. LYZ/S100A8 for monocytes, CD79A/MS4A1 for B cells, "
             "GNLY/NKG7 for NK cells.",
             {"query": "SELECT cluster, string_agg(gene, ', ' ORDER BY rank) AS top_genes FROM "
                       "results.pbmc_clusters_markers WHERE rank <= 5 GROUP BY cluster ORDER BY cluster::INT"},
             lambda df: true(df["top_genes"].str.contains("LYZ|S100A8|S100A9").any()
                             and df["top_genes"].str.contains("CD79A|MS4A1|CD79B").any())),
    ]))

tutorial(Tutorial(
    id="sc-composition", domain="single-cell", dataset="pbmc3k",
    title="Cell-type proportions",
    summary="After clustering, summarise what the sample is made of, as a pie chart and a table.",
    learn=["proportions from labelled cells", "pie vs stacked bar"],
    steps=[
        Step("Run QC on the PBMC data (save as pbmc_qc), then cluster the passing cells with standard PBMC markers "
             "and save as pbmc_clusters.",
             "As in the UMAP tutorial.",
             [{"analysis": "sc_qc", "sql": _EXPR, "save_as": "pbmc_qc",
               "params": {"cell": "cell", "gene": "gene", "count": "value"}},
              {"analysis": "sc_cluster", "sql": _QC_OK, "save_as": "pbmc_clusters",
               "params": {"cell": "cell", "gene": "gene", "count": "value", "resolution": 1.0,
                         "marker_sets": PBMC_MARKERS}}]),
        Step("Pie chart of cell types in this donor.",
             "CD4 T cells are the largest slice (~44%), then CD14 monocytes, B, CD8 T, NK and FCGR3A monocytes; "
             "dendritic cells and platelets are tiny.",
             {"plot": "pie", "sql": "SELECT cell_type FROM results.pbmc_clusters",
              "params": {"category": "cell_type"}},
             lambda s: true(s.get("top") in ("CD4 T", "CD14 monocyte")), figure=True),
        Step("What percentage of cells is each type?",
             "A table of counts and percentages summing to 100%.",
             {"query": "SELECT cell_type, count(*) AS cells, round(100 * count(*) / sum(count(*)) OVER (), 1) AS pct "
                       "FROM results.pbmc_clusters GROUP BY 1 ORDER BY cells DESC"},
             lambda df: close(float(df["pct"].sum()), 100, 0.5)),
    ]))
