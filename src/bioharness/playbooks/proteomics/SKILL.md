---
name: proteomics
description: "Mass-spec proteomics (MaxQuant, DIA-NN, Spectronaut, FragPipe) and affinity panels (Olink NPX, SomaScan): normalisation, missing values, differential abundance, volcano, PCA, CVs."
---
# Proteomics

## Recognise the data
- MaxQuant `proteinGroups.txt`: wide, `LFQ intensity <sample>` / `Intensity <sample>` / `Reporter intensity corrected N`; remove `Reverse`, `Potential contaminant`, `Only identified by site` rows (== '+').
- DIA-NN `report.pg_matrix.tsv`: Protein.Group, Genes, one column per run (raw file path as name).
- Olink: long NPX (already log2) with `Assay`, `SampleID`, `NPX`, `QC_Warning`, `LOD`. SomaScan ADAT: RFU (log2 before testing).

## Workflow
1. UNPIVOT intensity columns to long (protein, sample, intensity); join the sample sheet.
2. QC: `boxplot` of log2 intensity per sample (normalisation check), missingness per sample (`bar`), `pca`.
3. `differential_features` with method `moderated_t` (default for continuous): transform auto -> log2 for raw intensities (0 treated as missing), `normalize: median` if sample medians differ, `min_valid: 2-3` per group, optional `impute: halfmin` (say it biases fold changes for low-abundance proteins). Olink NPX: `transform: none`.
4. `volcano` (label = gene names), `heatmap` of top proteins, `enrichment` with a GO/Reactome `.gmt`.

## Pitfalls
- Protein groups with several ids: report the leading id/gene.
- Missing values are often not random (below detection). Say how they were handled.
- TMT: compare within a plex or normalise across plexes with a bridge channel.
