---
name: single-cell
description: "Single-cell and single-nucleus RNA-seq and spatial transcriptomics from .h5ad, 10x .h5 or .mtx: cell-type composition, UMAP/spatial plots, marker dot plots, pseudobulk differential expression."
---
# Single-cell / spatial

## What the readers give you
- `.h5ad`: `<name>_obs` (one row per cell: metadata such as `leiden`, `cell_type`, `sample`, plus embedding columns `UMAP_1`, `UMAP_2`, `PCA_1..`, `spatial_x/y`), `<name>_var` (genes), `<name>_expression` (long: cell, gene, value; zeros left out). Check `list_tables` notes for whether expression was exposed (very large matrices need `options: {genes: [...]}`) and whether values are counts or log-normalised.
- 10x `.h5` / `.mtx`: `_barcodes` (UMI total, genes detected per cell), `_features`, `_expression`.

## Usual questions -> tools
| Question | Do this |
|---|---|
| "UMAP coloured by cluster / cell type / sample" | `embedding` template on `<name>_obs` (x=UMAP_1, y=UMAP_2, color=...). |
| "Where is gene X expressed?" | Join `_obs` to `_expression` filtered to X (`LEFT JOIN`, `coalesce(value, 0)`); `embedding` with color = value. |
| "Marker genes per cluster" | `dotplot` template: long table of cell x gene x value with cluster joined in; pick 2-5 known markers per cluster. |
| "How do cell-type proportions change?" | `composition` template (sample = sample or condition, category = cell_type). For a test, compute per-sample proportions in SQL and `compare_groups` across conditions (samples are the replicates, not cells). |
| "DE between conditions within a cell type" | **Pseudobulk**: sum counts per sample x gene for that cell type in SQL, then `differential_features` (DESeq2). Never treat cells as independent replicates. |
| "QC: which cells are good?" | `run_analysis` `sc_qc` (cell, gene, count from `_expression`; sample optional): per-cell UMIs, genes, % mito, MAD outlier flags (`qc_pass`, `qc_fail_reason`). Then `boxplot` (kind violin) or `scatter` of total_counts vs pct_mito coloured by qc_pass. |
| "Doublets?" | `run_analysis` `sc_doublets` (Scrublet via scanpy): doublet_score and predicted_doublet per cell; `histogram` of doublet_score. Run per sample (`sample`) when several 10x lanes are mixed. |
| "Cluster / UMAP from raw counts" | `run_analysis` `sc_cluster` on counts of QC-passed cells (filter in SQL with a join to `results.<qc>`): normalise, HVGs, PCA, Leiden, UMAP, Wilcoxon markers. Give `marker_sets` ({cell type: [genes]}) to label clusters. Plot `embedding` from `results.<name>` (UMAP_1/UMAP_2, color = cluster or cell_type) and `dotplot` of markers. Resolution ~1 for 3k PBMCs; say that labels are marker-based suggestions. |
| Spatial | `embedding` with x=spatial_x, y=spatial_y (equal aspect, y inverted). |

## Pitfalls
- p-values from cell-level tests are wildly overconfident; use pseudobulk with samples as replicates.
- `sc_cluster` is a standard single-sample scanpy workflow. Batch integration (scVI, Harmony) and reference-based annotation stay upstream; ask for their `.h5ad` and plot it.
- Seurat `.rds` isn't readable here: ask for an `.h5ad` export (SeuratDisk/sceasy) or CSVs.
