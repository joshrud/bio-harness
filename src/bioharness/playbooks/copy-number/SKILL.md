---
name: copy-number
description: "Copy-number alterations (CNV/CNA) from segment files (.seg, CNVkit .cns, ASCAT, GISTIC input) or binned log2 ratios (.cnr): calling gains/losses/amplifications, per-gene copy number, genome-wide frequency plots."
---
# Copy number

## Inputs
- Segments: one row per sample x segment (sample, chrom, start, end, num_probes, seg_mean = log2 ratio). cBioPortal/TCGA `.seg`, CNVkit `.cns`, ASCAT/PURPLE exports.
- Bins: CNVkit `.cnr` (chromosome, start, end, gene, log2, depth, weight). These need segmenting first.
- A gene table (gene, chrom, start, end) is needed for per-gene questions; pass it with `extra_sql: {genes: "SELECT ..."}`.

## Usual questions -> tools
| Question | Do this |
|---|---|
| "Call gains and losses" | `run_analysis` `copy_number` (sample, chrom/start/end, log2; `input: bins` to segment raw bins first). Calls: gain/loss at +-0.2, amplification > 0.8, deep deletion < -1.0 (log2). Give `purity`/`ploidy` for absolute copies. Parts: `results.<name>` (segments with call), `_samples` (fraction of genome altered), `_frequency` (1 Mb bins, % gained/lost), `_gene_frequency`, `_genes`. |
| "Copy number of gene X (e.g. ERBB2, MYC, CDKN2A)" | same call with `genes: ['ERBB2']` and the gene table; `boxplot` of the gene's log2 by subtype, `bar` of % amplified per group. |
| "Plot the profile of one tumour" | `genome_track` (chrom, start, end, y = log2, kind segments, color = call); `region: 'chr17:30-45'` zooms, `mark` labels genes. |
| "Gain/loss frequency across the cohort" | `genome_track` on `results.<name>_frequency` with y = pct_gain, y2 = pct_loss (mirrored areas). |
| "Is FGA different between subtypes?" | `compare_groups` on `results.<name>_samples`. |

## Pitfalls
- log2 thresholds assume diploid, pure tumours; low purity shrinks every ratio towards 0. Ask for purity if known.
- A female sample against a male reference shows a false X gain and Y deep deletion; exclude sex chromosomes or say so.
- Arm-level events dominate frequency plots; focal amplicons (ERBB2, MYC, CCND1) need gene-level calls.
