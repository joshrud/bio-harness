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
| "QC" | `boxplot` (kind violin) of genes_detected, UMI total, pct mito by sample; `histogram`. |
| Spatial | `embedding` with x=spatial_x, y=spatial_y (equal aspect, y inverted). |

## Pitfalls
- p-values from cell-level tests are wildly overconfident; use pseudobulk with samples as replicates.
- Clustering, integration and annotation from raw matrices are upstream (scanpy, Seurat, scvi-tools, or the scMCP server). bio-harness explores and plots their outputs.
- Seurat `.rds` isn't readable here: ask for an `.h5ad` export (SeuratDisk/sceasy) or CSVs.
