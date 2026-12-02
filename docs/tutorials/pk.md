# Pharmacokinetics (PK)

<a id="pk-nca"></a>
## Non-compartmental PK analysis of oral theophylline

Concentration-time profiles, then Cmax, Tmax, AUC, half-life and clearance per subject.

**Data:** Theophylline: oral PK in 12 volunteers (~0.1 MB download). Plasma theophylline concentrations over 24 h after a single oral dose in 12 subjects (Boeckmann et al.).  
**Source:** Boeckmann, Sheiner & Beal, NONMEM Users Guide Part V (1994); R datasets::Theoph. **Licence:** GPL-2 (R datasets). [More](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Theoph.html)

**You will learn:** spaghetti and mean PK plots; NCA parameters and lambda_z; between-subject variability.

```bash
bioharness tutorial pk-nca
```

1. **Ask:** "Plot concentration over time for every subject, with the mean, on a log scale."

   **Expect:** Rapid absorption (peak at 1-2 h) then a roughly log-linear decline.

   ![Non-compartmental PK analysis of oral theophylline, step 1](../img/tutorials/pk-nca-1.png)

2. **Ask:** "Run a non-compartmental analysis and save as theo_nca."

   **Expect:** 12 subjects: mean Cmax ~8.8 mg/L (median Tmax ~1.1 h), median half-life ~7.7 h, median AUC0-inf ~104 h*mg/L, CL/F ~2.8 L/h. Subject 1 is flagged: >20% of its AUC is extrapolated.

3. **Ask:** "Which subject has the longest half-life? Show the NCA table sorted by half-life."

   **Expect:** Half-lives range from ~6.3 to ~9.4 h, except subject 1 (~14 h, from only 3 terminal points and 31% extrapolated AUC, so treat it with caution).

<a id="pk-adpc"></a>
## PK by dose group from an ADPC dataset

Mean concentration-time profiles of xanomeline by dose, then NCA and dose proportionality.

**Data:** CDISC pilot study: xanomeline patch in Alzheimer's disease (ADaM) (~5.1 MB download). The public CDISC SDTM/ADaM pilot study, rebuilt as ADaM by the pharmaverse admiral team: 254 patients randomised to placebo, low-dose or high-dose xanomeline transdermal patch. ADSL (subjects), ADAE (adverse events) and ADPC (plasma concentrations).  
**Source:** CDISC SDTM/ADaM Pilot Project; pharmaverseadam R package (pharmaverse). **Licence:** Apache-2.0 (pharmaverseadam). [More](https://pharmaverse.github.io/pharmaverseadam/)

**You will learn:** filtering ADPC (analysis flag, visit); NCA by dose group; is exposure dose-proportional?.

```bash
bioharness tutorial pk-adpc
```

1. **Ask:** "Plot mean xanomeline concentration over the first day by arm (active arms only)."

   **Expect:** Both arms peak at ~3 h and look almost identical.

   ![PK by dose group from an ADPC dataset, step 1](../img/tutorials/pk-adpc-1.png)

2. **Ask:** "Run NCA on the first 24 h for each subject, summarised by arm; save as xan_nca. Is exposure dose-proportional?"

   **Expect:** No: Cmax (~27 ug/mL) and AUC (~90 h*ug/mL) are the same in both arms, half-life ~1.9 h. The pharmaverse ADPC is simulated for teaching and does not scale with dose, a useful reminder to sanity check example data.
