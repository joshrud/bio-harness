"""Bundled example datasets for `bioharness demo --dataset ...`."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Any

PASILLA_DICTIONARY: dict[str, Any] = {
    "tables": {
        "gene_counts": {
            "description": (
                "Real RNA-seq read counts (Brooks et al. 2011, GEO GSE18508): Drosophila S2 cells with "
                "pasilla knocked down by RNAi ('treated') vs untreated. WIDE format: one row per gene, one "
                "integer column per sample. Raw counts, not normalised: divide by library size (or use "
                "log2 CPM) before comparing samples. UNPIVOT to long format to join sample metadata."
            ),
            "columns": {
                "gene_id": "FlyBase gene ID. No gene symbols are available. pasilla (ps) = FBgn0261552",
                "untreated1": "raw read count; this sample is 'untreated1fb' in sample_annotation.file",
                "treated1": "raw read count; this sample is 'treated1fb' in sample_annotation.file",
            },
        },
        "sample_annotation": {
            "description": "Sample sheet exactly as published, 7 rows. Join to gene_counts columns with file = <column name> || 'fb'.",
            "columns": {
                "file": "sample name plus an 'fb' suffix, e.g. treated1fb",
                "condition": "treated (pasilla RNAi) or untreated (control)",
                "type": "single-read or paired-end library. A known batch effect: adjust for it or colour by it",
                "number of lanes": "sequencing lanes (column name has spaces: quote it)",
                "total number of reads": "TEXT, not a number: paired-end rows read like '12242535 (x2)'",
                "exon counts": "reads counted on exons",
            },
        },
        "deseq2_treated_vs_untreated": {
            "description": "DESeq2 results (pydeseq2), treated vs untreated, design ~ type + condition. One row per gene with >= 10 total counts.",
            "columns": {
                "log2FoldChange": "log2(treated / untreated); negative = lower after pasilla knockdown",
                "pvalue": "Wald test p-value",
                "padj": "Benjamini-Hochberg adjusted p-value; use this for significance. NULL when DESeq2 filtered the gene",
                "baseMean": "mean normalised count across all samples",
                "lfcSE": "standard error of log2FoldChange",
            },
        },
    }
}

_LONG = (
    "WITH long AS (UNPIVOT gene_counts ON COLUMNS(* EXCLUDE (gene_id)) INTO NAME sample VALUE count), "
    "lib AS (SELECT sample, sum(count) AS lib_size FROM long GROUP BY sample) "
)
PASILLA_EXAMPLES = [
    {
        "question": "Expression of pasilla (ps) by condition",
        "sql": _LONG + (
            "SELECT l.sample, a.condition, a.type, log2(1e6 * l.count / lib.lib_size + 1) AS log2_cpm "
            "FROM long l JOIN lib USING (sample) JOIN sample_annotation a ON a.file = l.sample || 'fb' "
            "WHERE l.gene_id = 'FBgn0261552'"
        ),
    },
    {
        "question": "Volcano plot of the knockdown",
        "sql": "SELECT gene_id, log2FoldChange, padj FROM deseq2_treated_vs_untreated WHERE padj IS NOT NULL",
    },
]


def pasilla_files() -> list[tuple[str, Any]]:
    root = resources.files("bioharness") / "demo" / "pasilla"
    return [(f.name, f) for f in root.iterdir() if f.name.endswith((".gz", ".csv"))]


def write_pasilla(data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    for name, f in pasilla_files():
        (data / name).write_bytes(f.read_bytes())
