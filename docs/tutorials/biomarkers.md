# Biomarkers and diagnostics

<a id="bm-roc"></a>
## How well do CSF tau and amyloid detect cognitive impairment?

Group comparisons, ROC curves with AUCs and optimal cut-offs, and a combined logistic model.

**Data:** Alzheimer's disease CSF biomarkers (Knight ADRC) (~0.8 MB download). Cerebrospinal-fluid measurements of tau, phospho-tau, amyloid-beta 42 and 120+ other proteins in 333 people: 91 with very mild or mild cognitive impairment and 242 cognitively normal controls, plus age, sex and APOE genotype (all protein values log-transformed).  
**Source:** Craig-Schapiro et al., PLoS ONE 2011;6:e18850 (via AppliedPredictiveModeling / NeuroDataSets). **Licence:** GPL-2 (NeuroDataSets R package). [More](https://cran.r-project.org/package=AppliedPredictiveModeling)

**You will learn:** ROC, AUC and Youden's cut-off; sensitivity vs specificity; combining markers.

```bash
bioharness tutorial bm-roc
```

1. **Ask:** "Compare tau, p_tau and Ab_42 between impaired and control participants as box plots."

   **Expect:** Tau and p-tau are higher, and amyloid-beta 42 is lower, in impaired participants.

   ![How well do CSF tau and amyloid detect cognitive impairment?, step 1](../img/tutorials/bm-roc-1.png)

2. **Ask:** "ROC curves for tau, p_tau and Ab_42 for detecting impairment; which is best?"

   **Expect:** All three discriminate moderately: tau AUC ~0.78, Ab_42 ~0.76, p_tau ~0.72. Each comes with its Youden cut-off, sensitivity and specificity.

   ![How well do CSF tau and amyloid detect cognitive impairment?, step 2](../img/tutorials/bm-roc-2.png)

3. **Ask:** "In a logistic model with tau, Ab_42 and APOE4 carrier status together, which ones matter?"

   **Expect:** Tau (odds ratio ~5.6 per log unit, p ~2e-8) and Ab_42 (OR ~0.61, p ~4e-6) are independent predictors; APOE4 carrier status adds little once both are in the model (p ~0.2).
