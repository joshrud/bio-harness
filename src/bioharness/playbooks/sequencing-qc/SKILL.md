---
name: sequencing-qc
description: "Sequencing run and library QC: MultiQC/FastQC metrics, read counts, GC, duplication, mapping rates, FASTA/FASTQ summaries, assembly statistics."
---
# Sequencing QC

- MultiQC `multiqc_data/multiqc_general_stats.txt` and module tables are TSVs: one row per sample.
- FASTA -> id, length, gc_percent, n_count (notes give N50 and total length); FASTQ -> per-read length, GC, mean quality, Q30 fraction (first 200k reads).

| Question | Do this |
|---|---|
| "Which samples failed?" | `bar` of total reads / % mapped / % duplicates per sample with a threshold line; list samples below thresholds. |
| "Read quality" | `histogram` of mean_quality; Q30 fraction by sample. |
| "Assembly stats" | N50, total length, contig count from the FASTA notes or SQL; `histogram` of contig length (log x). |
| "GC bias / contamination" | `histogram` of gc_percent (bimodal suggests contamination). |
