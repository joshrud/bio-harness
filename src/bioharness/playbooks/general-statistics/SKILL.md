---
name: general-statistics
description: "Choosing and reporting statistical tests for any lab or clinical data: which test for which design, paired vs independent, multiple testing, effect sizes, sample size. Read before any 'is it significant?' question."
---
# Choosing a test

| Design | Tool / method |
|---|---|
| numeric outcome, 2 independent groups | `compare_groups` (auto: Welch t if normal, else Mann-Whitney) |
| numeric outcome, 3+ groups | `compare_groups` (ANOVA / Welch ANOVA / Kruskal + Holm-adjusted pairwise; `reference` for each-vs-control) |
| same subjects measured repeatedly | `compare_groups` with `pair_id` (paired t / Wilcoxon / Friedman), or `regression` family `mixed` |
| adjust for covariates / several factors | `regression` (OLS; interactions with `*`) |
| binary outcome | `contingency` (2 categorical variables) or `regression` family `logistic` |
| counts per unit time | `regression` family `poisson` / `negbin` |
| time to event | `survival` |
| two numeric variables | `correlation` (Pearson linear, Spearman monotonic) |
| agreement between methods | `agreement` |
| many features (genes, proteins, taxa) | `differential_features` (BH FDR) |
| many tests already run | `adjust_pvalues` |
| planning | `power` |

## Reporting
- Always: n per group, the test and why, the effect size with CI, the (adjusted) p-value as computed.
- The biological replicate is the unit (mice, donors, patients), not wells or cells. Average technical replicates first.
- n < 3 per group: describe, don't test.
- Don't say "no effect" from p > 0.05; say the data don't show a difference and give the CI.
- Many comparisons -> adjust and say how.
