"""Proteomics, metabolomics, CRISPR screens and cheminformatics."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, greater, true
from ._sources import DATAHUB, github, github_lfs

domain("proteomics", "Proteomics")
domain("metabolomics", "Metabolomics")
domain("crispr", "CRISPR screens")
domain("chemistry", "Cheminformatics")

CPTAC = "public/brca_cptac_2020"


def _prep_cptac(files, data: Path) -> None:
    import pandas as pd

    w = pd.read_csv(files["cptac_brca_protein.txt"], sep="\t")
    ids = w.pop("Composite.Element.REF").str.split("|", n=1)
    w.insert(0, "gene", ids.str[0])
    w.insert(1, "refseq", ids.str[1])
    w = w.drop_duplicates("gene")
    long = w.drop(columns="refseq").melt(id_vars="gene", var_name="sample", value_name="log2_ratio").dropna()
    long.to_parquet(data / "protein_abundance.parquet", index=False)
    s = pd.read_csv(files["cptac_brca_sample.txt"], sep="\t", comment="#")
    p = pd.read_csv(files["cptac_brca_patient.txt"], sep="\t", comment="#")
    s = s.merge(p, on="PATIENT_ID", how="left")
    out = pd.DataFrame({"sample": s["SAMPLE_ID"], "pam50": s["PAM50"], "stage": s["TUMOR_STAGE"],
                        "er_status": s["ER_UPDATED_CLINICAL_STATUS"].str.lower(),
                        "her2_status": s["ERBB2_UPDATED_CLINICAL_STATUS"].str.lower(),
                        "erbb2_amplified": s["ERBB2_GENE_AMPLIFIED"].map({1: "yes", 0: "no"}),
                        "tumour_purity": s["ESTIMATE_TUMORPURITY"], "tmt_plex": s["TMT_PLEX"]})
    out.to_csv(data / "tumours.csv", index=False)


dataset(Dataset(
    key="cptac-brca-proteome",
    title="CPTAC breast cancer proteome (TMT mass spectrometry)",
    description=("Global proteome of 122 breast tumours from the Clinical Proteomic Tumor Analysis Consortium: "
                 "~9,700 proteins quantified by TMT-11 mass spectrometry, as log2 ratios to a common reference, with "
                 "PAM50 subtype, receptor status and ERBB2 amplification."),
    citation="Krug et al., Cell 2020;183:1436 (CPTAC); via cBioPortal datahub brca_cptac_2020",
    license="CPTAC data: public, no restrictions (cite the consortium); datahub ODbL",
    homepage="https://www.cbioportal.org/study/summary?id=brca_cptac_2020",
    remotes=[Remote("cptac_brca_protein.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{CPTAC}/data_protein_quantification.txt"),
                    "8bef626ce67ff1f70dd229f6a9f88e3bd99284ea38f82ea8eff9348e72bb6a23", 8.8),
             Remote("cptac_brca_sample.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{CPTAC}/data_clinical_sample.txt"),
                    "f28568f1608c9f63dfeceed0ea301e29ee2dea0efbd88bd826fa2510434896cd", 0.02),
             Remote("cptac_brca_patient.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{CPTAC}/data_clinical_patient.txt"),
                    "d9b0dee7ee144105a3fdd37b3573a76558114ec1d8e6fa7262117657517a1275", 0.03)],
    prepare=_prep_cptac,
    dictionary={"tables": {
        "protein_abundance": {"description": "long: one row per protein x tumour (missing values left out)",
                              "columns": {"gene": "gene symbol of the protein",
                                          "log2_ratio": "log2 TMT ratio to the common reference (already log, centred)"}},
        "tumours": {"description": "one row per tumour", "columns": {
            "pam50": "LumA, LumB, Her2, Basal or Normal-like", "er_status": "positive/negative",
            "her2_status": "clinical HER2: positive/negative/equivocal", "erbb2_amplified": "yes/no (from DNA)",
            "tmt_plex": "TMT batch (a possible batch effect)"}},
    }},
))


def _prep_metab(files, data: Path) -> None:
    import pandas as pd

    w = pd.read_csv(files["plasma_breast_cancer.csv"])
    w.columns = [c.strip() for c in w.columns]
    w = w.rename(columns={"Name": "sample", "Label": "diagnosis"})
    w["diagnosis"] = w["diagnosis"].str.lower()
    w[["sample", "diagnosis"]].to_csv(data / "subjects.csv", index=False)
    long = w.drop(columns="diagnosis").melt(id_vars="sample", var_name="metabolite", value_name="abundance")
    long.dropna().to_csv(data / "metabolites.csv", index=False)


dataset(Dataset(
    key="plasma-metabolome",
    title="Plasma metabolomics: breast cancer vs healthy controls",
    description=("Targeted LC-MS measurements of 227 plasma metabolites in 126 breast cancer patients and 81 "
                 "healthy women (relative abundances), as distributed with the lilikoi package."),
    citation="Fang et al., GigaScience 2018 (lilikoi); data from Huang et al., Clin Cancer Res 2016",
    license="GPL-2 (lilikoi R package)",
    homepage="https://cran.r-project.org/package=lilikoi",
    remotes=[Remote("plasma_breast_cancer.csv",
                    github("cran/lilikoi", "1caf63620ae215bfc9fa696b5c96ca8a4191f53f",
                           "inst/extdata/plasma_breast_cancer.csv"),
                    "9e87ecdd0026f4a0b0bc77bb8e462f9da08036528e491cb6fd87c5962c02913f", 0.6)],
    prepare=_prep_metab,
    dictionary={"tables": {
        "metabolites": {"description": "long: one row per subject x metabolite",
                        "columns": {"abundance": "relative abundance (not logged)"}},
        "subjects": {"description": "one row per subject", "columns": {"diagnosis": "cancer or normal"}},
    }},
))

MAGECK = "96a0f4a9bd7b15e138c1efe3e3585436da871e5b"  # liulab/mageck on bitbucket


def _prep_crispr(files, data: Path) -> None:
    import pandas as pd

    w = pd.read_csv(files["mageck_leukemia.csv"])
    long = w.melt(id_vars=["sgRNA", "Gene"], var_name="sample", value_name="count")
    long.columns = ["guide", "gene", "sample", "count"]
    long.to_csv(data / "guide_counts.csv", index=False)
    s = pd.DataFrame({"sample": [c for c in w.columns[2:]]})
    s["cell_line"] = s["sample"].str.split(".").str[0]
    s["timepoint"] = s["sample"].str.split(".").str[1]
    s.to_csv(data / "samples.csv", index=False)


dataset(Dataset(
    key="crispr-leukemia",
    title="Genome-wide CRISPR knockout screen in leukaemia cells (subset)",
    description=("Guide read counts from the Wang et al. 2014 knockout screen in HL-60 and KBM-7 cells, before "
                 "(initial) and after (final) ~2 weeks of growth: guides against essential genes drop out. This "
                 "is the 10,000-guide subset that ships as the MAGeCK demo."),
    citation="Wang et al., Science 2014;343:80; Li et al., Genome Biology 2014 (MAGeCK demo data)",
    license="BSD-3-Clause (MAGeCK)",
    homepage="https://sourceforge.net/projects/mageck/",
    remotes=[Remote("mageck_leukemia.csv",
                    f"https://bitbucket.org/liulab/mageck/raw/{MAGECK}/demo/demo3/leukemia.new.csv",
                    "bfc588bd69c7e774f8f724d20abd247f811a1b190a82cfd7036ac0937900b4c6", 0.4)],
    prepare=_prep_crispr,
    dictionary={"tables": {
        "guide_counts": {"description": "long: one row per guide x sample", "columns": {
            "guide": "sgRNA id", "gene": "target gene", "count": "raw sequencing reads"}},
        "samples": {"description": "one row per sample", "columns": {
            "cell_line": "HL60 or KBM7", "timepoint": "initial or final"}},
    }},
))


def _prep_delaney(files, data: Path) -> None:
    import pandas as pd

    d = pd.read_csv(files["delaney-processed.csv"])
    d.columns = ["compound", "esol_predicted_logS", "min_degree", "molecular_weight", "h_bond_donors", "rings",
                 "rotatable_bonds", "polar_surface_area", "measured_logS", "smiles"]
    d["smiles"] = d["smiles"].str.strip()
    d.to_csv(data / "solubility.csv", index=False)


dataset(Dataset(
    key="delaney-solubility",
    title="ESOL: aqueous solubility of 1,128 small molecules",
    description=("Measured aqueous solubility (log mol/L) of 1,128 organic compounds with SMILES and simple "
                 "descriptors (weight, H-bond donors, rings, rotatable bonds, polar surface area), plus the ESOL "
                 "model's prediction. A MoleculeNet benchmark."),
    citation="Delaney, J Chem Inf Comput Sci 2004;44:1000; Wu et al., MoleculeNet, Chem Sci 2018",
    license="MIT (DeepChem / MoleculeNet distribution)",
    homepage="https://moleculenet.org/datasets-1",
    remotes=[Remote("delaney-processed.csv",
                    "https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/delaney-processed.csv",
                    "8c06a76f0c6487d29ab0f903e6a7a7139f189ab3c1178f159c8be8964602f189", 0.1)],
    prepare=_prep_delaney,
    dictionary={"tables": {"solubility": {"description": "one row per compound", "columns": {
        "measured_logS": "measured log10 solubility (mol/L); higher = more soluble",
        "esol_predicted_logS": "ESOL model prediction", "polar_surface_area": "topological polar surface area (A^2)",
        "smiles": "structure as SMILES"}}}},
))

# --------------------------------------------------------------------------------------------- tutorials

_SUBTYPE = ("SELECT p.gene, p.sample, p.log2_ratio, t.pam50 FROM protein_abundance p JOIN tumours t USING (sample) "
            "WHERE t.pam50 IN ('Basal', 'LumA')")

tutorial(Tutorial(
    id="prot-subtypes", domain="proteomics", dataset="cptac-brca-proteome",
    title="Which proteins separate basal from luminal breast tumours?",
    summary="PCA of the proteome by subtype, a moderated t-test with a volcano plot, and a single-protein check.",
    learn=["working with TMT log ratios (no further log)", "moderated t-tests and FDR", "PCA by subtype"],
    steps=[
        Step("PCA of the proteome coloured by PAM50 subtype (1,000 most variable proteins).",
             "Basal tumours separate from luminal A/B along PC1 (16% of variance).",
             {"plot": "pca", "sql": ("SELECT p.gene, p.sample, p.log2_ratio, t.pam50 FROM protein_abundance p "
                                     "JOIN tumours t USING (sample)"),
              "params": {"sample": "sample", "feature": "gene", "value": "log2_ratio", "hue": "pam50",
                         "top_variable": 1000}}, figure=True),
        Step("Compare basal vs luminal A tumours protein by protein; save as basal_vs_luma.",
             "29 basal vs 57 luminal A tumours: ~4,800 of 9,700 proteins differ at FDR < 5%. Down in basal: the "
             "luminal programme (FOXA1, GATA3, SPDEF, MLPH, MAPT, INPP4B); up: proliferation proteins (TRIP13, "
             "ANLN, KIF2C, NCAPG).",
             {"analysis": "differential_features", "save_as": "basal_vs_luma", "sql": _SUBTYPE,
              "params": {"feature": "gene", "sample": "sample", "value": "log2_ratio", "group": "pam50",
                         "case": "Basal", "control": "LumA", "method": "moderated_t", "transform": "none"}},
             lambda s: (greater(s["significant_padj_0.05"], 2000),
                        true({"FOXA1", "GATA3"} <= {t["feature"] for t in s["top"]}))),
        Step("Volcano plot of that comparison, labelling ESR1, GATA3, FOXA1 and FOXC1.",
             "Luminal transcription factors sit far left, basal markers far right.",
             {"plot": "volcano", "sql": "SELECT * FROM results.basal_vs_luma",
              "params": {"fc": "log2fc", "p": "padj", "label": "feature",
                         "highlight": ["ESR1", "GATA3", "FOXA1", "FOXC1"]}}, figure=True),
        Step("Box plot of ERBB2 protein by clinical HER2 status.",
             "HER2-positive tumours (13) have far more ERBB2 protein than negative ones (82); the 8 equivocal "
             "cases mostly look negative at the protein level (Kruskal-Wallis p ~1e-7).",
             {"plot": "boxplot", "sql": ("SELECT t.her2_status, p.log2_ratio AS ERBB2 FROM protein_abundance p "
                                         "JOIN tumours t USING (sample) WHERE p.gene = 'ERBB2' AND t.her2_status IS NOT NULL"),
              "params": {"x": "her2_status", "y": "ERBB2", "order": ["negative", "equivocal", "positive"],
                         "points": True}}, figure=True),
    ]))

_METAB = ("SELECT m.sample, m.metabolite, m.abundance, s.diagnosis FROM metabolites m JOIN subjects s USING (sample)")

tutorial(Tutorial(
    id="metab-case-control", domain="metabolomics", dataset="plasma-metabolome",
    title="Which plasma metabolites differ in breast cancer?",
    summary="Log-transform, test every metabolite, show a volcano and a PCA, then check the best one as a biomarker.",
    learn=["log-transforming intensities", "multiple testing", "PCA score plots", "from hit to biomarker (ROC)"],
    steps=[
        Step("Compare every metabolite between cancer and normal; save as metab_de.",
             "84 of 227 metabolites differ at FDR < 5% after log2 transformation. Lower in cancer: "
             "glycerol-3-phosphate, glutamate, aspartate, pentosidine; higher: hypotaurine, asparagine, cysteine.",
             {"analysis": "differential_features", "save_as": "metab_de", "sql": _METAB,
              "params": {"feature": "metabolite", "sample": "sample", "value": "abundance", "group": "diagnosis",
                         "case": "cancer", "control": "normal", "method": "welch", "transform": "log2"}},
             lambda s: between(s["significant_padj_0.05"], 40, 140)),
        Step("Volcano plot with the top 10 labelled.",
             "Ten metabolites change more than 2-fold: glycerol-3-phosphate, glutamate and pentosidine down; "
             "hypotaurine and asparagine up.",
             {"plot": "volcano", "sql": "SELECT * FROM results.metab_de",
              "params": {"fc": "log2fc", "p": "padj", "label": "feature", "top_n": 10}}, figure=True),
        Step("PCA of log-scaled metabolite profiles coloured by diagnosis.",
             "Cancer and normal samples overlap: no single component dominates (PC1 ~9%), so the differences are "
             "spread over many metabolites.",
             {"plot": "pca", "sql": ("SELECT m.sample, m.metabolite, ln(m.abundance + 1e-6) AS log_abundance, "
                                     "s.diagnosis FROM metabolites m JOIN subjects s USING (sample)"),
              "params": {"sample": "sample", "feature": "metabolite", "value": "log_abundance", "hue": "diagnosis"}},
             figure=True),
    ]))

_CRISPR = ("SELECT c.guide, c.gene, c.sample, c.count, s.timepoint FROM guide_counts c JOIN samples s USING (sample)")

tutorial(Tutorial(
    id="crispr-essential", domain="crispr", dataset="crispr-leukemia",
    title="Find essential genes in a CRISPR knockout screen",
    summary="Screen QC, MAGeCK-style hit calling (final vs initial), a rank plot and a guide-level look at one hit.",
    learn=["read-count QC (zeros, Gini)", "guide fold changes and robust rank aggregation", "essential-gene dropout"],
    steps=[
        Step("Find genes whose guides drop out between the initial and final time points (both cell lines as "
             "replicates); save as screen.",
             "9,973 guides for 1,000 genes (the demo covers gene names A-C only). 60 genes are depleted at FDR "
             "< 10%, led by core-essential genes such as the anaphase-promoting complex (ANAPC2, ANAPC4), BUB3, "
             "BUD31 and ARL2; nothing is enriched.",
             {"analysis": "crispr_screen", "save_as": "screen", "sql": _CRISPR,
              "params": {"guide": "guide", "gene": "gene", "sample": "sample", "count": "count", "group": "timepoint",
                         "case": "final", "control": "initial"}},
             lambda s: (between(s["depleted_fdr_0.1"], 30, 120),
                        true({"ANAPC4", "BUB3"} <= {t["gene"] for t in s["top_depleted"]}))),
        Step("Rank plot of gene fold changes, labelling the top 10 depleted genes.",
             "Most genes sit near zero, with a tail of strongly depleted essential genes.",
             {"plot": "rank", "sql": "SELECT gene, lfc FROM results.screen",
              "params": {"value": "lfc", "label": "gene", "top_n": 10, "ascending": True}}, figure=True),
        Step("Show the screen QC table: reads, zero-count guides and Gini index per sample.",
             "All four samples have < 1% zero-count guides and Gini ~0.34-0.37; the final samples were sequenced "
             "~2.5x deeper, which the size factors correct.",
             {"query": "SELECT * FROM results.screen_qc"}, lambda df: true(len(df) == 4)),
    ]))

tutorial(Tutorial(
    id="chem-solubility", domain="chemistry", dataset="delaney-solubility",
    title="What makes a molecule soluble?",
    summary="Distribution of solubility, how well ESOL predicts it, and which descriptors matter.",
    learn=["descriptor-property relationships", "model vs measurement", "multiple regression"],
    steps=[
        Step("Histogram of measured solubility.",
             "logS spans about -11.6 to +1.6 (median -2.9).",
             {"plot": "histogram", "sql": "SELECT measured_logS FROM solubility",
              "params": {"x": "measured_logS"}}, figure=True),
        Step("Scatter of ESOL-predicted against measured solubility with the correlation.",
             "A strong linear relationship (Pearson r = 0.91).",
             {"plot": "scatter", "sql": "SELECT * FROM solubility",
              "params": {"x": "measured_logS", "y": "esol_predicted_logS", "fit": "linear", "corr": "pearson"}},
             figure=True),
        Step("Regress measured solubility on molecular weight, rings, rotatable bonds, H-bond donors and polar "
             "surface area.",
             "R2 ~0.68. Each extra ring lowers logS by ~0.47, each 100 Da by ~1.3 and each rotatable bond by "
             "~0.15; polar surface area raises it; H-bond donors add nothing once PSA is in the model.",
             {"analysis": "regression", "sql": "SELECT * FROM solubility",
              "params": {"formula": ("measured_logS ~ molecular_weight + rings + rotatable_bonds + h_bond_donors "
                                     "+ polar_surface_area")}},
             lambda s: between(s["r_squared"], 0.6, 0.75)),
    ]))
