"""Somatic variants (METABRIC), Cell Painting image profiles (JUMP pilot) and flow cytometry (FlowKit sample)."""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, greater, less, true
from ._sources import DATAHUB, github, github_lfs

domain("variants", "Somatic and germline variants")
domain("imaging", "Imaging and high-content screening")
domain("flow", "Flow cytometry")

MB = "public/brca_metabric"
_CODING = ("Missense_Mutation", "Nonsense_Mutation", "Frame_Shift_Del", "Frame_Shift_Ins", "Splice_Site",
           "In_Frame_Del", "In_Frame_Ins", "Nonstop_Mutation", "Translation_Start_Site")


def _prep_metabric(files, data: Path) -> None:
    import pandas as pd

    path = files["metabric_mutations.txt"]
    with open(path) as fh:
        first = fh.readline()
    sequenced = first.split(":", 1)[1].split() if first.startswith("#Sequenced") else None
    m = pd.read_csv(path, sep="\t", comment="#", low_memory=False)
    m = m[m["Variant_Classification"].isin(_CODING)]
    out = pd.DataFrame({"sample": m["Tumor_Sample_Barcode"], "gene": m["Hugo_Symbol"],
                        "variant_class": m["Variant_Classification"], "protein_change": m["HGVSp_Short"],
                        "chrom": m["Chromosome"].astype(str), "position": m["Start_Position"],
                        "ref": m["Reference_Allele"], "alt": m["Tumor_Seq_Allele2"],
                        })
    out.to_csv(data / "mutations.csv", index=False)
    s = pd.read_csv(files["metabric_sample.txt"], sep="\t", comment="#")
    p = pd.read_csv(files["metabric_patient.txt"], sep="\t", comment="#")
    t = s.merge(p, on="PATIENT_ID", how="left")
    t = pd.DataFrame({
        "sample": t["SAMPLE_ID"], "pam50": t["CLAUDIN_SUBTYPE"], "er_status": t["ER_STATUS"].str.lower(),
        "her2_status": t["HER2_STATUS"].str.lower(), "grade": t["GRADE"], "age": t["AGE_AT_DIAGNOSIS"],
        "tmb": t["TMB_NONSYNONYMOUS"], "os_months": t["OS_MONTHS"],
        "died": t["OS_STATUS"].astype(str).str.startswith("1").astype("Int64").where(t["OS_STATUS"].notna()),
        "died_of_cancer": (t["VITAL_STATUS"] == "Died of Disease").astype(int).where(t["VITAL_STATUS"].notna()),
        "sequenced": t["SAMPLE_ID"].isin(set(sequenced) if sequenced else set(out["sample"])).map({True: "yes", False: "no"})})
    t.to_csv(data / "tumours.csv", index=False)


dataset(Dataset(
    key="metabric-mutations",
    title="METABRIC: somatic mutations in 2,500 breast cancers",
    description=("Targeted sequencing of 173 breast-cancer genes in ~2,500 primary tumours from the METABRIC "
                 "cohort, with PAM50 subtype, receptor status, grade and up to 30 years of survival follow-up. "
                 "Coding mutations only (silent and non-coding changes removed)."),
    citation="Pereira et al., Nat Commun 2016;7:11479; Curtis et al., Nature 2012 (via cBioPortal datahub)",
    license="Open data released with the publications; cBioPortal datahub ODbL",
    homepage="https://www.cbioportal.org/study/summary?id=brca_metabric",
    remotes=[Remote("metabric_mutations.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{MB}/data_mutations.txt"),
                    "e8b9386b8f0a8f71de1e24ef1180de965705ee7f8a86ff414298dde3f66a1a12", 4.0),
             Remote("metabric_sample.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{MB}/data_clinical_sample.txt"),
                    "9a2291e065e2a0a5337b4eaeb09836e70b1bc3e1ed17714a013b53515697e6dc", 0.3),
             Remote("metabric_patient.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{MB}/data_clinical_patient.txt"),
                    "2a6bbadc6e4b2b07c0505559d438da959fc5c9aba55c7194abc394e2d6454995", 0.4)],
    prepare=_prep_metabric,
    dictionary={"tables": {
        "mutations": {"description": "one row per coding mutation (a tumour can have several per gene)",
                      "columns": {"variant_class": "Missense_Mutation, Nonsense_Mutation, Frame_Shift_Del ...",
                                  "protein_change": "e.g. p.H1047R"}},
        "tumours": {"description": "one row per tumour. Use sequenced = 'yes' as the denominator for frequencies",
                    "columns": {"pam50": "LumA, LumB, Her2, Basal, claudin-low, Normal, NC",
                                "os_months": "overall survival time (months)", "died": "1 = died (any cause)",
                                "died_of_cancer": "1 = died of breast cancer", "tmb": "mutations per Mb"}},
    }},
))

CPG = "https://cellpainting-gallery.s3.amazonaws.com/cpg0000-jump-pilot/source_4/workspace/profiles/2020_11_04_CPJUMP1"
_KEEP = ["Cells_Number_Object_Number", "Cells_AreaShape_Area", "Nuclei_AreaShape_Area", "Cells_AreaShape_Eccentricity",
         "Cells_Intensity_MeanIntensity_DNA", "Cells_Intensity_MeanIntensity_Mito", "Cells_Intensity_MeanIntensity_ER",
         "Cells_Intensity_MeanIntensity_AGP", "Cells_Intensity_MeanIntensity_RNA", "Nuclei_Intensity_IntegratedIntensity_DNA"]


def _prep_cpjump(files, data: Path) -> None:
    import pandas as pd

    d = pd.read_csv(files["BR00116991_augmented.csv.gz"])
    d["Metadata_control_type"] = d["Metadata_control_type"].fillna("treatment")
    meta = {"Metadata_Well": "well", "Metadata_pert_iname": "compound", "Metadata_gene": "target_gene",
            "Metadata_pert_type": "perturbation_type", "Metadata_control_type": "control_type",
            "Metadata_smiles": "smiles"}
    w = d[list(meta) + _KEEP].rename(columns=meta)
    w = w.rename(columns={"Cells_Number_Object_Number": "cell_count"})
    w.to_csv(data / "wells.csv", index=False)
    feats = [c for c in d.columns if not c.startswith("Metadata_")]
    long = d[["Metadata_Well"] + feats].melt(id_vars="Metadata_Well", var_name="feature", value_name="value")
    long = long.rename(columns={"Metadata_Well": "well"}).dropna()
    long.to_parquet(data / "features.parquet", index=False)


dataset(Dataset(
    key="cell-painting",
    title="Cell Painting: one compound plate from the JUMP pilot",
    description=("Image-based profiles of U2OS cells treated with 302 compounds on one 384-well plate "
                 "(BR00116991) of the JUMP-Cell Painting pilot (CPJUMP1): ~5,800 CellProfiler features per well "
                 "averaged over cells, with DMSO negative controls and positive-control compounds."),
    citation="Chandrasekaran et al., Nat Methods 2024 (CPJUMP1); Cell Painting Gallery cpg0000",
    license="CC0 1.0 (Cell Painting Gallery)",
    homepage="https://github.com/jump-cellpainting/2024_Chandrasekaran_NatureMethods",
    remotes=[Remote("BR00116991_augmented.csv.gz", f"{CPG}/BR00116991/BR00116991_augmented.csv.gz",
                    "85f9b12c2a1ee9170dec31f8aad968bc6e644c738f2c3b15dfddaa8a0fd0bafe", 7.2)],
    prepare=_prep_cpjump,
    dictionary={"tables": {
        "wells": {"description": "one row per well: metadata plus 10 interpretable features",
                  "columns": {"cell_count": "cells per image (mean)", "compound": "compound name (DMSO = vehicle)",
                              "control_type": "negcon (DMSO), poscon_cp, poscon_diverse, poscon_orf or treatment",
                              "target_gene": "annotated target of the compound"}},
        "features": {"description": "long: every CellProfiler feature (~5,800) per well, for PCA/heatmaps",
                     "columns": {"feature": "Compartment_Measurement_Channel...", "value": "well mean"}},
    }},
))

FLOWKIT = "f2159043b6a56e527d4baacf97490caf8354618e"


def _prep_flow(files, data: Path) -> None:
    shutil.copy(files["ics_sample.fcs"], data / "ics_sample.fcs")


dataset(Dataset(
    key="flow-ics",
    title="Flow cytometry: an 8-colour T-cell stimulation sample",
    description=("One FCS file (290,000 events) from an 8-colour intracellular cytokine staining panel: CD3, CD4, "
                 "CD8, a viability dye (Aqua Amine), CD107a, IFN-gamma, TNF-alpha and IL-2, plus scatter. Raw, "
                 "uncompensated values."),
    citation="FlowKit example data (White et al., Front Immunol 2021)",
    license="BSD-3-Clause (FlowKit)",
    homepage="https://github.com/whitews/FlowKit",
    remotes=[Remote("ics_sample.fcs", github("whitews/FlowKit", FLOWKIT,
                                             "data/8_color_data_set/fcs_files/101_DEN084Y5_15_E01_008_clean.fcs"),
                    "55e2e1231e6a2b310856ef0722b59bb938277c446fe392f53dc007983ecead6d", 17.4)],
    prepare=_prep_flow,
    dictionary={},
))

# --------------------------------------------------------------------------------------------- tutorials

_FREQ = ("SELECT m.gene, count(DISTINCT m.sample) AS tumours, "
         "round(100.0 * count(DISTINCT m.sample) / (SELECT count(*) FROM tumours WHERE sequenced = 'yes'), 1) AS pct "
         "FROM mutations m GROUP BY 1 ORDER BY 2 DESC LIMIT 15")

tutorial(Tutorial(
    id="var-landscape", domain="variants", dataset="metabric-mutations",
    title="The mutational landscape of breast cancer",
    summary="Most frequently mutated genes, an oncoprint, subtype differences and a survival comparison.",
    learn=["mutation frequency with the right denominator", "oncoprints", "mutation vs subtype", "mutation and survival"],
    steps=[
        Step("Which genes are mutated most often? Give the percentage of sequenced tumours.",
             "Of 2,509 sequenced tumours, PIK3CA (39%) and TP53 (34%) dominate, then MUC16, AHNAK2, SYNE1, KMT2C, "
             "GATA3, MAP3K1 and CDH1 (9-16%).",
             {"query": _FREQ},
             lambda df: true(set(df["gene"].head(2)) == {"PIK3CA", "TP53"})),
        Step("Oncoprint of the 15 most mutated genes.",
             "PIK3CA and TP53 mutations tend not to co-occur; missense changes dominate.",
             {"plot": "oncoprint", "sql": "SELECT sample, gene, variant_class FROM mutations",
              "params": {"sample": "sample", "gene": "gene", "alteration": "variant_class", "top_n": 15}},
             figure=True),
        Step("Is TP53 mutation more common in basal tumours than luminal A? Test it.",
             "Yes, dramatically: 84% of basal tumours carry a TP53 mutation vs 12% of luminal A (odds ratio ~41, "
             "p ~ 1e-93).",
             {"analysis": "contingency", "sql": (
                 "SELECT t.pam50, CASE WHEN m.sample IS NULL THEN 'wild type' ELSE 'mutated' END AS TP53 "
                 "FROM tumours t LEFT JOIN (SELECT DISTINCT sample FROM mutations WHERE gene = 'TP53') m USING (sample) "
                 "WHERE t.sequenced = 'yes' AND t.pam50 IN ('Basal', 'LumA')"),
              "params": {"row": "pam50", "col": "TP53", "row_order": ["Basal", "LumA"],
                         "col_order": ["mutated", "wild type"]}},
             lambda s: less(s["result"]["p"], 1e-20)),
        Step("Do patients with TP53-mutant tumours die of breast cancer sooner? Kaplan-Meier by TP53 status.",
             "Yes: TP53-mutant tumours have clearly worse breast-cancer-specific survival (log-rank p ~ 6e-14).",
             {"plot": "kaplan_meier", "sql": (
                 "SELECT t.os_months / 12 AS years, t.died_of_cancer, CASE WHEN m.sample IS NULL THEN 'TP53 wild type' "
                 "ELSE 'TP53 mutant' END AS tp53 FROM tumours t LEFT JOIN (SELECT DISTINCT sample FROM mutations "
                 "WHERE gene = 'TP53') m USING (sample) WHERE t.sequenced = 'yes' AND t.os_months IS NOT NULL"),
              "params": {"time": "years", "event": "died_of_cancer", "group": "tp53", "time_unit": "years",
                         "risk_table": True}},
             lambda s: less(s["logrank_p"], 1e-5), figure=True),
    ]))

tutorial(Tutorial(
    id="var-hotspots", domain="variants", dataset="metabric-mutations",
    title="Hotspot mutations and mutational burden",
    summary="Which exact PIK3CA changes recur, and which subtypes carry the most mutations?",
    learn=["hotspots vs scattered loss-of-function", "tumour mutational burden"],
    steps=[
        Step("Bar chart of the 10 most common PIK3CA protein changes.",
             "H1047R (424 tumours) is by far the most common, then E545K (174) and E542K (99): classic activating "
             "hotspots in the kinase and helical domains.",
             {"plot": "bar", "sql": ("SELECT protein_change, count(*) AS tumours FROM mutations WHERE gene = 'PIK3CA' "
                                     "GROUP BY 1 ORDER BY 2 DESC LIMIT 10"),
              "params": {"x": "protein_change", "y": "tumours", "sort": "desc"}},
             lambda s: true(s["rows_plotted"] == 10), figure=True),
        Step("Box plot of tumour mutational burden by PAM50 subtype.",
             "Subtypes differ (Kruskal-Wallis p ~ 1e-21): HER2-enriched tumours carry the most mutations per Mb "
             "and claudin-low the fewest. On a 173-gene panel TMB comes in coarse steps, so several medians tie.",
             {"plot": "boxplot", "sql": ("SELECT pam50, tmb FROM tumours WHERE sequenced = 'yes' AND pam50 IN "
                                         "('LumA', 'LumB', 'Her2', 'Basal', 'claudin-low', 'Normal')"),
              "params": {"x": "pam50", "y": "tmb", "log_y": True,
                         "order": ["LumA", "LumB", "Her2", "Basal", "claudin-low", "Normal"]}},
             lambda s: less(s["test"]["p"], 1e-5), figure=True),
    ]))

tutorial(Tutorial(
    id="img-plate", domain="imaging", dataset="cell-painting",
    title="Cell Painting plate QC and hit finding",
    summary="A plate map of cell counts, toxic compounds vs DMSO, and a PCA of the morphological profiles.",
    learn=["plate maps for QC", "normalising to plate controls", "profiling with thousands of features"],
    steps=[
        Step("Plate heatmap of cell count per well.",
             "Most wells look alike; a handful of compound wells are nearly empty, and edge wells average slightly "
             "more cells than interior ones (83 vs 74).",
             {"plot": "plate_heatmap", "sql": "SELECT well, cell_count FROM wells",
              "params": {"value": "cell_count", "well": "well"}}, figure=True),
        Step("Which compounds reduce cell count the most relative to DMSO? Show the bottom 10 as percent of the "
             "DMSO median.",
             "Ponatinib, AR-12 and CYT-997 (a tubulin binder) leave only ~20% of the DMSO cell count; romidepsin "
             "and puromycin ~30%.",
             {"query": ("WITH d AS (SELECT median(cell_count) AS m FROM wells WHERE compound = 'DMSO') "
                        "SELECT compound, target_gene, round(100 * avg(cell_count) / any_value(d.m), 1) AS pct_of_dmso "
                        "FROM wells, d WHERE compound <> 'DMSO' GROUP BY 1, 2 ORDER BY 3 LIMIT 10")},
             lambda df: less(df["pct_of_dmso"].iloc[0], 50)),
        Step("PCA of the cell and nucleus features, coloured by control type.",
             "DMSO wells cluster together; positive controls and strong compounds move away from them.",
             {"plot": "pca", "sql": ("SELECT f.well, f.feature, f.value, w.control_type FROM features f "
                                     "JOIN wells w USING (well) WHERE f.feature NOT LIKE 'Cytoplasm%'"),
              "params": {"sample": "well", "feature": "feature", "value": "value", "hue": "control_type",
                         "top_variable": 1000}}, figure=True),
    ]))

_CH = {"cd3": '"CD3 APC-H7 FLR-A"', "cd4": '"CD4 PE-Cy7 FLR-A"', "cd8": '"CD8 PerCP-Cy55 FLR-A"',
       "live": '"Aqua Amine FLR-A"'}

tutorial(Tutorial(
    id="flow-tcells", domain="flow", dataset="flow-ics",
    title="Find CD4 and CD8 T cells in a flow file",
    summary="Scatter plot of all events, then CD4 vs CD8 among CD3+ cells with quadrant percentages.",
    learn=["FSC/SSC and density plots", "arcsinh display", "quadrant gates (and why they are judgement calls)"],
    steps=[
        Step("Density plot of forward vs side scatter.",
             "A dense lymphocyte cloud at low side scatter, debris at low forward scatter.",
             {"plot": "density2d", "sql": 'SELECT "FSC-A", "SSC-A" FROM ics_sample',
              "params": {"x": "FSC-A", "y": "SSC-A", "transform": "none"}}, figure=True),
        Step("Among CD3-positive cells (CD3 above 1000), plot CD4 vs CD8 with quadrant gates at 1000.",
             "~114,000 CD3+ events: 63% CD4+CD8-, 10% CD4-CD8+ and 23% apparently double positive. That large "
             "double-positive quadrant is mostly spillover, because these values are uncompensated: a real "
             "analysis compensates first, and these thresholds are illustrative, not validated gates.",
             {"plot": "density2d", "sql": (f'SELECT {_CH["cd4"]} AS CD4, {_CH["cd8"]} AS CD8 FROM ics_sample '
                                           f'WHERE {_CH["cd3"]} > 1000'),
              "params": {"x": "CD4", "y": "CD8", "gate_x": 1000, "gate_y": 1000}}, figure=True),
    ]))
