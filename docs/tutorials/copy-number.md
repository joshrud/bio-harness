# Copy number (CNV)

<a id="cnv-call"></a>
## Call gains, losses and amplifications from segments

Turn log2 segment means into copy-number calls for 1,080 breast tumours, then see which genes are most often amplified or deleted.

**Data:** TCGA breast cancer copy number (PanCancer Atlas) (~15.5 MB download). Copy-number segments for 1,080 breast tumours from The Cancer Genome Atlas (Affymetrix SNP6, hg19), with PAM50 subtype, age, stage and survival, and a table of gene positions. Segment means are log2(tumour / normal) ratios; nothing is called yet.  
**Source:** The Cancer Genome Atlas Network, PanCancer Atlas (Hoadley et al., Cell 2018), via the cBioPortal datahub; hg19 gene positions from UCSC refFlat (Illumina iGenomes). **Licence:** TCGA open-access data (no restrictions); cBioPortal datahub files under ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_tcga_pan_can_atlas_2018)

**You will learn:** log2 ratio -> copies (2 x 2^log2) and why purity matters; gain/loss/amplification thresholds; gene-level calls from segments.

```bash
bioharness tutorial cnv-call
```

1. **Ask:** "Call copy number for every tumour from the segment file, with gene-level calls for ERBB2, MYC, CCND1, FGFR1, MDM2, PTEN, CDKN2A, RB1, TP53 and MAP2K4. Save as brca_cn."

   **Expect:** 1,068 tumours with segments. Most often amplified: MYC (~18%), CCND1 (~16%), FGFR1 and ERBB2 (~11% each). TP53 and MAP2K4 (17p) are lost in about half of tumours, RB1 in ~40%.

2. **Ask:** "Bar chart of the percentage of tumours with each gene amplified."

   **Expect:** MYC, CCND1 and ERBB2 lead; tumour suppressors (PTEN, RB1, CDKN2A) are rarely amplified.

   ![Call gains, losses and amplifications from segments, step 2](../img/tutorials/cnv-call-2.png)

3. **Ask:** "How does the fraction of genome altered differ by PAM50 subtype? Box plot and test."

   **Expect:** Basal and luminal B tumours have the most altered genomes, luminal A and normal-like the least (Kruskal-Wallis p << 0.001).

   ![Call gains, losses and amplifications from segments, step 3](../img/tutorials/cnv-call-3.png)

<a id="cnv-gene"></a>
## Plot copy number for one gene (ERBB2/HER2)

Ask for a single gene's copy number across all tumours and relate it to the HER2 subtype.

**Data:** TCGA breast cancer copy number (PanCancer Atlas) (~15.5 MB download). Copy-number segments for 1,080 breast tumours from The Cancer Genome Atlas (Affymetrix SNP6, hg19), with PAM50 subtype, age, stage and survival, and a table of gene positions. Segment means are log2(tumour / normal) ratios; nothing is called yet.  
**Source:** The Cancer Genome Atlas Network, PanCancer Atlas (Hoadley et al., Cell 2018), via the cBioPortal datahub; hg19 gene positions from UCSC refFlat (Illumina iGenomes). **Licence:** TCGA open-access data (no restrictions); cBioPortal datahub files under ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_tcga_pan_can_atlas_2018)

**You will learn:** gene-level copy number from overlapping segments; comparing a gene across subtypes.

```bash
bioharness tutorial cnv-gene
```

1. **Ask:** "Call copy number for ERBB2 in every tumour and save it as erbb2_cn."

   **Expect:** About 11% of tumours (119 of 1,068) carry an ERBB2 amplification.

2. **Ask:** "Plot ERBB2 copy number (log2) by PAM50 subtype."

   **Expect:** The Her2 subtype stands far above the rest (median log2 well above 0.8, i.e. amplified); the other subtypes sit near 0.

   ![Plot copy number for one gene (ERBB2/HER2), step 2](../img/tutorials/cnv-gene-2.png)

3. **Ask:** "What share of each subtype is ERBB2-amplified?"

   **Expect:** About 70% of Her2-subtype tumours are amplified, against 12% of luminal B and under 10% of the rest.

4. **Ask:** "Zoom into chromosome 17 for the tumour with the highest ERBB2 copy number and mark ERBB2."

   **Expect:** A narrow high-level peak at 17q12 (~37.8 Mb) on an otherwise flat chromosome: a focal amplicon.

   ![Plot copy number for one gene (ERBB2/HER2), step 4](../img/tutorials/cnv-gene-4.png)

<a id="cnv-landscape"></a>
## Genome-wide gain and loss frequencies

See the recurrent arm-level changes of breast cancer across 1,080 tumours in one picture.

**Data:** TCGA breast cancer copy number (PanCancer Atlas) (~15.5 MB download). Copy-number segments for 1,080 breast tumours from The Cancer Genome Atlas (Affymetrix SNP6, hg19), with PAM50 subtype, age, stage and survival, and a table of gene positions. Segment means are log2(tumour / normal) ratios; nothing is called yet.  
**Source:** The Cancer Genome Atlas Network, PanCancer Atlas (Hoadley et al., Cell 2018), via the cBioPortal datahub; hg19 gene positions from UCSC refFlat (Illumina iGenomes). **Licence:** TCGA open-access data (no restrictions); cBioPortal datahub files under ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_tcga_pan_can_atlas_2018)

**You will learn:** frequency plots; recurrent arm-level events (1q gain, 16q loss, 8q gain).

```bash
bioharness tutorial cnv-landscape
```

1. **Ask:** "Call copy number for all tumours (save as brca_cn) and plot how often each part of the genome is gained or lost."

   **Expect:** Gains of 1q and 8q in more than half of tumours, loss of 16q, 8p and 17p: the classic breast-cancer landscape.

   ![Genome-wide gain and loss frequencies, step 1](../img/tutorials/cnv-landscape-1.png)

2. **Ask:** "Which regions are gained or lost most often?"

   **Expect:** 1q is gained in ~65% of tumours; 16q (~55%) and 8p (~45%) are the most often lost.

<a id="cnv-bins"></a>
## Call copy number from raw bins (segmentation)

Start from CNVkit bin-level log2 ratios of one tumour, segment them, call each segment and look up specific genes.

**Data:** One tumour's raw copy-ratio bins (CNVkit example) (~5.9 MB download). Bin-level log2 copy ratios for a tumour sample sequenced with a hybrid-capture panel, as written by CNVkit (targets named by gene, plus 'Background' off-target bins). It is the raw input to copy-number calling: nothing is segmented or called yet.  
**Source:** CNVkit test data (Talevich et al., PLoS Comput Biol 2016), file test/formats/p2-20_1.cnr. **Licence:** Apache-2.0 (CNVkit repository). [More](https://github.com/etal/cnvkit)

**You will learn:** segmentation of noisy bins; weights for off-target bins; plotting bins with segments on top.

```bash
bioharness tutorial cnv-bins
```

1. **Ask:** "Segment the tumour bins and call copy number; save as tumour_cn. Also give me the calls for EGFR, CDKN2A, PTEN, MYC and ERBB2."

   **Expect:** 19,089 bins collapse to about 45 segments. CDKN2A and PTEN sit in single-copy losses (log2 ~ -0.28, ~1.6 copies); EGFR, MYC and ERBB2 are neutral. chrX reads as a gain and chrY as a deep deletion: this is a female tumour against a male reference, not a real change.

2. **Ask:** "Plot the genome-wide profile: bins as grey points and segments coloured by call."

   **Expect:** Points scatter around each segment; gained and lost segments stand out in colour.

   ![Call copy number from raw bins (segmentation), step 2](../img/tutorials/cnv-bins-2.png)

3. **Ask:** "Which segments are called as gains or losses, and how long are they?"

   **Expect:** Whole-arm single-copy losses on 10, 14, 11q, 9p and 1p, a small gain on 7p (around EGFR's neighbourhood), plus the sex-chromosome artefacts.
