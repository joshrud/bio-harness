---
name: qpcr
description: "RT-qPCR relative quantification: Ct values, reference genes, delta-delta-Ct fold changes, efficiency correction, statistics on delta-Ct."
---
# qPCR

Input: one row per well with sample, condition, target (gene), Ct (Cq); "Undetermined" Cts are text.

1. Check reference-gene stability: `boxplot` of reference Ct by condition (should not differ; `compare_groups`).
2. `qpcr_ddct` (sample, target, ct, group, reference_genes, control). Result: fold change with 95% CI and Welch t on delta-Ct per target and group; `results.<name>_per_sample` has per-sample fold changes for plotting.
3. Plot: `bar` of fold_change by group with per-sample points from `_per_sample` (log2 axis is often clearer), or `boxplot` of delta-Ct.
4. Primer efficiencies (from a standard curve slope: E = 10^(-1/slope)) -> `efficiency: {GENE: 1.95}` for Pfaffl.

Tests belong on delta-Ct (log scale), not on fold changes. Technical replicates are averaged first; biological replicates are the n.
