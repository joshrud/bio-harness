# Showcase: end-to-end test across domains

`bioharness demo --dataset showcase` creates synthetic data for every major domain, each with a planted
effect. This page records a plain-English test of the whole stack on that data (2026-12-02, Claude Code
headless with only the bio-harness MCP tools allowed and the bio-analyst prompt; no file or shell access).

| Question asked | What the assistant did | Planted truth | Answer |
|---|---|---|---|
| Does Drug X improve overall survival? Show the Kaplan-Meier curves and the hazard ratio. | `clinical-trials` playbook → `survival` (ITT, OS) → `kaplan_meier` | HR about 0.6-0.7, benefit concentrated in PD-L1 high | HR 0.67 (0.50-0.91), log-rank p = 0.0095, medians 13.4 vs 7.8 months, PH assumption checked |
| Which proteins change with treatment? Volcano plot please | `proteomics` playbook → UNPIVOT the wide LFQ table → `differential_features` (moderated t, median normalisation, batch covariate) → `volcano` | 20 changed proteins incl. 6 interferon genes | 16 at FDR < 0.05, all 6 interferon genes found and named as an IFN response; missing-value filtering explained |
| Fit the IL-6 ELISA standard curve and give me concentrations for every sample | `plate-assays` playbook → join plate read to plate map → `standard_curve` (4PL, blank-subtracted) → figure | one sample above the top standard | R² = 0.997, 36 samples quantified, SER-007 flagged above range, dilution assumption stated |
| Is the gut microbiome different in IBD patients vs controls? Diversity and a PCoA | `microbiome` playbook → stacked MetaPhlAn table → `diversity` → boxplot and `ordination` | IBD shifted to Proteobacteria, lower evenness | Shannon lower in IBD (p = 0.001), PERMANOVA R² = 0.30, p = 0.001, dispersion caveat |
| What percent of T cells are CD8+ in the stimulated vs unstimulated tubes? | `flow-cytometry` playbook → SQL gating on the stacked FCS events → `density2d` with quadrant gates | 45% vs 30% | 44.9/45.3% vs 29.7/29.4% per donor, gates and their sensitivity explained |

All five answers were correct, with no tool errors, at $0.54-0.74 per question. Two rough edges found and fixed
in the same PR: quadrant gates on `density2d` are now given in raw units (the assistant's first attempt passed raw
gates to transformed axes), and playbook names accept underscores.
