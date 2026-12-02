"""Clinical trials and PK: a colon-cancer adjuvant trial, the CDISC pilot (ADaM), the 1948 streptomycin trial."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, greater, less, true
from ._sources import rdataset

domain("clinical", "Clinical trials (efficacy and safety)")
domain("pk", "Pharmacokinetics (PK)")


def _prep_colon(files, data: Path) -> None:
    import pandas as pd

    c = pd.read_csv(files["survival_colon.csv"])
    rec, dth = c[c["etype"] == 1].set_index("id"), c[c["etype"] == 2].set_index("id")
    out = pd.DataFrame({
        "patient": rec.index, "arm": rec["rx"].map({"Obs": "Observation", "Lev": "Levamisole",
                                                    "Lev+5FU": "Levamisole + 5-FU"}),
        "sex": rec["sex"].map({0: "female", 1: "male"}), "age": rec["age"],
        "positive_nodes": rec["nodes"], "more_than_4_nodes": rec["node4"].map({0: "no", 1: "yes"}),
        "obstruction": rec["obstruct"].map({0: "no", 1: "yes"}),
        "differentiation": rec["differ"].map({1: "well", 2: "moderate", 3: "poor"}),
        "extent": rec["extent"].map({1: "submucosa", 2: "muscle", 3: "serosa", 4: "contiguous structures"}),
        "recurrence_days": rec["time"], "recurred": rec["status"],
        "survival_days": dth["time"].reindex(rec.index), "died": dth["status"].reindex(rec.index)})
    out.to_csv(data / "colon_trial.csv", index=False)


dataset(Dataset(
    key="colon-adjuvant",
    title="Adjuvant chemotherapy for stage III colon cancer",
    description=("929 patients with resected stage III colon cancer randomised to observation, levamisole, or "
                 "levamisole + 5-fluorouracil (Laurie/Moertel trials). Time to recurrence and to death, with "
                 "baseline characteristics. One row per patient."),
    citation="Moertel et al., NEJM 1990;322:352 (data from the R survival package)",
    license="LGPL (R survival package); trial data published for teaching",
    homepage="https://stat.ethz.ch/R-manual/R-devel/library/survival/html/colon.html",
    remotes=[rdataset("survival", "colon", "6f3472a64f696e3195daa198f054180c3e4c66408f7fb8c548c6f4c7b8f898ee", 0.1)],
    prepare=_prep_colon,
    dictionary={"tables": {"colon_trial": {
        "description": "one row per randomised patient",
        "columns": {"arm": "Observation, Levamisole, or Levamisole + 5-FU",
                    "recurrence_days": "days to recurrence or last follow-up", "recurred": "1 = recurrence, 0 = censored",
                    "survival_days": "days to death or last follow-up", "died": "1 = died, 0 = censored",
                    "positive_nodes": "number of lymph nodes with cancer"}}}},
))

_ADSL = ["USUBJID", "ARM", "AGE", "AGEGR1", "SEX", "RACE", "ETHNIC", "SAFFL", "TRTDURD", "EOSSTT",
         "BMIBL", "WEIGHTBL", "HEIGHTBL"]
_ADAE = ["USUBJID", "ARM", "AESEQ", "AEDECOD", "AEBODSYS", "AESEV", "AESER", "AEREL", "TRTEMFL", "ASTDY"]
_ADPC = ["USUBJID", "ARM", "PARAMCD", "AVISIT", "ATPT", "NFRLT", "AFRLT", "AVAL", "AVALU", "DOSEA", "ANL01FL"]


def _prep_cdisc(files, data: Path) -> None:
    import pandas as pd

    adsl = pd.read_csv(files["pharmaverseadam_adsl.csv"], low_memory=False)
    adsl = adsl[adsl["ARM"] != "Screen Failure"]
    adsl[[c for c in _ADSL if c in adsl]].to_csv(data / "adsl.csv", index=False)
    adae = pd.read_csv(files["pharmaverseadam_adae.csv"], low_memory=False)
    adae[[c for c in _ADAE if c in adae]].to_csv(data / "adae.csv", index=False)
    adpc = pd.read_csv(files["pharmaverseadam_adpc.csv"], low_memory=False)
    adpc = adpc[adpc["PARAMCD"] == "XAN"]
    adpc[[c for c in _ADPC if c in adpc]].to_csv(data / "adpc.csv", index=False)


dataset(Dataset(
    key="cdisc-pilot",
    title="CDISC pilot study: xanomeline patch in Alzheimer's disease (ADaM)",
    description=("The public CDISC SDTM/ADaM pilot study, rebuilt as ADaM by the pharmaverse admiral team: 254 "
                 "patients randomised to placebo, low-dose or high-dose xanomeline transdermal patch. ADSL "
                 "(subjects), ADAE (adverse events) and ADPC (plasma concentrations)."),
    citation="CDISC SDTM/ADaM Pilot Project; pharmaverseadam R package (pharmaverse)",
    license="Apache-2.0 (pharmaverseadam)",
    homepage="https://pharmaverse.github.io/pharmaverseadam/",
    remotes=[rdataset("pharmaverseadam", "adsl", "91e2e40b0f4322770de0ee62a68e8284d41840269724bc1db50aa6e9091b5f6c", 0.1),
             rdataset("pharmaverseadam", "adae", "f5beebfd9023a6c431ddf52b8daca7f7925114f88d998e6244c79c959de5359a", 0.9),
             rdataset("pharmaverseadam", "adpc", "63966e96c777b005b4224c16cbe4e9f043a9ad83b985ce482a467da0f8527830", 4.1)],
    prepare=_prep_cdisc,
    dictionary={"tables": {
        "adsl": {"description": "ADaM subject-level: one row per randomised subject",
                 "columns": {"ARM": "Placebo, Xanomeline Low Dose, Xanomeline High Dose", "SAFFL": "safety population flag (Y)",
                             "EOSSTT": "end-of-study status: COMPLETED or DISCONTINUED", "TRTDURD": "days on treatment"}},
        "adae": {"description": "ADaM adverse events: one row per event (a subject can have many)",
                 "columns": {"AEDECOD": "MedDRA preferred term", "AEBODSYS": "MedDRA system organ class",
                             "TRTEMFL": "treatment-emergent flag (Y)", "AESEV": "MILD/MODERATE/SEVERE"}},
        "adpc": {"description": "ADaM plasma concentrations of xanomeline (placebo subjects are all zero)",
                 "columns": {"NFRLT": "nominal hours since first dose", "AVAL": "concentration (ug/mL)",
                             "AVISIT": "visit (Day 1 has the full profile)", "DOSEA": "actual dose (mg)"}},
    }},
))


def _prep_strep(files, data: Path) -> None:
    import pandas as pd

    s = pd.read_csv(files["medicaldata_strep_tb.csv"], dtype={"patient_id": str}).drop(columns="rownames")
    s["arm"] = s["arm"].replace({"Control": "bed rest", "Streptomycin": "streptomycin + bed rest"})
    s["outcome_6m"] = s["radiologic_6m"].str.split("_", n=1).str[1].str.replace("_", " ")
    s["improved"] = s["improved"].map({True: "improved", False: "not improved"})
    s.to_csv(data / "strep_tb.csv", index=False)


dataset(Dataset(
    key="strep-tb",
    title="The 1948 streptomycin trial for tuberculosis",
    description=("The first randomised controlled trial (Medical Research Council, 1948): 107 patients with "
                 "pulmonary tuberculosis, streptomycin + bed rest vs bed rest alone, with radiologic outcome at 6 "
                 "months."),
    citation="Medical Research Council, BMJ 1948;2:769 (medicaldata R package)",
    license="CC0 (medicaldata)",
    homepage="https://higgi13425.github.io/medicaldata/",
    remotes=[rdataset("medicaldata", "strep_tb", "de4a0c43975cb71a8e9484580408101fa7f57deed72e65ebf76d29bd7158a944", 0.01)],
    prepare=_prep_strep,
    dictionary={"tables": {"strep_tb": {"description": "one row per patient", "columns": {
        "arm": "bed rest, or streptomycin + bed rest", "outcome_6m": "radiologic outcome at 6 months (6 levels, death worst)",
        "improved": "improved / not improved (moderate or considerable radiologic improvement)", "strep_resistance": "streptomycin resistance at 6 months"}}}},
))


def _prep_theoph(files, data: Path) -> None:
    import pandas as pd

    t = pd.read_csv(files["datasets_Theoph.csv"]).drop(columns="rownames")
    t.columns = ["subject", "weight_kg", "dose_mg_per_kg", "time_h", "conc_mg_per_l"]
    t["dose_mg"] = (t["dose_mg_per_kg"] * t["weight_kg"]).round(1)
    t.to_csv(data / "theophylline.csv", index=False)


dataset(Dataset(
    key="theophylline",
    title="Theophylline: oral PK in 12 volunteers",
    description="Plasma theophylline concentrations over 24 h after a single oral dose in 12 subjects (Boeckmann et al.).",
    citation="Boeckmann, Sheiner & Beal, NONMEM Users Guide Part V (1994); R datasets::Theoph",
    license="GPL-2 (R datasets)",
    homepage="https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Theoph.html",
    remotes=[rdataset("datasets", "Theoph", "f9b77033090644cf38c83056c25c8137bca71cf629d7c0159a72ef18095726b0", 0.01)],
    prepare=_prep_theoph,
    dictionary={"tables": {"theophylline": {"description": "one row per blood sample", "columns": {
        "time_h": "hours after the dose", "conc_mg_per_l": "plasma concentration (mg/L)", "dose_mg": "total dose (mg)"}}}},
))

# --------------------------------------------------------------------------------------------- tutorials

tutorial(Tutorial(
    id="ct-survival", domain="clinical", dataset="colon-adjuvant",
    title="Did adjuvant chemotherapy prolong survival?",
    summary="Kaplan-Meier curves, log-rank test and Cox hazard ratios by arm, then adjusted for prognostic factors.",
    learn=["Kaplan-Meier and the number at risk", "hazard ratios", "adjusting for covariates"],
    steps=[
        Step("Compare overall survival between the three arms, with Observation as the reference. Give 5-year "
             "survival rates (1826 days). Save as colon_os.",
             "929 patients, 452 deaths. Levamisole + 5-FU cuts the hazard of death by about a third vs observation "
             "(HR ~0.69, p ~0.001); levamisole alone does nothing (HR ~0.97). Five-year survival is ~63% with "
             "Lev+5-FU vs ~51% with observation.",
             {"analysis": "survival", "save_as": "colon_os",
              "sql": "SELECT arm, survival_days, died FROM colon_trial",
              "params": {"time": "survival_days", "event": "died", "group": "arm",
                         "group_order": ["Observation", "Levamisole", "Levamisole + 5-FU"], "timepoints": [1826]}},
             lambda s: (between(s["cox"][1]["hazard_ratio"], 0.6, 0.78), less(s["logrank"]["p"], 0.01))),
        Step("Kaplan-Meier plot of overall survival by arm in years, with a risk table.",
             "The Lev+5-FU curve separates from the other two within the first two years and stays above.",
             {"plot": "kaplan_meier", "sql": "SELECT arm, survival_days / 365.25 AS years, died FROM colon_trial",
              "params": {"time": "years", "event": "died", "group": "arm", "risk_table": True, "time_unit": "years",
                         "order": ["Observation", "Levamisole", "Levamisole + 5-FU"]}}, figure=True),
        Step("Same for time to recurrence. Is the effect bigger?",
             "Yes: Lev+5-FU lowers the hazard of recurrence by ~40% (HR ~0.60, log-rank p ~ 1e-5); median time to recurrence is not reached on Lev+5-FU vs ~3.4 years on observation.",
             {"analysis": "survival", "sql": "SELECT arm, recurrence_days, recurred FROM colon_trial",
              "params": {"time": "recurrence_days", "event": "recurred", "group": "arm",
                         "group_order": ["Observation", "Levamisole", "Levamisole + 5-FU"]}},
             lambda s: between(s["cox"][1]["hazard_ratio"], 0.5, 0.7)),
        Step("Adjust the survival comparison for number of positive nodes, obstruction and tumour extent, and "
             "show the hazard ratios as a forest plot.",
             "The treatment effect holds after adjustment (HR ~0.69); more than 4 positive nodes multiplies the "
             "hazard of death by ~2.5, and obstruction by ~1.3.",
             [{"analysis": "survival", "save_as": "colon_cox",
               "sql": "SELECT * FROM colon_trial",
               "params": {"time": "survival_days", "event": "died", "group": "arm",
                          "group_order": ["Observation", "Levamisole", "Levamisole + 5-FU"],
                          "covariates": ["more_than_4_nodes", "obstruction", "extent"]}},
              {"plot": "forest", "sql": "SELECT * FROM results.colon_cox_cox",
               "params": {"label": "term", "estimate": "hazard_ratio", "ci_low": "hr_ci_low", "ci_high": "hr_ci_high", "p": "p",
                          "log_scale": True, "reference": 1}}],
             figure=True),
    ]))

tutorial(Tutorial(
    id="ct-safety", domain="clinical", dataset="cdisc-pilot",
    title="Demographics and adverse events from ADaM datasets",
    summary="A demographics summary, the most common adverse events by arm, and a test for the skin reactions.",
    learn=["working with ADSL/ADAE", "subject counts vs event counts", "comparing AE incidence between arms"],
    steps=[
        Step("How many subjects are in each arm, with mean age and percentage female?",
             "Placebo 86, low dose 84, high dose 84; mean age ~75 in every arm; 48-62% female.",
             {"query": ("SELECT ARM, count(*) AS n, round(avg(AGE), 1) AS mean_age, "
                        "round(100 * avg(CASE WHEN SEX = 'F' THEN 1 ELSE 0 END), 1) AS pct_female "
                        "FROM adsl GROUP BY ARM ORDER BY ARM")},
             lambda df: true(sorted(df["n"].tolist()) == [84, 84, 86])),
        Step("Bar chart of the 10 most common adverse events (subjects with at least one), split by arm.",
             "Application-site reactions (pruritus, erythema, irritation, dermatitis) and pruritus dominate, and "
             "are much more common on xanomeline than placebo.",
             {"plot": "bar", "sql": (
                 "WITH top AS (SELECT AEDECOD FROM adae WHERE TRTEMFL = 'Y' GROUP BY 1 "
                 "ORDER BY count(DISTINCT USUBJID) DESC LIMIT 10) "
                 "SELECT a.AEDECOD AS adverse_event, a.ARM AS arm, count(DISTINCT a.USUBJID) AS subjects "
                 "FROM adae a JOIN top USING (AEDECOD) WHERE a.TRTEMFL = 'Y' GROUP BY 1, 2"),
              "params": {"x": "adverse_event", "y": "subjects", "hue": "arm", "sort": "desc",
                         "hue_order": ["Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"]}}, figure=True),
        Step("Is the proportion of subjects with any skin or application-site adverse event different between "
             "arms?",
             "Yes, strongly (chi-square p ~ 4e-9): 35% of subjects on placebo vs 74-76% on either xanomeline dose.",
             {"analysis": "contingency", "sql": (
                 "SELECT s.ARM AS arm, CASE WHEN e.USUBJID IS NULL THEN 'no' ELSE 'yes' END AS skin_ae FROM adsl s "
                 "LEFT JOIN (SELECT DISTINCT USUBJID FROM adae WHERE TRTEMFL = 'Y' AND (AEBODSYS LIKE 'SKIN%' "
                 "OR AEDECOD LIKE 'APPLICATION SITE%')) e USING (USUBJID) WHERE s.SAFFL = 'Y'"),
              "params": {"row": "arm", "col": "skin_ae", "col_order": ["yes", "no"]}},
             lambda s: less(s["result"]["p"], 1e-6)),
        Step("What fraction of each arm stopped the study early?",
             "About 70% of each xanomeline arm discontinued, vs 33% on placebo (p ~ 2e-7), mostly because of the skin reactions.",
             {"analysis": "contingency", "sql": "SELECT ARM AS arm, EOSSTT AS status FROM adsl",
              "params": {"row": "arm", "col": "status"}},
             lambda s: less(s["result"]["p"], 1e-3)),
    ]))

tutorial(Tutorial(
    id="ct-strep", domain="clinical", dataset="strep-tb",
    title="The first randomised trial: streptomycin for tuberculosis",
    summary="A 2x2 table and a stacked bar of outcomes from the 1948 MRC trial.",
    learn=["risk difference, odds ratio and Fisher's exact test", "ordinal outcomes as stacked bars"],
    steps=[
        Step("Did more patients improve on streptomycin? Show the 2x2 table and test it.",
             "Yes: 38 of 55 (69%) improved on streptomycin vs 17 of 52 (33%) on bed rest alone (p < 0.001).",
             {"analysis": "contingency", "sql": "SELECT arm, improved FROM strep_tb",
              "params": {"row": "arm", "col": "improved", "row_order": ["streptomycin + bed rest", "bed rest"],
                         "col_order": ["improved", "not improved"]}},
             lambda s: (less(s["result"]["p"], 0.001), between(s["result"]["risk_row1"], 0.6, 0.75))),
        Step("Stacked bar of the 6-month radiologic outcome by arm.",
             "Deaths and deterioration are concentrated in the bed-rest arm.",
             {"plot": "composition", "sql": "SELECT arm, outcome_6m, count(*) AS n FROM strep_tb GROUP BY 1, 2",
              "params": {"sample": "arm", "category": "outcome_6m", "value": "n"}}, figure=True),
    ]))

tutorial(Tutorial(
    id="pk-nca", domain="pk", dataset="theophylline",
    title="Non-compartmental PK analysis of oral theophylline",
    summary="Concentration-time profiles, then Cmax, Tmax, AUC, half-life and clearance per subject.",
    learn=["spaghetti and mean PK plots", "NCA parameters and lambda_z", "between-subject variability"],
    steps=[
        Step("Plot concentration over time for every subject, with the mean, on a log scale.",
             "Rapid absorption (peak at 1-2 h) then a roughly log-linear decline.",
             {"plot": "pk_profile", "sql": "SELECT * FROM theophylline",
              "params": {"time": "time_h", "conc": "conc_mg_per_l", "subject": "subject", "log_y": True,
                         "show_mean": True, "time_unit": "h", "conc_unit": "mg/L"}}, figure=True),
        Step("Run a non-compartmental analysis and save as theo_nca.",
             "12 subjects: mean Cmax ~8.8 mg/L (median Tmax ~1.1 h), median half-life ~7.7 h, median AUC0-inf "
             "~104 h*mg/L, CL/F ~2.8 L/h. Subject 1 is flagged: >20% of its AUC is extrapolated.",
             {"analysis": "pk_nca", "save_as": "theo_nca", "sql": "SELECT * FROM theophylline",
              "params": {"subject": "subject", "time": "time_h", "conc": "conc_mg_per_l", "dose": "dose_mg"}},
             lambda s: true(s["subjects"] == 12)),
        Step("Which subject has the longest half-life? Show the NCA table sorted by half-life.",
             "Half-lives range from ~6.3 to ~9.4 h, except subject 1 (~14 h, from only 3 terminal points and "
             "31% extrapolated AUC, so treat it with caution).",
             {"query": "SELECT subject, cmax, tmax, half_life, auc_inf, auc_pct_extrap, cl_f, flag FROM "
                       "results.theo_nca ORDER BY half_life DESC"},
             lambda df: (true(len(df) == 12), between(df["half_life"].median(), 6.5, 9))),
    ]))

tutorial(Tutorial(
    id="pk-adpc", domain="pk", dataset="cdisc-pilot",
    title="PK by dose group from an ADPC dataset",
    summary="Mean concentration-time profiles of xanomeline by dose, then NCA and dose proportionality.",
    learn=["filtering ADPC (analysis flag, visit)", "NCA by dose group", "is exposure dose-proportional?"],
    steps=[
        Step("Plot mean xanomeline concentration over the first day by arm (active arms only).",
             "Both arms peak at ~3 h and look almost identical.",
             {"plot": "pk_profile", "sql": ("SELECT USUBJID, ARM, NFRLT, AVAL FROM adpc WHERE ARM <> 'Placebo' "
                                            "AND NFRLT <= 24 AND AVAL IS NOT NULL"),
              "params": {"time": "NFRLT", "conc": "AVAL", "group": "ARM", "subject": "USUBJID", "show_mean": True,
                         "time_unit": "h", "conc_unit": "ug/mL"}}, figure=True),
        Step("Run NCA on the first 24 h for each subject, summarised by arm; save as xan_nca. Is exposure "
             "dose-proportional?",
             "No: Cmax (~27 ug/mL) and AUC (~90 h*ug/mL) are the same in both arms, half-life ~1.9 h. The "
             "pharmaverse ADPC is simulated for teaching and does not scale with dose, a useful reminder to sanity "
             "check example data.",
             {"analysis": "pk_nca", "save_as": "xan_nca",
              "sql": ("SELECT USUBJID, ARM, NFRLT, AVAL FROM adpc WHERE ARM <> 'Placebo' AND NFRLT <= 24 "
                      "AND AVAL IS NOT NULL"),
              "params": {"subject": "USUBJID", "time": "NFRLT", "conc": "AVAL", "group": "ARM"}},
             lambda s: true(s["subjects"] == 168)),
    ]))
