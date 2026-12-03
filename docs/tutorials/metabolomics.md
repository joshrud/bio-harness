# Metabolomics

<a id="metab-case-control"></a>
## Which plasma metabolites differ in breast cancer?

Log-transform, test every metabolite, show a volcano and a PCA, then check the best one as a biomarker.

**Data:** Plasma metabolomics: breast cancer vs healthy controls (~0.6 MB download). Targeted LC-MS measurements of 227 plasma metabolites in 126 breast cancer patients and 81 healthy women (relative abundances), as distributed with the lilikoi package.  
**Source:** Fang et al., GigaScience 2018 (lilikoi); data from Huang et al., Clin Cancer Res 2016. **Licence:** GPL-2 (lilikoi R package). [More](https://cran.r-project.org/package=lilikoi)

**You will learn:** log-transforming intensities; multiple testing; PCA score plots; from hit to biomarker (ROC).

```bash
bioharness tutorial metab-case-control
```

1. **Ask:** "Compare every metabolite between cancer and normal; save as metab_de."

   **Expect:** 84 of 227 metabolites differ at FDR < 5% after log2 transformation. Lower in cancer: glycerol-3-phosphate, glutamate, aspartate, pentosidine; higher: hypotaurine, asparagine, cysteine.

2. **Ask:** "Volcano plot with the top 10 labelled."

   **Expect:** Ten metabolites change more than 2-fold: glycerol-3-phosphate, glutamate and pentosidine down; hypotaurine and asparagine up.

   ![Which plasma metabolites differ in breast cancer?, step 2](../img/tutorials/metab-case-control-2.png)

3. **Ask:** "PCA of log-scaled metabolite profiles coloured by diagnosis."

   **Expect:** Cancer and normal samples overlap: no single component dominates (PC1 ~9%), so the differences are spread over many metabolites.

   ![Which plasma metabolites differ in breast cancer?, step 3](../img/tutorials/metab-case-control-3.png)
