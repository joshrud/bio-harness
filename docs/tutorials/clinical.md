# Clinical trials (efficacy and safety)

<a id="ct-survival"></a>
## Did adjuvant chemotherapy prolong survival?

Kaplan-Meier curves, log-rank test and Cox hazard ratios by arm, then adjusted for prognostic factors.

**Data:** Adjuvant chemotherapy for stage III colon cancer (~0.1 MB download). 929 patients with resected stage III colon cancer randomised to observation, levamisole, or levamisole + 5-fluorouracil (Laurie/Moertel trials). Time to recurrence and to death, with baseline characteristics. One row per patient.  
**Source:** Moertel et al., NEJM 1990;322:352 (data from the R survival package). **Licence:** LGPL (R survival package); trial data published for teaching. [More](https://stat.ethz.ch/R-manual/R-devel/library/survival/html/colon.html)

**You will learn:** Kaplan-Meier and the number at risk; hazard ratios; adjusting for covariates.

```bash
bioharness tutorial ct-survival
```

1. **Ask:** "Compare overall survival between the three arms, with Observation as the reference. Give 5-year survival rates (1826 days). Save as colon_os."

   **Expect:** 929 patients, 452 deaths. Levamisole + 5-FU cuts the hazard of death by about a third vs observation (HR ~0.69, p ~0.001); levamisole alone does nothing (HR ~0.97). Five-year survival is ~63% with Lev+5-FU vs ~51% with observation.

2. **Ask:** "Kaplan-Meier plot of overall survival by arm in years, with a risk table."

   **Expect:** The Lev+5-FU curve separates from the other two within the first two years and stays above.

   ![Did adjuvant chemotherapy prolong survival?, step 2](../img/tutorials/ct-survival-2.png)

3. **Ask:** "Same for time to recurrence. Is the effect bigger?"

   **Expect:** Yes: Lev+5-FU lowers the hazard of recurrence by ~40% (HR ~0.60, log-rank p ~ 1e-5); median time to recurrence is not reached on Lev+5-FU vs ~3.4 years on observation.

4. **Ask:** "Adjust the survival comparison for number of positive nodes, obstruction and tumour extent, and show the hazard ratios as a forest plot."

   **Expect:** The treatment effect holds after adjustment (HR ~0.69); more than 4 positive nodes multiplies the hazard of death by ~2.5, and obstruction by ~1.3.

   ![Did adjuvant chemotherapy prolong survival?, step 4](../img/tutorials/ct-survival-4.png)

<a id="ct-safety"></a>
## Demographics and adverse events from ADaM datasets

A demographics summary, the most common adverse events by arm, and a test for the skin reactions.

**Data:** CDISC pilot study: xanomeline patch in Alzheimer's disease (ADaM) (~5.1 MB download). The public CDISC SDTM/ADaM pilot study, rebuilt as ADaM by the pharmaverse admiral team: 254 patients randomised to placebo, low-dose or high-dose xanomeline transdermal patch. ADSL (subjects), ADAE (adverse events) and ADPC (plasma concentrations).  
**Source:** CDISC SDTM/ADaM Pilot Project; pharmaverseadam R package (pharmaverse). **Licence:** Apache-2.0 (pharmaverseadam). [More](https://pharmaverse.github.io/pharmaverseadam/)

**You will learn:** working with ADSL/ADAE; subject counts vs event counts; comparing AE incidence between arms.

```bash
bioharness tutorial ct-safety
```

1. **Ask:** "How many subjects are in each arm, with mean age and percentage female?"

   **Expect:** Placebo 86, low dose 84, high dose 84; mean age ~75 in every arm; 48-62% female.

2. **Ask:** "Bar chart of the 10 most common adverse events (subjects with at least one), split by arm."

   **Expect:** Application-site reactions (pruritus, erythema, irritation, dermatitis) and pruritus dominate, and are much more common on xanomeline than placebo.

   ![Demographics and adverse events from ADaM datasets, step 2](../img/tutorials/ct-safety-2.png)

3. **Ask:** "Is the proportion of subjects with any skin or application-site adverse event different between arms?"

   **Expect:** Yes, strongly (chi-square p ~ 4e-9): 35% of subjects on placebo vs 74-76% on either xanomeline dose.

4. **Ask:** "What fraction of each arm stopped the study early?"

   **Expect:** About 70% of each xanomeline arm discontinued, vs 33% on placebo (p ~ 2e-7), mostly because of the skin reactions.

<a id="ct-strep"></a>
## The first randomised trial: streptomycin for tuberculosis

A 2x2 table and a stacked bar of outcomes from the 1948 MRC trial.

**Data:** The 1948 streptomycin trial for tuberculosis (~0.1 MB download). The first randomised controlled trial (Medical Research Council, 1948): 107 patients with pulmonary tuberculosis, streptomycin + bed rest vs bed rest alone, with radiologic outcome at 6 months.  
**Source:** Medical Research Council, BMJ 1948;2:769 (medicaldata R package). **Licence:** CC0 (medicaldata). [More](https://higgi13425.github.io/medicaldata/)

**You will learn:** risk difference, odds ratio and Fisher's exact test; ordinal outcomes as stacked bars.

```bash
bioharness tutorial ct-strep
```

1. **Ask:** "Did more patients improve on streptomycin? Show the 2x2 table and test it."

   **Expect:** Yes: 38 of 55 (69%) improved on streptomycin vs 17 of 52 (33%) on bed rest alone (p < 0.001).

2. **Ask:** "Stacked bar of the 6-month radiologic outcome by arm."

   **Expect:** Deaths and deterioration are concentrated in the bed-rest arm.

   ![The first randomised trial: streptomycin for tuberculosis, step 2](../img/tutorials/ct-strep-2.png)
