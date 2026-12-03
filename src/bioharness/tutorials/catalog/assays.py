"""Bench assays and biomarkers: dose-response, ELISA standard curves, qPCR, a CSF biomarker panel, a classic factorial."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, close, less, true
from ._sources import github, rdataset

domain("assays", "Lab assays (dose-response, ELISA, qPCR)")
domain("biomarkers", "Biomarkers and diagnostics")
domain("statistics", "General statistics for experiments")


def _prep_drc(files, data: Path) -> None:
    import pandas as pd

    r = pd.read_csv(files["drc_ryegrass.csv"]).drop(columns="rownames")
    r.columns = ["root_length_cm", "ferulic_acid_mM"]
    r.to_csv(data / "ryegrass.csv", index=False)
    a = pd.read_csv(files["drc_S.alba.csv"]).drop(columns="rownames")
    a.columns = ["dose_g_per_ha", "herbicide", "dry_matter_g"]
    a.to_csv(data / "herbicides.csv", index=False)


dataset(Dataset(
    key="dose-response",
    title="Dose-response: ferulic acid on ryegrass, and two herbicides on white mustard",
    description=("Two classic dose-response experiments from the drc package: perennial ryegrass root length "
                 "at 7 concentrations of ferulic acid (24 pots), and white mustard (Sinapis alba) dry matter "
                 "under increasing doses of glyphosate or bentazone (68 pots)."),
    citation="Inderjit et al. 2002 (ryegrass); Christensen et al. 2003 (S. alba); Ritz et al., PLoS ONE 2015 (drc)",
    license="GPL-2 (R drc package)",
    homepage="https://cran.r-project.org/package=drc",
    remotes=[rdataset("drc", "ryegrass", "8f4e89aa335d54c2a2421bb33bc07927b1bdbf32c5c5cc30761311729ac8958e", 0.01),
             rdataset("drc", "S.alba", "e58ad067e1ad84177174ff36acb6254acc011dbbe09c01b9df3e9f953c79e6b3", 0.01)],
    prepare=_prep_drc,
    dictionary={"tables": {
        "ryegrass": {"description": "one row per pot", "columns": {"ferulic_acid_mM": "concentration (mM)",
                                                                   "root_length_cm": "root length (cm)"}},
        "herbicides": {"description": "one row per pot", "columns": {"herbicide": "Glyphosate or Bentazone",
                                                                     "dose_g_per_ha": "dose (g/ha)",
                                                                     "dry_matter_g": "dry matter per pot (g)"}},
    }},
))


def _prep_dnase(files, data: Path) -> None:
    import pandas as pd

    d = pd.read_csv(files["datasets_DNase.csv"]).drop(columns="rownames")
    d.columns = ["run", "concentration_ng_ml", "optical_density"]
    d["well"] = d.groupby("run").cumcount() + 1
    d["role"] = "standard"
    # run 11 plays the part of "unknown" samples: hide its concentration, keep the truth for checking
    unk = d["run"] == 11
    d.loc[unk, "role"] = "sample"
    d["sample"] = d["run"].astype(str) + "_" + ((d["well"] + 1) // 2).astype(str)
    d["true_concentration"] = d["concentration_ng_ml"]
    d.loc[unk, "concentration_ng_ml"] = None
    d[["run", "well", "role", "sample", "concentration_ng_ml", "optical_density", "true_concentration"]].to_csv(
        data / "dnase_elisa.csv", index=False)


dataset(Dataset(
    key="elisa-dnase",
    title="ELISA standard curves for recombinant DNase in rat serum",
    description=("An ELISA developed for recombinant DNase: 11 assay runs, each with 8 standard concentrations "
                 "(0.05-12.5 ng/mL) in duplicate. Run 11 is presented as unknown samples so you can "
                 "back-calculate their concentrations and compare with the truth."),
    citation="Davidian & Giltinan (1995), Nonlinear Models for Repeated Measurement Data; R datasets::DNase",
    license="GPL-2 (R datasets)",
    homepage="https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/DNase.html",
    remotes=[rdataset("datasets", "DNase", "d9af548405c6772dfbc7caf9998544f27fc133b7dbaa4340ae198787da98d5f4", 0.01)],
    prepare=_prep_dnase,
    dictionary={"tables": {"dnase_elisa": {"description": "one row per well", "columns": {
        "role": "standard (known concentration) or sample (unknown)",
        "concentration_ng_ml": "known concentration of standards; empty for samples",
        "optical_density": "measured OD", "sample": "replicate-pair id (two wells per sample)",
        "true_concentration": "the hidden truth for the sample wells (for checking only)"}}}},
))

PCR = "0c5242ce9b396c9f900541960560e3410f1ea6b7"  # MahShaaban/pcr


def _prep_qpcr(files, data: Path) -> None:
    import pandas as pd

    w = pd.read_csv(files["pcr_ct1.csv"])
    w["tissue"] = ["brain"] * 6 + ["kidney"] * 6
    w["replicate"] = list(range(1, 7)) * 2
    long = w.melt(id_vars=["tissue", "replicate"], var_name="gene", value_name="ct")
    long["sample"] = long["tissue"]
    long[["sample", "tissue", "gene", "replicate", "ct"]].to_csv(data / "qpcr_ct.csv", index=False)


dataset(Dataset(
    key="qpcr-myc",
    title="qPCR: c-myc expression in kidney vs brain",
    description=("Ct values for c-myc and the reference gene GAPDH in brain and kidney (6 replicate wells "
                 "each), the worked example of Livak & Schmittgen's 2^-ddCt paper, as shipped with the pcr "
                 "package."),
    citation="Livak & Schmittgen, Methods 2001;25:402; Ahmed & Kim, PeerJ 2018 (pcr package)",
    license="GPL-3 (pcr package)",
    homepage="https://github.com/MahShaaban/pcr",
    remotes=[Remote("pcr_ct1.csv", github("MahShaaban/pcr", PCR, "inst/extdata/ct1.csv"),
                    "d3dcd92d2991126cf5442f894a971477da75a7b07ed42659924700839ffebbf0", 0.01)],
    prepare=_prep_qpcr,
    dictionary={"tables": {"qpcr_ct": {"description": "one row per well", "columns": {
        "gene": "c_myc (target) or GAPDH (reference)", "tissue": "brain (control) or kidney",
        "ct": "threshold cycle"}}}},
))


def _prep_ad(files, data: Path) -> None:
    import pandas as pd

    d = pd.read_csv(files["NeuroDataSets_AD_biomarkers_tbl_df.csv"]).drop(columns="rownames").copy()
    d.insert(0, "subject", [f"S{i:03d}" for i in range(1, len(d) + 1)])
    d["diagnosis"] = d.pop("Class").map({"Control": "control", "Impaired": "impaired"})
    d["sex"] = d.pop("male").map({1: "male", 0: "female"})
    d["apoe4_carrier"] = d["Genotype"].str.contains("E4").map({True: "yes", False: "no"})
    d["impaired"] = (d["diagnosis"] == "impaired").astype(int)
    d = d.copy()
    d.to_csv(data / "ad_csf.csv", index=False)


dataset(Dataset(
    key="ad-biomarkers",
    title="Alzheimer's disease CSF biomarkers (Knight ADRC)",
    description=("Cerebrospinal-fluid measurements of tau, phospho-tau, amyloid-beta 42 and 120+ other proteins "
                 "in 333 people: 91 with very mild or mild cognitive impairment and 242 cognitively normal "
                 "controls, plus age, sex and APOE genotype (all protein values log-transformed)."),
    citation="Craig-Schapiro et al., PLoS ONE 2011;6:e18850 (via AppliedPredictiveModeling / NeuroDataSets)",
    license="GPL-2 (NeuroDataSets R package)",
    homepage="https://cran.r-project.org/package=AppliedPredictiveModeling",
    remotes=[Remote("NeuroDataSets_AD_biomarkers_tbl_df.csv",
                    github("vincentarelbundock/Rdatasets", "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae",
                           "csv/NeuroDataSets/AD_biomarkers_tbl_df.csv"),
                    "3ab7fa44270561478bfbfd924cb502d50faf81563325d360d828680e208a39f0", 0.8)],
    prepare=_prep_ad,
    dictionary={"tables": {"ad_csf": {"description": "one row per person; 130 biomarker columns (log scale)",
                                      "columns": {"diagnosis": "control or impaired",
                                                  "tau": "total tau (log)", "p_tau": "phospho-tau 181 (log)",
                                                  "Ab_42": "amyloid-beta 1-42 (log)", "Genotype": "APOE genotype",
                                                  "apoe4_carrier": "yes/no", "impaired": "1 = impaired, 0 = control (for logistic models)"}}}},
))


def _prep_tooth(files, data: Path) -> None:
    import pandas as pd

    t = pd.read_csv(files["datasets_ToothGrowth.csv"]).drop(columns="rownames")
    t.columns = ["tooth_length", "supplement", "dose_mg_per_day"]
    t["supplement"] = t["supplement"].map({"VC": "ascorbic acid", "OJ": "orange juice"})
    t.to_csv(data / "tooth_growth.csv", index=False)


dataset(Dataset(
    key="tooth-growth",
    title="Vitamin C and tooth growth in guinea pigs",
    description=("A 2x3 factorial experiment: 60 guinea pigs given vitamin C at 0.5, 1 or 2 mg/day as orange "
                 "juice or ascorbic acid; outcome is odontoblast length."),
    citation="Crampton, J Nutrition 1947;33:491; R datasets::ToothGrowth",
    license="GPL-2 (R datasets)",
    homepage="https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/ToothGrowth.html",
    remotes=[rdataset("datasets", "ToothGrowth", "b35e084a98731429169eb9b216c9b904e8b9ea127707b741bb8fc146354c26fe", 0.01)],
    prepare=_prep_tooth,
    dictionary={"tables": {"tooth_growth": {"description": "one row per animal", "columns": {
        "tooth_length": "odontoblast length", "supplement": "orange juice or ascorbic acid",
        "dose_mg_per_day": "0.5, 1 or 2"}}}},
))

# --------------------------------------------------------------------------------------------- tutorials

tutorial(Tutorial(
    id="assay-ic50", domain="assays", dataset="dose-response",
    title="Fit a dose-response curve and compare potencies",
    summary="A 4-parameter logistic fit with its EC50, then two compounds compared on one plot with an F test.",
    learn=["4PL curves: top, bottom, Hill slope, EC50", "comparing EC50s between compounds"],
    steps=[
        Step("Fit a dose-response curve of root length against ferulic acid and report the EC50.",
             "The 4PL fit gives an EC50 of ~3.06 mM (95% CI 2.7-3.5), with root length falling from ~7.8 cm to "
             "~0.5 cm (R2 0.98).",
             {"analysis": "dose_response", "sql": "SELECT * FROM ryegrass",
              "params": {"dose": "ferulic_acid_mM", "response": "root_length_cm"}},
             lambda s: close(s["fits"][0]["ec50"], 3.06, 0.2)),
        Step("Plot it with the fitted curve.",
             "A sigmoid falling between 1 and 10 mM.",
             {"plot": "dose_response", "sql": "SELECT * FROM ryegrass",
              "params": {"dose": "ferulic_acid_mM", "response": "root_length_cm", "dose_unit": "mM"}},
             figure=True),
        Step("Compare glyphosate and bentazone on white mustard: fit both, test whether the EC50s differ, and "
             "plot both curves.",
             "Bentazone is about twice as potent: EC50 ~29 g/ha vs ~62 g/ha for glyphosate.",
             [{"analysis": "dose_response", "sql": "SELECT * FROM herbicides",
               "params": {"dose": "dose_g_per_ha", "response": "dry_matter_g", "group": "herbicide",
                          "compare": True}},
              {"plot": "dose_response", "sql": "SELECT * FROM herbicides",
               "params": {"dose": "dose_g_per_ha", "response": "dry_matter_g", "group": "herbicide",
                          "dose_unit": "g/ha"}}],
             figure=True),
    ]))

tutorial(Tutorial(
    id="assay-elisa", domain="assays", dataset="elisa-dnase",
    title="ELISA: standard curve and back-calculated concentrations",
    summary="Fit a 4PL standard curve, read unknowns off it, and check run-to-run variation.",
    learn=["4PL vs linear standard curves", "back-calculation and its working range", "plate-to-plate variation"],
    steps=[
        Step("Fit a 4PL standard curve to the standards of run 1 and plot it.",
             "A tight sigmoid across 0.05-12.5 ng/mL (R2 0.999).",
             [{"analysis": "standard_curve", "sql": ("SELECT * FROM dnase_elisa WHERE run = 1"),
               "params": {"signal": "optical_density", "concentration": "concentration_ng_ml", "model": "4pl"}},
              {"plot": "standard_curve", "sql": "SELECT * FROM dnase_elisa WHERE run = 1",
               "params": {"concentration": "concentration_ng_ml", "signal": "optical_density", "model": "4pl",
                          "unit": "ng/mL"}}],
             figure=True),
        Step("Use run 10's standards to calculate the concentrations of the unknown samples (role = sample); save "
             "as dnase_conc.",
             "8 samples back-calculated. The 6 inside the curve's range land within ~10% of the true values "
             "(0.19 vs 0.20, 1.54 vs 1.56, 6.4 vs 6.25 ng/mL); the lowest and highest are flagged as out of range "
             "and should be re-run at another dilution.",
             {"analysis": "standard_curve", "save_as": "dnase_conc",
              "sql": "SELECT * FROM dnase_elisa WHERE run IN (10, 11)",
              "params": {"signal": "optical_density", "concentration": "concentration_ng_ml", "sample": "sample"}},
             lambda s: true(s["unknowns_out_of_range"] <= 4)),
        Step("Fit a separate curve for each of runs 1-10. How much do the curves vary between runs?",
             "All 10 fits have R2 > 0.99; the inflection point drifts between ~3.7 and ~5 ng/mL and the top "
             "between ~2.2 and ~2.7 OD, which is why every plate needs its own standards.",
             {"analysis": "standard_curve", "sql": "SELECT * FROM dnase_elisa WHERE role = 'standard'",
              "params": {"signal": "optical_density", "concentration": "concentration_ng_ml", "plate": "run"}},
             lambda s: (true(len(s["fit"]) == 10), true(min(f["r_squared"] for f in s["fit"]) > 0.99))),
    ]))

tutorial(Tutorial(
    id="assay-qpcr", domain="assays", dataset="qpcr-myc",
    title="qPCR fold change with the 2^-ddCt method",
    summary="Relative expression of c-myc in kidney vs brain, normalised to GAPDH.",
    learn=["dCt and ddCt", "choosing a calibrator and a reference gene", "replicate QC"],
    steps=[
        Step("Calculate the fold change of c_myc in kidney vs brain, normalised to GAPDH.",
             "dCt (c-myc minus GAPDH) is 6.9 in brain and 4.4 in kidney, so ddCt = -2.5 and c-myc is ~5.6-fold "
             "higher in kidney.",
             {"analysis": "qpcr_ddct", "save_as": "myc_ddct", "sql": "SELECT * FROM qpcr_ct",
              "params": {"sample": "sample", "target": "gene", "ct": "ct", "group": "tissue",
                         "reference_genes": ["GAPDH"], "control": "brain"}},
             lambda s: true(s["targets"] == ["c_myc"])),
        Step("Box plot of the raw Ct values per gene and tissue.",
             "GAPDH Ct is similar in both tissues (~23); c-myc comes up ~3.5 cycles earlier in kidney (27 vs 30.5).",
             {"plot": "boxplot", "sql": "SELECT * FROM qpcr_ct",
              "params": {"x": "gene", "y": "ct", "hue": "tissue", "points": True}}, figure=True),
    ]))

_MARKERS = ("SELECT subject, diagnosis, marker, value FROM ad_csf "
            "UNPIVOT (value FOR marker IN (tau, p_tau, Ab_42))")

tutorial(Tutorial(
    id="bm-roc", domain="biomarkers", dataset="ad-biomarkers",
    title="How well do CSF tau and amyloid detect cognitive impairment?",
    summary="Group comparisons, ROC curves with AUCs and optimal cut-offs, and a combined logistic model.",
    learn=["ROC, AUC and Youden's cut-off", "sensitivity vs specificity", "combining markers"],
    steps=[
        Step("Compare tau, p_tau and Ab_42 between impaired and control participants as box plots.",
             "Tau and p-tau are higher, and amyloid-beta 42 is lower, in impaired participants.",
             {"plot": "boxplot", "sql": _MARKERS,
              "params": {"x": "marker", "y": "value", "hue": "diagnosis", "hue_order": ["control", "impaired"]}},
             figure=True),
        Step("ROC curves for tau, p_tau and Ab_42 for detecting impairment; which is best?",
             "All three discriminate moderately: tau AUC ~0.78, Ab_42 ~0.76, p_tau ~0.72. Each comes with its "
             "Youden cut-off, sensitivity and specificity.",
             [{"analysis": "roc", "sql": _MARKERS,
               "params": {"score": "value", "outcome": "diagnosis", "positive": "impaired", "marker": "marker",
                          "n_boot": 200}},
              {"plot": "roc", "sql": _MARKERS,
               "params": {"score": "value", "outcome": "diagnosis", "positive": "impaired", "marker": "marker"}}],
             figure=True),
        Step("In a logistic model with tau, Ab_42 and APOE4 carrier status together, which ones matter?",
             "Tau (odds ratio ~5.6 per log unit, p ~2e-8) and Ab_42 (OR ~0.61, p ~4e-6) are independent "
             "predictors; APOE4 carrier status adds little once both are in the model (p ~0.2).",
             {"analysis": "regression", "sql": "SELECT * FROM ad_csf",
              "params": {"formula": "impaired ~ tau + Ab_42 + C(apoe4_carrier)",
                         "family": "logistic"}},
             lambda s: true(s["n"] == 333)),
    ]))

tutorial(Tutorial(
    id="stats-factorial", domain="statistics", dataset="tooth-growth",
    title="A two-factor experiment: dose and supplement",
    summary="Box plots, pairwise tests within each dose, and a two-way model with interaction.",
    learn=["choosing a test", "comparisons within strata", "interaction terms"],
    steps=[
        Step("Box plot of tooth length by dose, coloured by supplement.",
             "Length rises with dose for both; orange juice beats ascorbic acid at 0.5 and 1 mg but not at 2 mg.",
             {"plot": "boxplot", "sql": "SELECT * FROM tooth_growth",
              "params": {"x": "dose_mg_per_day", "y": "tooth_length", "hue": "supplement", "points": True}},
             figure=True),
        Step("Compare the two supplements separately at each dose.",
             "Welch t-tests: orange juice gives ~5-6 units longer teeth at 0.5 and 1 mg/day (p ~0.006 and "
             "~0.001), and no difference at 2 mg/day (p ~0.96).",
             {"analysis": "compare_groups", "sql": "SELECT * FROM tooth_growth",
              "params": {"value": "tooth_length", "group": "supplement", "by": "dose_mg_per_day"}},
             lambda s: true(s["groups_tested"] == 3)),
        Step("Fit a two-way model of tooth length on supplement and dose with their interaction.",
             "R2 ~0.79. Dose has the largest effect (+18 at 2 mg vs 0.5 mg); orange juice adds ~5 at low dose, "
             "and the negative interaction at 2 mg/day (-5.3, p ~0.02) cancels that advantage.",
             {"analysis": "regression", "sql": "SELECT * FROM tooth_growth",
              "params": {"formula": "tooth_length ~ C(supplement) * C(dose_mg_per_day)"}},
             lambda s: between(s["r_squared"], 0.75, 0.82)),
    ]))
