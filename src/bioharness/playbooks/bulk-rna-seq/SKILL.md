---
name: bulk-rna-seq
description: "Bulk RNA-seq and other count-matrix transcriptomics: normalising counts, differential expression, PCA, heatmaps, volcano/MA plots and pathway enrichment. Use when the data are gene x sample read counts, TPMs, or DESeq2/edgeR/limma results."
---
# Bulk RNA-seq

## Recognise the data
- **Raw counts**: non-negative integers, one row per gene (featureCounts `.txt`, Salmon/RSEM merged matrices, `gene_counts.tsv`). Sample columns are wide: `UNPIVOT` them to long (gene, sample, count) in SQL and join the sample sheet.
- **Normalised values** (TPM, FPKM, CPM, log2CPM, vst): decimals. Fine for plots, *not* for DESeq2.
- **Results tables** (DESeq2/edgeR/limma): `log2FoldChange`/`logFC`, `pvalue`/`P.Value`, `padj`/`adj.P.Val`, `baseMean`/`AveExpr`.

## Usual questions -> tools
| Question | Do this |
|---|---|
| "Is gene X different between groups?" | Query log2 CPM for X (`log2(1e6*count/lib_size + 1)`), `make_plot` boxplot with test, *or* look X up in the DE results (better: it accounts for library size and dispersion). |
| "Which genes change?" | `run_analysis` `differential_features` on raw counts (method auto -> DESeq2). Add `covariates: ["batch"]` (or donor for paired designs). `save_as: "de_<case>_vs_<control>"`. |
| "Show me the results" | `volcano` (fc=log2fc, p=padj, label=feature) and `ma` (mean=baseMean) on `results.<name>`. |
| "Do samples cluster by condition?" | `pca` template on log2 CPM, or `run_analysis` `pca` with `log2: true, top_n: 500`; colour by condition, shape by batch. |
| "Heatmap of top genes" | `heatmap` template on log2 CPM of the top 30-50 padj genes, z-scored per gene. |
| "Which pathways?" | `enrichment` with `sets_sql` from a `.gmt` file (MSigDB/GO/KEGG/Reactome) in the data folder; background = every tested gene. Plot with `enrichment` template. |

## QC to do first
- Library sizes per sample (`SELECT sample, sum(count)`): flag samples < 50% of the median.
- PCA: outliers, batch separation. Mention batch if PC1/PC2 follow it.
- Replicates per group: DESeq2 needs >= 2, >= 3 recommended. Say so if n is small.

## Pitfalls
- Never t-test raw counts or compare raw counts between samples without normalising.
- Gene ids: Ensembl ids vs symbols must match the gene-set file. If no symbol column exists, say so (don't guess symbols).
- padj is NULL when DESeq2 filtered the gene (low counts or outliers): that is not "not significant", it was not tested.
- A fold change on log2 CPM of a single gene is descriptive; quote the DE result for inference.
