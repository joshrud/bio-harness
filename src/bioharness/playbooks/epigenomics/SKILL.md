---
name: epigenomics
description: "ChIP-seq, ATAC-seq, CUT&RUN and DNA methylation: peaks from BED/narrowPeak, differential binding/accessibility, methylation beta values, peak annotation summaries."
---
# Epigenomics

- Peaks (`.bed`, `.narrowPeak`, `.broadPeak`) -> chrom, start, end, name, score, signal_value, p/q values (-log10), width.
- Coverage (`.bedGraph`) -> chrom, start, end, value. bigWig is not read; ask for bedGraph or summary tables.
- Peak count matrices (DiffBind/featureCounts on consensus peaks) -> treat like RNA-seq counts.
- Methylation: beta-value matrices (0-1) per CpG x sample, or Bismark coverage files (TSV).

| Question | Do this |
|---|---|
| "How many peaks per sample / widths" | SQL counts; `bar`, `histogram` of width (log x). |
| "Differential peaks" | consensus peak counts -> `differential_features` (DESeq2), `volcano`. |
| "Differential methylation" | `differential_features` on M-values (`log2(beta/(1-beta))`, compute in SQL) with method moderated_t; report delta-beta (difference in mean beta) as effect size. |
| "Peaks near gene X" | join peaks to a GTF table (genes) on chrom and distance; or use the annotation columns already present (HOMER/ChIPseeker outputs). |
| "Overlap between samples" | interval join in SQL (`a.chrom = b.chrom AND a.start < b.end AND b.start < a.end`). |

BED is 0-based half-open (start excluded in 1-based terms); GTF/GFF are 1-based closed. Peak calling and motif analysis are upstream (MACS2, HOMER).
