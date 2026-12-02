"""Copy number: TCGA breast cancer segments (1,000+ tumours) and one tumour's raw CNVkit bins."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, greater, true
from ._sources import DATAHUB, HG19_REFFLAT, github, github_lfs, write_gene_table

domain("copy-number", "Copy number (CNV)")

_STUDY = "public/brca_tcga_pan_can_atlas_2018"


def _prep_tcga(files, data: Path) -> None:
    import pandas as pd

    seg = pd.read_csv(files["data_cna_hg19.seg"], sep="\t")
    seg.columns = ["sample", "chrom", "start", "end", "num_markers", "seg_mean"]
    seg.to_parquet(data / "segments.parquet", index=False)
    smp = pd.read_csv(files["data_clinical_sample.txt"], sep="\t", comment="#")
    pat = pd.read_csv(files["data_clinical_patient.txt"], sep="\t", comment="#")
    t = smp[["SAMPLE_ID", "PATIENT_ID", "CANCER_TYPE_DETAILED", "ANEUPLOIDY_SCORE", "TMB_NONSYNONYMOUS"]].merge(
        pat[["PATIENT_ID", "SUBTYPE", "AGE", "AJCC_PATHOLOGIC_TUMOR_STAGE", "OS_STATUS", "OS_MONTHS"]],
        on="PATIENT_ID", how="left")
    t.columns = ["sample", "patient", "histology", "aneuploidy_score", "tmb", "subtype", "age", "stage",
                 "os_status", "os_months"]
    t["subtype"] = t["subtype"].str.replace("BRCA_", "", regex=False)
    t.to_csv(data / "tumours.csv", index=False)
    write_gene_table(files["hg19_refFlat.txt.gz"], data / "genes.csv")


def _prep_cnvkit(files, data: Path) -> None:
    import pandas as pd

    b = pd.read_csv(files["p2-20_1.cnr"], sep="\t")
    b.to_csv(data / "tumour_bins.csv", index=False)
    write_gene_table(files["hg19_refFlat.txt.gz"], data / "genes.csv")


_GENES_DOC = {"description": "human genes (UCSC refFlat, hg19): one row per gene symbol with its span",
              "columns": {"chrom": "chromosome without 'chr' (1-22, X, Y)", "start": "gene start (bp, hg19)",
                          "end": "gene end (bp, hg19)"}}

dataset(Dataset(
    key="tcga-brca-cnv",
    title="TCGA breast cancer copy number (PanCancer Atlas)",
    description=("Copy-number segments for 1,080 breast tumours from The Cancer Genome Atlas (Affymetrix SNP6, "
                 "hg19), with PAM50 subtype, age, stage and survival, and a table of gene positions. Segment "
                 "means are log2(tumour / normal) ratios; nothing is called yet."),
    citation=("The Cancer Genome Atlas Network, PanCancer Atlas (Hoadley et al., Cell 2018), via the cBioPortal "
              "datahub; hg19 gene positions from UCSC refFlat (Illumina iGenomes)"),
    license="TCGA open-access data (no restrictions); cBioPortal datahub files under ODbL",
    homepage="https://www.cbioportal.org/study/summary?id=brca_tcga_pan_can_atlas_2018",
    remotes=[
        Remote("data_cna_hg19.seg", github_lfs("cBioPortal/datahub", DATAHUB, f"{_STUDY}/data_cna_hg19.seg"),
               "09f09ca0f7d6961910d9d83882ae12e5ef04ff64fa422fa6a0ec2d0bdac43240", 10.2),
        Remote("data_clinical_sample.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{_STUDY}/data_clinical_sample.txt"),
               "e96e6e4895a6ddcdb31d508a9e8f5676ca78ce396d2f82cd111a286a17e75ca6", 0.2),
        Remote("data_clinical_patient.txt", github_lfs("cBioPortal/datahub", DATAHUB, f"{_STUDY}/data_clinical_patient.txt"),
               "13c939025794ce21905ccb3409865fa08506b2283b432f8e3a3022f60a4c7682", 0.3),
        HG19_REFFLAT,
    ],
    prepare=_prep_tcga,
    dictionary={"tables": {
        "segments": {"description": "copy-number segments, one row per tumour x segment (hg19)",
                     "columns": {"sample": "TCGA sample barcode; join to tumours.sample",
                                 "chrom": "chromosome 1-22, X (23 in some rows)", "num_markers": "SNP6 probes in the segment",
                                 "seg_mean": "log2(tumour/normal) copy ratio: 0 = two copies; > 0.2 gain; < -0.2 loss"}},
        "tumours": {"description": "one row per tumour sample",
                    "columns": {"subtype": "PAM50 subtype: LumA, LumB, Her2, Basal, Normal (NULL if not typed)",
                                "aneuploidy_score": "number of chromosome arms gained or lost",
                                "os_status": "overall survival status '0:LIVING' or '1:DECEASED'",
                                "os_months": "overall survival time in months"}},
        "genes": _GENES_DOC,
    }},
))

dataset(Dataset(
    key="cnvkit-tumour",
    title="One tumour's raw copy-ratio bins (CNVkit example)",
    description=("Bin-level log2 copy ratios for a tumour sample sequenced with a hybrid-capture panel, as "
                 "written by CNVkit (targets named by gene, plus 'Background' off-target bins). It is the raw "
                 "input to copy-number calling: nothing is segmented or called yet."),
    citation="CNVkit test data (Talevich et al., PLoS Comput Biol 2016), file test/formats/p2-20_1.cnr",
    license="Apache-2.0 (CNVkit repository)",
    homepage="https://github.com/etal/cnvkit",
    remotes=[Remote("p2-20_1.cnr", github("etal/cnvkit", "0f39bc27e9236067da442c5b3e6343b0cde522e7",
                                          "test/formats/p2-20_1.cnr"),
                    "58b9608549ff3249ae3f9a3df122109eeca99d80ad7016208bff8531918a490c", 1.1),
             HG19_REFFLAT],
    prepare=_prep_cnvkit,
    dictionary={"tables": {
        "tumour_bins": {"description": "one row per genomic bin of one tumour (CNVkit .cnr, hg19)",
                        "columns": {"chromosome": "chr1 ... chrY", "gene": "target gene, or 'Background' for off-target bins",
                                    "log2": "log2 copy ratio vs a pooled normal reference (0 = two copies)",
                                    "depth": "normalised read depth", "weight": "bin reliability weight (use it when segmenting)"}},
        "genes": _GENES_DOC,
    }},
))

_SEG = ("SELECT sample, chrom, start, \"end\", seg_mean FROM segments")
_GENES_SQL = "SELECT gene, chrom, start, \"end\" FROM genes"
_CALL = {"analysis": "copy_number", "sql": _SEG, "save_as": "brca_cn",
         "params": {"sample": "sample", "chrom": "chrom", "start": "start", "end": "end", "log2": "seg_mean",
                    "input": "segments",
                    "genes": ["ERBB2", "MYC", "CCND1", "FGFR1", "MDM2", "PTEN", "CDKN2A", "RB1", "TP53", "MAP2K4"]},
         "extra_sql": {"genes": _GENES_SQL}}

tutorial(Tutorial(
    id="cnv-call", domain="copy-number", dataset="tcga-brca-cnv",
    title="Call gains, losses and amplifications from segments",
    summary=("Turn log2 segment means into copy-number calls for 1,080 breast tumours, then see which genes are "
             "most often amplified or deleted."),
    learn=["log2 ratio -> copies (2 x 2^log2) and why purity matters", "gain/loss/amplification thresholds",
           "gene-level calls from segments"],
    steps=[
        Step("Call copy number for every tumour from the segment file, with gene-level calls for ERBB2, MYC, "
             "CCND1, FGFR1, MDM2, PTEN, CDKN2A, RB1, TP53 and MAP2K4. Save as brca_cn.",
             "1,068 tumours with segments. Most often amplified: MYC (~18%), CCND1 (~16%), FGFR1 and ERBB2 "
             "(~11% each). TP53 and MAP2K4 (17p) are lost in about half of tumours, RB1 in ~40%.",
             _CALL,
             lambda s: (true(s["samples"] > 1000), between(s["genes"]["ERBB2"]["pct_amplified"], 7, 20),
                        greater(s["genes"]["MYC"]["pct_gain"], 40),
                        greater(s["genes"]["MAP2K4"]["pct_loss"], s["genes"]["MAP2K4"]["pct_gain"]))),
        Step("Bar chart of the percentage of tumours with each gene amplified.",
             "MYC, CCND1 and ERBB2 lead; tumour suppressors (PTEN, RB1, CDKN2A) are rarely amplified.",
             {"plot": "bar", "sql": "SELECT gene, pct_amplified FROM results.brca_cn_gene_frequency",
              "params": {"x": "gene", "y": "pct_amplified", "sort": "desc", "points": False,
                         "show_n": False, "ylabel": "% of tumours amplified"}},
             figure=True),
        Step("How does the fraction of genome altered differ by PAM50 subtype? Box plot and test.",
             "Basal and luminal B tumours have the most altered genomes, luminal A and normal-like the least "
             "(Kruskal-Wallis p << 0.001).",
             {"plot": "boxplot", "sql": "SELECT t.subtype, s.fraction_genome_altered FROM results.brca_cn_samples s "
                                        "JOIN tumours t USING (sample) WHERE t.subtype IS NOT NULL",
              "params": {"x": "subtype", "y": "fraction_genome_altered",
                         "order": ["LumA", "LumB", "Her2", "Basal", "Normal"]}},
             lambda s: true(s["test"]["p"] < 1e-6), figure=True),
    ]))

tutorial(Tutorial(
    id="cnv-gene", domain="copy-number", dataset="tcga-brca-cnv",
    title="Plot copy number for one gene (ERBB2/HER2)",
    summary="Ask for a single gene's copy number across all tumours and relate it to the HER2 subtype.",
    learn=["gene-level copy number from overlapping segments", "comparing a gene across subtypes"],
    steps=[
        Step("Call copy number for ERBB2 in every tumour and save it as erbb2_cn.",
             "About 11% of tumours (119 of 1,068) carry an ERBB2 amplification.",
             {**_CALL, "save_as": "erbb2_cn", "params": {**_CALL["params"], "genes": ["ERBB2"]}},
             lambda s: between(s["genes"]["ERBB2"]["pct_amplified"], 7, 20)),
        Step("Plot ERBB2 copy number (log2) by PAM50 subtype.",
             "The Her2 subtype stands far above the rest (median log2 well above 0.8, i.e. amplified); the "
             "other subtypes sit near 0.",
             {"plot": "boxplot", "sql": "SELECT t.subtype, g.log2 AS erbb2_log2 FROM results.erbb2_cn_genes g "
                                        "JOIN tumours t USING (sample) WHERE t.subtype IS NOT NULL",
              "params": {"x": "subtype", "y": "erbb2_log2", "order": ["LumA", "LumB", "Her2", "Basal", "Normal"],
                         "ylabel": "ERBB2 log2 copy ratio"}},
             lambda s: true(s["test"]["p"] < 1e-10), figure=True),
        Step("What share of each subtype is ERBB2-amplified?",
             "About 70% of Her2-subtype tumours are amplified, against 12% of luminal B and under 10% of the rest.",
             {"query": "SELECT t.subtype, count(*) AS tumours, round(100 * avg((g.call = 'amplification')::INT), 1) "
                       "AS pct_amplified FROM results.erbb2_cn_genes g JOIN tumours t USING (sample) "
                       "WHERE t.subtype IS NOT NULL GROUP BY 1 ORDER BY pct_amplified DESC"},
             lambda df: (true(df.iloc[0]["subtype"] == "Her2"), greater(float(df.iloc[0]["pct_amplified"]), 30))),
        Step("Zoom into chromosome 17 for the tumour with the highest ERBB2 copy number and mark ERBB2.",
             "A narrow high-level peak at 17q12 (~37.8 Mb) on an otherwise flat chromosome: a focal amplicon.",
             {"plot": "genome_track", "sql": (
                 "SELECT chrom, start, \"end\", seg_mean FROM segments WHERE chrom = '17' AND sample = "
                 "(SELECT sample FROM results.erbb2_cn_genes ORDER BY log2 DESC LIMIT 1)"),
              "params": {"chrom": "chrom", "start": "start", "end": "end", "y": "seg_mean", "kind": "segments",
                         "mark": [{"label": "ERBB2", "chrom": "17", "pos": 37856254}],
                         "ylabel": "log2 copy ratio"}}, figure=True),
    ]))

tutorial(Tutorial(
    id="cnv-landscape", domain="copy-number", dataset="tcga-brca-cnv",
    title="Genome-wide gain and loss frequencies",
    summary="See the recurrent arm-level changes of breast cancer across 1,080 tumours in one picture.",
    learn=["frequency plots", "recurrent arm-level events (1q gain, 16q loss, 8q gain)"],
    steps=[
        Step("Call copy number for all tumours (save as brca_cn) and plot how often each part of the genome is "
             "gained or lost.",
             "Gains of 1q and 8q in more than half of tumours, loss of 16q, 8p and 17p: the classic breast-cancer "
             "landscape.",
             [_CALL,
              {"plot": "genome_track", "sql": "SELECT chrom, start, \"end\", pct_gain, pct_loss FROM results.brca_cn_frequency",
               "params": {"chrom": "chrom", "start": "start", "end": "end", "y": "pct_gain", "y2": "pct_loss",
                          "ylabel": "% tumours: gained (up) / lost (down)"}}],
             lambda s: true(s["kind"] == "area"), figure=True),
        Step("Which regions are gained or lost most often?",
             "1q is gained in ~65% of tumours; 16q (~55%) and 8p (~45%) are the most often lost.",
             {"query": "SELECT chrom, round(avg(pct_gain), 1) AS mean_pct_gain, round(avg(pct_loss), 1) AS mean_pct_loss "
                       "FROM results.brca_cn_frequency WHERE (chrom = '1' AND start > 150e6) OR (chrom = '16' AND start > 47e6) "
                       "OR (chrom = '8' AND start < 40e6) GROUP BY chrom ORDER BY chrom"},
             lambda df: (greater(float(df.set_index("chrom").loc["1", "mean_pct_gain"]), 50),
                         greater(float(df.set_index("chrom").loc["16", "mean_pct_loss"]), 40))),
    ]))

tutorial(Tutorial(
    id="cnv-bins", domain="copy-number", dataset="cnvkit-tumour",
    title="Call copy number from raw bins (segmentation)",
    summary=("Start from CNVkit bin-level log2 ratios of one tumour, segment them, call each segment and look up "
             "specific genes."),
    learn=["segmentation of noisy bins", "weights for off-target bins", "plotting bins with segments on top"],
    steps=[
        Step("Segment the tumour bins and call copy number; save as tumour_cn. Also give me the calls for EGFR, "
             "CDKN2A, PTEN, MYC and ERBB2.",
             "19,089 bins collapse to about 45 segments. CDKN2A and PTEN sit in single-copy losses (log2 ~ -0.28, "
             "~1.6 copies); EGFR, MYC and ERBB2 are neutral. chrX reads as a gain and chrY as a deep deletion: "
             "this is a female tumour against a male reference, not a real change.",
             {"analysis": "copy_number", "save_as": "tumour_cn",
              "sql": "SELECT chromosome, start, \"end\", log2, weight FROM tumour_bins",
              "params": {"chrom": "chromosome", "start": "start", "end": "end", "log2": "log2", "weight": "weight",
                         "input": "bins", "genes": ["EGFR", "CDKN2A", "PTEN", "MYC", "ERBB2"]},
              "extra_sql": {"genes": _GENES_SQL}},
             lambda s: (between(s["segments"], 20, 600), true(len(s.get("gene_calls", {})) >= 4))),
        Step("Plot the genome-wide profile: bins as grey points and segments coloured by call.",
             "Points scatter around each segment; gained and lost segments stand out in colour.",
             {"plot": "genome_track", "sql": "SELECT chrom, start, \"end\", log2, call FROM results.tumour_cn",
              "params": {"chrom": "chrom", "start": "start", "end": "end", "y": "log2", "color": "call",
                         "kind": "segments", "ylim": [-2.5, 2.5], "ylabel": "log2 copy ratio"}}, figure=True),
        Step("Which segments are called as gains or losses, and how long are they?",
             "Whole-arm single-copy losses on 10, 14, 11q, 9p and 1p, a small gain on 7p (around EGFR's "
             "neighbourhood), plus the sex-chromosome artefacts.",
             {"query": "SELECT chrom, start, \"end\", length_mb, round(log2, 2) AS log2, copies, call FROM "
                       "results.tumour_cn WHERE call <> 'neutral' AND length_mb > 1 ORDER BY length_mb DESC LIMIT 20"},
             lambda df: true(len(df) >= 1)),
    ]))
