---
name: clinical-trials
description: "Clinical trial and clinical study data (CDISC SDTM/ADaM .xpt or .sas7bdat, EDC/REDCap exports): demographics tables, efficacy endpoints, Kaplan-Meier, Cox, response rates, adverse events, subgroup forest plots, waterfall and swimmer plots."
---
# Clinical trials

## Data
- ADaM: ADSL (one row per subject: USUBJID, ARM/TRT01A, SAFFL/ITTFL flags, baseline covariates), ADTTE (PARAMCD, AVAL, CNSR: 1 = censored), ADRS (responses), ADAE (AEDECOD, AESOC, AETOXGR/AESEV, TRTEMFL), ADLB/ADVS (PARAMCD, AVISIT, AVAL, BASE, CHG). SAS labels appear in describe_table.
- Always filter the analysis population (`ITTFL = 'Y'`, `SAFFL = 'Y'`) and the parameter (`PARAMCD = 'OS'`) and say which.

## Usual questions -> tools
| Question | Do this |
|---|---|
| "KM curves for OS by arm" | `kaplan_meier` template (time = AVAL, censor = CNSR, group = TRT01A, time_unit). Numbers: `survival` analysis (medians with CI, log-rank, Cox HR with CI and PH check, `timepoints` for landmark rates). |
| "Adjusted HR" | `survival` with covariates (stratification factors). Plot `forest` on `results.<name>_cox`. |
| "Subgroup analysis" | `survival` per subgroup (`WHERE` per level, or loop over levels) -> table of HRs -> `forest` with group = subgroup variable. Interaction test via `regression`/Cox with arm x subgroup. Mention multiplicity. |
| "Response rate by arm" | `contingency` (arm x responder) -> rates, OR, risk difference with CI, Fisher/chi-square. |
| "Change from baseline over visits" | `line` of mean CHG by AVISIT and arm; `regression` family `mixed` (CHG ~ BASE + C(ARM) * C(AVISIT), groups = USUBJID) as an MMRM-like model (random intercept, not unstructured covariance: say so). |
| "AE table" | SQL counts of subjects (not events) with any TEAE by SOC/PT and arm, percent of the safety population; `contingency` with `by: AEDECOD` for between-arm tests if asked. |
| "Waterfall of best % change" | `waterfall` (value, color_by = best overall response), RECIST lines at +20/-30. |
| "Time on treatment" | `swimmer`. |
| "How many patients do we need?" | `power` (t2, proportions, or logrank events). |

## Rules
- These outputs are exploratory, not validated for regulatory submission. Say so when results may be used in a filing.
- Count subjects with DISTINCT USUBJID. Use the treatment actually received (TRT01A) for safety, randomised (TRT01P/ARM) for efficacy, unless told otherwise.
- Never unmask a masked column or report identifiers.
