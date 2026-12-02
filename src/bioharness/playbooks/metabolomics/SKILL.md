---
name: metabolomics
description: "Metabolomics and lipidomics feature tables (MS-DIAL, XCMS, Compound Discoverer, MetaboAnalyst exports): QC drift, normalisation, univariate tests with FDR, PCA, heatmaps."
---
# Metabolomics / lipidomics

1. Long table (feature, sample, intensity) + sample sheet with group, injection order, and sample type (QC / blank / study).
2. **QC first**: `line` of QC-sample intensity vs injection order (drift); compute RSD% of each feature across pooled QCs in SQL and drop features with RSD > 30%; drop features present in blanks at > 20% of sample level.
3. Normalise: TIC or PQN (custom SQL) or `normalize: median`; log2 (transform auto).
4. `differential_features` (moderated_t or welch, BH); `volcano`, `heatmap`, `pca` (scores often separate by batch/order: check).
5. Pathway enrichment needs metabolite ids (HMDB/KEGG) and a matching `.gmt`.
Identifications have confidence levels (MSI 1-4): report them if present.
