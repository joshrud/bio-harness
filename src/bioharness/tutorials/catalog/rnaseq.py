"""Bulk RNA-seq on the bundled pasilla data (no download)."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, true

domain("bulk-rna", "Bulk RNA-seq")

PASILLA = Path(__file__).resolve().parents[2] / "demo" / "pasilla"


def _prep_pasilla(files, data: Path) -> None:
    import pandas as pd

    w = pd.read_csv(PASILLA / "gene_counts.tsv.gz", sep="\t")
    long = w.melt(id_vars="gene_id", var_name="sample", value_name="count")
    long.to_parquet(data / "gene_counts.parquet", index=False)
    a = pd.read_csv(PASILLA / "sample_annotation.csv")
    a["sample"] = a["file"].str.replace("fb", "", regex=False)
    a["library"] = a["type"].str.replace("-read", "", regex=False).str.replace("-end", "", regex=False)
    a[["sample", "condition", "library"]].to_csv(data / "samples.csv", index=False)


dataset(Dataset(
    key="pasilla",
    title="pasilla: RNA-seq after knocking down a splicing factor in fly cells",
    description=("Gene-level read counts for 7 Drosophila S2-DRSC samples: 4 untreated and 3 treated with RNAi "
                 "against pasilla (the fly NOVA1/2 homologue), sequenced as single-read or paired-end libraries. "
                 "Ships with bio-harness, so nothing is downloaded."),
    citation="Brooks et al., Genome Research 2011;21:193 (pasilla Bioconductor package)",
    license="LGPL (pasilla data package); see demo/pasilla/NOTICE.md",
    homepage="https://bioconductor.org/packages/pasilla/",
    remotes=[],
    prepare=_prep_pasilla,
    dictionary={"tables": {
        "gene_counts": {"description": "long: one row per gene x sample, raw read counts",
                        "columns": {"gene_id": "FlyBase gene id (FBgn...)", "count": "raw read count"}},
        "samples": {"description": "one row per sample", "columns": {
            "condition": "treated (pasilla RNAi) or untreated", "library": "single or paired (a batch effect)"}},
    }},
))

_COUNTS = ("SELECT c.gene_id, c.sample, c.count, s.condition, s.library FROM gene_counts c JOIN samples s USING (sample)")

tutorial(Tutorial(
    id="rna-de", domain="bulk-rna", dataset="pasilla",
    title="Differential expression from raw counts",
    summary="Sample QC with PCA, DESeq2 with a batch covariate, a volcano and an MA plot.",
    learn=["library size and PCA for QC", "adjusting for batch", "reading volcano and MA plots"],
    steps=[
        Step("PCA of the samples on log counts, coloured by condition with library type as shape.",
             "PC1 (53% of variance) and PC2 (20%) separate the samples by condition and by library type: the batch effect is real.",
             {"plot": "pca", "sql": ("SELECT c.gene_id, c.sample, ln(c.count + 1) AS log_count, s.condition, s.library "
                                     "FROM gene_counts c JOIN samples s USING (sample)"),
              "params": {"sample": "sample", "feature": "gene_id", "value": "log_count", "hue": "condition",
                         "style": "library", "top_variable": 500}}, figure=True),
        Step("Run DESeq2 for treated vs untreated, adjusting for library type; save as pasilla_de.",
             "9,921 genes tested after filtering low counts; 1,112 change at FDR < 5% (509 up, 603 down). pasilla itself "
             "(FBgn0261552) is down ~3.6-fold (log2FC -1.87, padj ~1e-33).",
             {"analysis": "differential_features", "save_as": "pasilla_de", "sql": _COUNTS,
              "params": {"feature": "gene_id", "sample": "sample", "value": "count", "group": "condition",
                         "case": "treated", "control": "untreated", "method": "deseq2", "covariates": ["library"]}},
             lambda s: (between(s["significant_padj_0.05"], 500, 2000), true(s["features_tested"] > 8000))),
        Step("Volcano plot highlighting pasilla (FBgn0261552).",
             "pasilla sits on the left among the most significant genes: the knockdown worked.",
             {"plot": "volcano", "sql": "SELECT * FROM results.pasilla_de",
              "params": {"fc": "log2fc", "p": "padj", "label": "feature", "highlight": ["FBgn0261552"]}},
             figure=True),
        Step("MA plot of the same results.",
             "Significant genes span the expression range; low-count genes show the widest fold changes.",
             {"plot": "ma", "sql": "SELECT * FROM results.pasilla_de WHERE baseMean > 0",
              "params": {"mean": "baseMean", "fc": "log2fc", "p": "padj", "label": "feature"}}, figure=True),
    ]))
