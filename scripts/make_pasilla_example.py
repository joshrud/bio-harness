"""Rebuild the bundled pasilla example (real RNA-seq data) from its public source.

    uv run --with pydeseq2 python scripts/make_pasilla_example.py

Downloads the per-gene read counts and sample annotation from the Bioconductor
`pasilla` data package (Brooks et al., Genome Research 2011; GEO GSE18508),
checks them against known hashes, and runs DESeq2 (via pydeseq2) with the design
`~ type + condition`, as in the DESeq2 vignette. Writes to src/bioharness/demo/pasilla/.
"""

import gzip
import hashlib
import io
import urllib.request
from pathlib import Path

import pandas as pd

BASE = "https://raw.githubusercontent.com/bioc/pasilla/devel/inst/extdata/"
FILES = {
    "pasilla_gene_counts.tsv": "ea0dafbfcc600559644cfe7dd5cc8de809d631eb64ba3089aaa25c2fa0954dad",
    "pasilla_sample_annotation.csv": "1844f871ca5d750f41685c73b87bd7dda291ec0d52304c1afb46a17ae88db745",
}
OUT = Path(__file__).resolve().parents[1] / "src" / "bioharness" / "demo" / "pasilla"


def fetch(name: str) -> bytes:
    data = urllib.request.urlopen(BASE + name, timeout=60).read()
    got = hashlib.sha256(data).hexdigest()
    if got != FILES[name]:
        raise SystemExit(f"{name}: sha256 {got} does not match the expected {FILES[name]}; upstream changed")
    return data


def main() -> None:
    from pydeseq2.dds import DeseqDataSet
    from pydeseq2.default_inference import DefaultInference
    from pydeseq2.ds import DeseqStats

    OUT.mkdir(parents=True, exist_ok=True)
    raw_counts = fetch("pasilla_gene_counts.tsv")
    raw_ann = fetch("pasilla_sample_annotation.csv")
    # gzip with mtime=0 so the bundled file is byte-identical on every rebuild
    with gzip.GzipFile(OUT / "gene_counts.tsv.gz", "wb", mtime=0) as fh:
        fh.write(raw_counts)
    (OUT / "sample_annotation.csv").write_bytes(raw_ann)  # kept exactly as published, quirks and all

    counts = pd.read_csv(io.BytesIO(raw_counts), sep="\t", index_col="gene_id")
    ann = pd.read_csv(io.BytesIO(raw_ann))
    ann["sample"] = ann["file"].str.replace("fb$", "", regex=True)
    ann = ann.set_index("sample").loc[counts.columns]
    ann["type"] = ann["type"].str.replace("-", "_")
    counts = counts[counts.sum(axis=1) >= 10]

    inf = DefaultInference(n_cpus=1)
    dds = DeseqDataSet(counts=counts.T, metadata=ann[["condition", "type"]], design="~type + condition",
                       refit_cooks=True, inference=inf, quiet=True)
    dds.deseq2()
    st = DeseqStats(dds, contrast=["condition", "treated", "untreated"], inference=inf, quiet=True)
    st.summary()
    res = st.results_df.reset_index().rename(columns={"index": "gene_id"})
    for c in ["baseMean", "log2FoldChange", "lfcSE", "stat", "pvalue", "padj"]:
        res[c] = res[c].map(lambda v: float(f"{v:.6g}") if pd.notna(v) else v)
    res = res.sort_values(["padj", "pvalue"], na_position="last")
    with gzip.GzipFile(OUT / "deseq2_treated_vs_untreated.csv.gz", "wb", mtime=0) as fh:
        fh.write(res.to_csv(index=False).encode())
    print(f"wrote {OUT}: {len(counts)} genes tested, {(res.padj < 0.1).sum()} with padj < 0.1")


if __name__ == "__main__":
    main()
