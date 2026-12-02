# General statistics for experiments

<a id="stats-factorial"></a>
## A two-factor experiment: dose and supplement

Box plots, pairwise tests within each dose, and a two-way model with interaction.

**Data:** Vitamin C and tooth growth in guinea pigs (~0.1 MB download). A 2x3 factorial experiment: 60 guinea pigs given vitamin C at 0.5, 1 or 2 mg/day as orange juice or ascorbic acid; outcome is odontoblast length.  
**Source:** Crampton, J Nutrition 1947;33:491; R datasets::ToothGrowth. **Licence:** GPL-2 (R datasets). [More](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/ToothGrowth.html)

**You will learn:** choosing a test; comparisons within strata; interaction terms.

```bash
bioharness tutorial stats-factorial
```

1. **Ask:** "Box plot of tooth length by dose, coloured by supplement."

   **Expect:** Length rises with dose for both; orange juice beats ascorbic acid at 0.5 and 1 mg but not at 2 mg.

   ![A two-factor experiment: dose and supplement, step 1](../img/tutorials/stats-factorial-1.png)

2. **Ask:** "Compare the two supplements separately at each dose."

   **Expect:** Welch t-tests: orange juice gives ~5-6 units longer teeth at 0.5 and 1 mg/day (p ~0.006 and ~0.001), and no difference at 2 mg/day (p ~0.96).

3. **Ask:** "Fit a two-way model of tooth length on supplement and dose with their interaction."

   **Expect:** R2 ~0.79. Dose has the largest effect (+18 at 2 mg vs 0.5 mg); orange juice adds ~5 at low dose, and the negative interaction at 2 mg/day (-5.3, p ~0.02) cancels that advantage.
