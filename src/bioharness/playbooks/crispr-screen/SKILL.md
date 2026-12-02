---
name: crispr-screen
description: "Pooled CRISPR / RNAi / ORF screens (MAGeCK, BAGEL2 outputs or raw guide counts): hit calling, rank plots, screen QC."
---
# CRISPR screens

- MAGeCK `gene_summary.txt`: id, num, neg|score, neg|p-value, neg|fdr, neg|lfc, pos|... (column names contain `|`: quote them).
- `sgrna_summary.txt`: guide-level LFC; `count.txt`: raw guide counts per sample.

| Question | Do this |
|---|---|
| "Top depleted/enriched genes" | sort gene_summary by neg|fdr / pos|fdr; `rank` template on neg|lfc with labels. |
| "Volcano" | `volcano` with fc = lfc and p = fdr. |
| "Do my hits replicate?" | `scatter` of replicate LFCs, `correlation`. |
| "Screen QC" | from count.txt: reads per sample, zero-count guides, Gini index (compute in SQL or custom plot); essential-gene controls should be depleted. |
| From raw counts only | `differential_features` with feature = guide, method = deseq2 (or moderated_t on log2 normalised counts), then aggregate guides to genes (median LFC, count of significant guides). Say this is a simplified alternative to MAGeCK RRA. |
