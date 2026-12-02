# Bulk RNA-seq

<a id="rna-de"></a>
## Differential expression from raw counts

Sample QC with PCA, DESeq2 with a batch covariate, a volcano and an MA plot.

**Data:** pasilla: RNA-seq after knocking down a splicing factor in fly cells (bundled with bio-harness). Gene-level read counts for 7 Drosophila S2-DRSC samples: 4 untreated and 3 treated with RNAi against pasilla (the fly NOVA1/2 homologue), sequenced as single-read or paired-end libraries. Ships with bio-harness, so nothing is downloaded.  
**Source:** Brooks et al., Genome Research 2011;21:193 (pasilla Bioconductor package). **Licence:** LGPL (pasilla data package); see demo/pasilla/NOTICE.md. [More](https://bioconductor.org/packages/pasilla/)

**You will learn:** library size and PCA for QC; adjusting for batch; reading volcano and MA plots.

```bash
bioharness tutorial rna-de
```

1. **Ask:** "PCA of the samples on log counts, coloured by condition with library type as shape."

   **Expect:** PC1 (53% of variance) and PC2 (20%) separate the samples by condition and by library type: the batch effect is real.

   ![Differential expression from raw counts, step 1](../img/tutorials/rna-de-1.png)

2. **Ask:** "Run DESeq2 for treated vs untreated, adjusting for library type; save as pasilla_de."

   **Expect:** 9,921 genes tested after filtering low counts; 1,112 change at FDR < 5% (509 up, 603 down). pasilla itself (FBgn0261552) is down ~3.6-fold (log2FC -1.87, padj ~1e-33).

3. **Ask:** "Volcano plot highlighting pasilla (FBgn0261552)."

   **Expect:** pasilla sits on the left among the most significant genes: the knockdown worked.

   ![Differential expression from raw counts, step 3](../img/tutorials/rna-de-3.png)

4. **Ask:** "MA plot of the same results."

   **Expect:** Significant genes span the expression range; low-count genes show the widest fold changes.

   ![Differential expression from raw counts, step 4](../img/tutorials/rna-de-4.png)
