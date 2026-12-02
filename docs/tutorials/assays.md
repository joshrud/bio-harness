# Lab assays (dose-response, ELISA, qPCR)

<a id="assay-ic50"></a>
## Fit a dose-response curve and compare potencies

A 4-parameter logistic fit with its EC50, then two compounds compared on one plot with an F test.

**Data:** Dose-response: ferulic acid on ryegrass, and two herbicides on white mustard (~0.1 MB download). Two classic dose-response experiments from the drc package: perennial ryegrass root length at 7 concentrations of ferulic acid (24 pots), and white mustard (Sinapis alba) dry matter under increasing doses of glyphosate or bentazone (68 pots).  
**Source:** Inderjit et al. 2002 (ryegrass); Christensen et al. 2003 (S. alba); Ritz et al., PLoS ONE 2015 (drc). **Licence:** GPL-2 (R drc package). [More](https://cran.r-project.org/package=drc)

**You will learn:** 4PL curves: top, bottom, Hill slope, EC50; comparing EC50s between compounds.

```bash
bioharness tutorial assay-ic50
```

1. **Ask:** "Fit a dose-response curve of root length against ferulic acid and report the EC50."

   **Expect:** The 4PL fit gives an EC50 of ~3.06 mM (95% CI 2.7-3.5), with root length falling from ~7.8 cm to ~0.5 cm (R2 0.98).

2. **Ask:** "Plot it with the fitted curve."

   **Expect:** A sigmoid falling between 1 and 10 mM.

   ![Fit a dose-response curve and compare potencies, step 2](../img/tutorials/assay-ic50-2.png)

3. **Ask:** "Compare glyphosate and bentazone on white mustard: fit both, test whether the EC50s differ, and plot both curves."

   **Expect:** Bentazone is about twice as potent: EC50 ~29 g/ha vs ~62 g/ha for glyphosate.

   ![Fit a dose-response curve and compare potencies, step 3](../img/tutorials/assay-ic50-3.png)

<a id="assay-elisa"></a>
## ELISA: standard curve and back-calculated concentrations

Fit a 4PL standard curve, read unknowns off it, and check run-to-run variation.

**Data:** ELISA standard curves for recombinant DNase in rat serum (~0.1 MB download). An ELISA developed for recombinant DNase: 11 assay runs, each with 8 standard concentrations (0.05-12.5 ng/mL) in duplicate. Run 11 is presented as unknown samples so you can back-calculate their concentrations and compare with the truth.  
**Source:** Davidian & Giltinan (1995), Nonlinear Models for Repeated Measurement Data; R datasets::DNase. **Licence:** GPL-2 (R datasets). [More](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/DNase.html)

**You will learn:** 4PL vs linear standard curves; back-calculation and its working range; plate-to-plate variation.

```bash
bioharness tutorial assay-elisa
```

1. **Ask:** "Fit a 4PL standard curve to the standards of run 1 and plot it."

   **Expect:** A tight sigmoid across 0.05-12.5 ng/mL (R2 0.999).

   ![ELISA: standard curve and back-calculated concentrations, step 1](../img/tutorials/assay-elisa-1.png)

2. **Ask:** "Use run 10's standards to calculate the concentrations of the unknown samples (role = sample); save as dnase_conc."

   **Expect:** 8 samples back-calculated. The 6 inside the curve's range land within ~10% of the true values (0.19 vs 0.20, 1.54 vs 1.56, 6.4 vs 6.25 ng/mL); the lowest and highest are flagged as out of range and should be re-run at another dilution.

3. **Ask:** "Fit a separate curve for each of runs 1-10. How much do the curves vary between runs?"

   **Expect:** All 10 fits have R2 > 0.99; the inflection point drifts between ~3.7 and ~5 ng/mL and the top between ~2.2 and ~2.7 OD, which is why every plate needs its own standards.

<a id="assay-qpcr"></a>
## qPCR fold change with the 2^-ddCt method

Relative expression of c-myc in kidney vs brain, normalised to GAPDH.

**Data:** qPCR: c-myc expression in kidney vs brain (~0.1 MB download). Ct values for c-myc and the reference gene GAPDH in brain and kidney (6 replicate wells each), the worked example of Livak & Schmittgen's 2^-ddCt paper, as shipped with the pcr package.  
**Source:** Livak & Schmittgen, Methods 2001;25:402; Ahmed & Kim, PeerJ 2018 (pcr package). **Licence:** GPL-3 (pcr package). [More](https://github.com/MahShaaban/pcr)

**You will learn:** dCt and ddCt; choosing a calibrator and a reference gene; replicate QC.

```bash
bioharness tutorial assay-qpcr
```

1. **Ask:** "Calculate the fold change of c_myc in kidney vs brain, normalised to GAPDH."

   **Expect:** dCt (c-myc minus GAPDH) is 6.9 in brain and 4.4 in kidney, so ddCt = -2.5 and c-myc is ~5.6-fold higher in kidney.

2. **Ask:** "Box plot of the raw Ct values per gene and tissue."

   **Expect:** GAPDH Ct is similar in both tissues (~23); c-myc comes up ~3.5 cycles earlier in kidney (27 vs 30.5).

   ![qPCR fold change with the 2^-ddCt method, step 2](../img/tutorials/assay-qpcr-2.png)
