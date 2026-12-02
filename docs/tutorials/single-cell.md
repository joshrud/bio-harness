# Single-cell RNA-seq

<a id="sc-qc"></a>
## Quality control: which cells are good?

Compute per-cell QC metrics on raw 10x counts, see the distributions and drop dying or empty cells.

**Data:** 10x Genomics PBMC 3k (single-cell RNA-seq) (~7.6 MB download). 2,700 peripheral blood mononuclear cells from one healthy donor, sequenced on the 10x Chromium v1. Raw UMI counts as an .h5ad file. It is the dataset of the Seurat and scanpy tutorials, so the cell types are well known: T, NK and B cells, two kinds of monocyte, dendritic cells and platelets.  
**Source:** 10x Genomics, '3k PBMCs from a Healthy Donor' (Cell Ranger 1.1.0). **Licence:** CC BY 4.0 (10x Genomics datasets). [More](https://www.10xgenomics.com/datasets/3-k-pbm-cs-from-a-healthy-donor-1-standard-1-1-0)

**You will learn:** genes per cell, UMIs per cell and % mitochondrial reads; MAD-based outlier thresholds; violin and scatter QC plots.

```bash
bioharness tutorial sc-qc
```

1. **Ask:** "Run single-cell QC on the PBMC counts and tell me how many cells fail. Save it as pbmc_qc."

   **Expect:** 2,700 cells; about 100 (4%) fail, almost all for high mitochondrial reads (MAD cut-off ~4.4%). Median ~2,200 UMIs and ~820 genes per cell.

2. **Ask:** "Show violin plots of genes per cell, UMIs per cell and percent mito."

   **Expect:** Three violins (or one per metric). Most cells sit at 500-1,500 genes and under 5% mito, with a tail of high-mito cells.

   ![Quality control: which cells are good?, step 2](../img/tutorials/sc-qc-2.png)

3. **Ask:** "Scatter UMIs against genes per cell, coloured by percent mito."

   **Expect:** A tight curve: genes rise with UMIs. High-mito cells cluster at low genes per cell (damaged cells).

   ![Quality control: which cells are good?, step 3](../img/tutorials/sc-qc-3.png)

4. **Ask:** "Which thresholds did you use, and what would change with a hard 5% mito cut-off?"

   **Expect:** MAD thresholds from the summary (counts/genes within 5 MADs, mito within 3 MADs and <= 20%); a 5% cut-off removes a few dozen more cells.

<a id="sc-doublets"></a>
## Find doublets, and check them against a known answer

Score every droplet with Scrublet, then use the human/mouse mix to see how many real doublets it caught.

**Data:** 10x Genomics human/mouse cell mix (doublet ground truth) (~45.3 MB download). A 1:1 mix of human HEK293T and mouse NIH3T3 cells (10x Chromium v3, ~5,000 cells); 1,500 cells are kept. Each droplet's reads are counted against both genomes, so a droplet holding a human and a mouse cell (a doublet) shows up with both kinds of reads. That gives a real answer key for doublet detection. Gene names start with hg19_ or mm10_.  
**Source:** 10x Genomics, '5k 1:1 Mixture of Fresh Frozen Human (HEK293T) and Mouse (NIH3T3) Cells' (v3 chemistry). **Licence:** CC BY 4.0 (10x Genomics datasets). [More](https://www.10xgenomics.com/datasets/5-k-1-1-mixture-of-fresh-frozen-human-hek-293-t-and-mouse-nih-3-t-3-cells-v-3-chemistry-3-standard-3-0-0)

**You will learn:** simulated-doublet scores; how to pick and sanity-check a threshold; why homotypic doublets are invisible.

```bash
bioharness tutorial sc-doublets
```

1. **Ask:** "Find doublets in the barnyard data and save the result as barnyard_doublets."

   **Expect:** About 50 of the 1,500 droplets (3%) are flagged, with the threshold set automatically between the two modes of the simulated-doublet scores.

2. **Ask:** "Histogram of doublet scores."

   **Expect:** Most droplets score low; a second bump of high scores holds the doublets.

   ![Find doublets, and check them against a known answer, step 2](../img/tutorials/sc-doublets-2.png)

3. **Ask:** "How many of the predicted doublets are really mixed human+mouse droplets? Make a table and a bar chart."

   **Expect:** 82 droplets are mixed human+mouse. Roughly 4 in 5 flagged droplets are mixed, and about half of the mixed droplets are caught; pure human or mouse droplets are rarely flagged.

4. **Ask:** "Box plot of doublet score by species call."

   **Expect:** Mixed (known doublet) droplets score far higher than pure human or mouse droplets.

   ![Find doublets, and check them against a known answer, step 4](../img/tutorials/sc-doublets-4.png)

<a id="sc-umap"></a>
## Cluster cells and plot a UMAP

Go from raw counts to clusters, a UMAP and named cell types, using only the cells that passed QC.

**Data:** 10x Genomics PBMC 3k (single-cell RNA-seq) (~7.6 MB download). 2,700 peripheral blood mononuclear cells from one healthy donor, sequenced on the 10x Chromium v1. Raw UMI counts as an .h5ad file. It is the dataset of the Seurat and scanpy tutorials, so the cell types are well known: T, NK and B cells, two kinds of monocyte, dendritic cells and platelets.  
**Source:** 10x Genomics, '3k PBMCs from a Healthy Donor' (Cell Ranger 1.1.0). **Licence:** CC BY 4.0 (10x Genomics datasets). [More](https://www.10xgenomics.com/datasets/3-k-pbm-cs-from-a-healthy-donor-1-standard-1-1-0)

**You will learn:** normalisation, variable genes, PCA, Leiden clustering, UMAP; marker genes per cluster; labelling clusters with known markers.

```bash
bioharness tutorial sc-umap
```

1. **Ask:** "Run QC on the PBMC counts and save it as pbmc_qc."

   **Expect:** Same as the QC tutorial: about 2,650 cells pass.

2. **Ask:** "Cluster the cells that passed QC, make a UMAP, and label clusters with standard PBMC markers. Save it as pbmc_clusters."

   **Expect:** About 9 clusters on ~2,600 cells. Labels: CD4 T (largest, ~1,150 cells), CD14 monocytes, B, CD8 T, NK, FCGR3A monocytes, dendritic cells and platelets.

3. **Ask:** "UMAP coloured by cell type."

   **Expect:** Separated islands: T/NK cells together, monocytes and dendritic cells together, B cells apart.

   ![Cluster cells and plot a UMAP, step 3](../img/tutorials/sc-umap-3.png)

4. **Ask:** "Colour the UMAP by MS4A1 expression."

   **Expect:** MS4A1 (CD20) lights up only the B-cell island.

   ![Cluster cells and plot a UMAP, step 4](../img/tutorials/sc-umap-4.png)

5. **Ask:** "Dot plot of the classic markers by cell type."

   **Expect:** Each cell type lights up its own markers (CD3E in T cells, LYZ in monocytes, GNLY in NK ...).

   ![Cluster cells and plot a UMAP, step 5](../img/tutorials/sc-umap-5.png)

6. **Ask:** "What are the top marker genes of each cluster?"

   **Expect:** A table from the markers result, e.g. LYZ/S100A8 for monocytes, CD79A/MS4A1 for B cells, GNLY/NKG7 for NK cells.

<a id="sc-composition"></a>
## Cell-type proportions

After clustering, summarise what the sample is made of, as a pie chart and a table.

**Data:** 10x Genomics PBMC 3k (single-cell RNA-seq) (~7.6 MB download). 2,700 peripheral blood mononuclear cells from one healthy donor, sequenced on the 10x Chromium v1. Raw UMI counts as an .h5ad file. It is the dataset of the Seurat and scanpy tutorials, so the cell types are well known: T, NK and B cells, two kinds of monocyte, dendritic cells and platelets.  
**Source:** 10x Genomics, '3k PBMCs from a Healthy Donor' (Cell Ranger 1.1.0). **Licence:** CC BY 4.0 (10x Genomics datasets). [More](https://www.10xgenomics.com/datasets/3-k-pbm-cs-from-a-healthy-donor-1-standard-1-1-0)

**You will learn:** proportions from labelled cells; pie vs stacked bar.

```bash
bioharness tutorial sc-composition
```

1. **Ask:** "Run QC on the PBMC data (save as pbmc_qc), then cluster the passing cells with standard PBMC markers and save as pbmc_clusters."

   **Expect:** As in the UMAP tutorial.

2. **Ask:** "Pie chart of cell types in this donor."

   **Expect:** CD4 T cells are the largest slice (~44%), then CD14 monocytes, B, CD8 T, NK and FCGR3A monocytes; dendritic cells and platelets are tiny.

   ![Cell-type proportions, step 2](../img/tutorials/sc-composition-2.png)

3. **Ask:** "What percentage of cells is each type?"

   **Expect:** A table of counts and percentages summing to 100%.
