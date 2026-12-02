# Proteomics

<a id="prot-subtypes"></a>
## Which proteins separate basal from luminal breast tumours?

PCA of the proteome by subtype, a moderated t-test with a volcano plot, and a single-protein check.

**Data:** CPTAC breast cancer proteome (TMT mass spectrometry) (~8.9 MB download). Global proteome of 122 breast tumours from the Clinical Proteomic Tumor Analysis Consortium: ~9,700 proteins quantified by TMT-11 mass spectrometry, as log2 ratios to a common reference, with PAM50 subtype, receptor status and ERBB2 amplification.  
**Source:** Krug et al., Cell 2020;183:1436 (CPTAC); via cBioPortal datahub brca_cptac_2020. **Licence:** CPTAC data: public, no restrictions (cite the consortium); datahub ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_cptac_2020)

**You will learn:** working with TMT log ratios (no further log); moderated t-tests and FDR; PCA by subtype.

```bash
bioharness tutorial prot-subtypes
```

1. **Ask:** "PCA of the proteome coloured by PAM50 subtype (1,000 most variable proteins)."

   **Expect:** Basal tumours separate from luminal A/B along PC1 (16% of variance).

   ![Which proteins separate basal from luminal breast tumours?, step 1](../img/tutorials/prot-subtypes-1.png)

2. **Ask:** "Compare basal vs luminal A tumours protein by protein; save as basal_vs_luma."

   **Expect:** 29 basal vs 57 luminal A tumours: ~4,800 of 9,700 proteins differ at FDR < 5%. Down in basal: the luminal programme (FOXA1, GATA3, SPDEF, MLPH, MAPT, INPP4B); up: proliferation proteins (TRIP13, ANLN, KIF2C, NCAPG).

3. **Ask:** "Volcano plot of that comparison, labelling ESR1, GATA3, FOXA1 and FOXC1."

   **Expect:** Luminal transcription factors sit far left, basal markers far right.

   ![Which proteins separate basal from luminal breast tumours?, step 3](../img/tutorials/prot-subtypes-3.png)

4. **Ask:** "Box plot of ERBB2 protein by clinical HER2 status."

   **Expect:** HER2-positive tumours (13) have far more ERBB2 protein than negative ones (82); the 8 equivocal cases mostly look negative at the protein level (Kruskal-Wallis p ~1e-7).

   ![Which proteins separate basal from luminal breast tumours?, step 4](../img/tutorials/prot-subtypes-4.png)
