---
name: biomarkers
description: "Translational biomarker and diagnostic analyses: ROC/AUC and cut-offs, association of a marker with response or survival, correlation between assays, method agreement (Bland-Altman), panels with many markers."
---
# Biomarkers and diagnostics

| Question | Do this |
|---|---|
| "Does the marker predict response?" | `boxplot` by responder + `compare_groups`; `roc` analysis (AUC with CI, Youden cut-off, sensitivity/specificity/PPV/NPV); `roc` template. Many markers: long format with `marker`. |
| "Is it prognostic for survival?" | dichotomise at a pre-specified cut-off (or median: say it's data-driven) and `kaplan_meier`; better: `survival` with the continuous marker as a covariate (HR per unit or per SD). |
| "Is it predictive (treatment interaction)?" | Cox/regression with arm x marker interaction. |
| "Do two assays agree?" | `agreement` (Bland-Altman, Lin's CCC) and `bland_altman` template; `correlation` is not agreement. |
| "Correlation between markers" | `correlation` with `columns` (matrix, BH) and `heatmap`. |
| "Panel of 92 Olink proteins vs outcome" | `differential_features` or `compare_groups` with `by: Assay`, BH across markers. |

Pre-specified vs data-driven cut-offs must be labelled; optimistic AUCs from the same data used to pick the cut-off need validation.
