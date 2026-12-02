# Sequencing QC

<a id="seq-qc"></a>
## Is my sequencing run any good?

Per-file read counts, quality and GC distributions, and the share of reads below Q30.

**Data:** FASTQ reads from a yeast RNA-seq run (nf-core test data) (~6.6 MB download). 50,000-read subsets of paired-end RNA-seq runs from Saccharomyces cerevisiae (GEO GSE110004), used by nf-core to test its pipelines: read 1 and read 2 of one run, and read 1 of another.  
**Source:** nf-core/test-datasets (rnaseq branch); Ewels et al., Nat Biotechnol 2020. **Licence:** MIT (nf-core/test-datasets). [More](https://github.com/nf-core/test-datasets/tree/rnaseq)

**You will learn:** what Q30 means; read 1 vs read 2 quality; GC content as a contamination check.

```bash
bioharness tutorial seq-qc
```

1. **Ask:** "For each FASTQ file give the number of reads, mean length, mean quality, % of bases >= Q30 and mean GC."

   **Expect:** 50,000 reads per file, 101 bp, mean Phred quality ~35 with 90-92% of bases at Q30 or better; GC ~40%, typical of yeast transcripts. Read 2 is a touch worse than read 1, as usual.

2. **Ask:** "Histogram of per-read mean quality, coloured by file."

   **Expect:** All three files peak around Q36-37 (median) with a thin tail of poor reads.

   ![Is my sequencing run any good?, step 2](../img/tutorials/seq-qc-2.png)

3. **Ask:** "Histogram of per-read GC content for read 1 of run 70."

   **Expect:** A single smooth peak near 40% (median 40.6%): no sign of a second, contaminating organism.

   ![Is my sequencing run any good?, step 3](../img/tutorials/seq-qc-3.png)
