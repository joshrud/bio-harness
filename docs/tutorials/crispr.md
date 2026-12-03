# CRISPR screens

<a id="crispr-essential"></a>
## Find essential genes in a CRISPR knockout screen

Screen QC, MAGeCK-style hit calling (final vs initial), a rank plot and a guide-level look at one hit.

**Data:** Genome-wide CRISPR knockout screen in leukaemia cells (subset) (~0.4 MB download). Guide read counts from the Wang et al. 2014 knockout screen in HL-60 and KBM-7 cells, before (initial) and after (final) ~2 weeks of growth: guides against essential genes drop out. This is the 10,000-guide subset that ships as the MAGeCK demo.  
**Source:** Wang et al., Science 2014;343:80; Li et al., Genome Biology 2014 (MAGeCK demo data). **Licence:** BSD-3-Clause (MAGeCK). [More](https://sourceforge.net/projects/mageck/)

**You will learn:** read-count QC (zeros, Gini); guide fold changes and robust rank aggregation; essential-gene dropout.

```bash
bioharness tutorial crispr-essential
```

1. **Ask:** "Find genes whose guides drop out between the initial and final time points (both cell lines as replicates); save as screen."

   **Expect:** 9,973 guides for 1,000 genes (the demo covers gene names A-C only). 60 genes are depleted at FDR < 10%, led by core-essential genes such as the anaphase-promoting complex (ANAPC2, ANAPC4), BUB3, BUD31 and ARL2; nothing is enriched.

2. **Ask:** "Rank plot of gene fold changes, labelling the top 10 depleted genes."

   **Expect:** Most genes sit near zero, with a tail of strongly depleted essential genes.

   ![Find essential genes in a CRISPR knockout screen, step 2](../img/tutorials/crispr-essential-2.png)

3. **Ask:** "Show the screen QC table: reads, zero-count guides and Gini index per sample."

   **Expect:** All four samples have < 1% zero-count guides and Gini ~0.34-0.37; the final samples were sequenced ~2.5x deeper, which the size factors correct.
