"""Pinned download locations shared by several tutorials (commit hashes keep the bytes, and hashes, stable)."""

from __future__ import annotations

from .. import Remote

DATAHUB = "0e0c486958fb864c9e9e16eeb06bef486d2f2ade"  # cBioPortal/datahub
RDATASETS = "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae"  # vincentarelbundock/Rdatasets


def github(repo: str, commit: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"


def github_lfs(repo: str, commit: str, path: str) -> str:
    return f"https://media.githubusercontent.com/media/{repo}/{commit}/{path}"


def rdataset(package: str, item: str, sha256: str, size_mb: float) -> Remote:
    return Remote(f"{package}_{item}.csv", github("vincentarelbundock/Rdatasets", RDATASETS, f"csv/{package}/{item}.csv"),
                  sha256, size_mb)


HG19_REFFLAT = Remote(
    "hg19_refFlat.txt.gz",
    "https://ngi-igenomes.s3.amazonaws.com/igenomes/Homo_sapiens/UCSC/hg19/Annotation/Genes/refFlat.txt.gz",
    "143390f045adcadf3e746d294f6adde425d1afd09b5a1ef5b28c8bba64f5966e", 4.8)


def write_gene_table(refflat, dest) -> None:
    """UCSC refFlat -> one row per gene symbol (gene, chrom, start, end, strand) on the main chromosomes."""
    import pandas as pd

    rf = pd.read_csv(refflat, sep="\t", header=None, usecols=[0, 2, 3, 4, 5],
                     names=["gene", "chrom", "strand", "start", "end"])
    rf = rf[rf["chrom"].str.fullmatch(r"chr(\d+|X|Y)")]
    g = rf.groupby(["gene", "chrom"], as_index=False).agg(strand=("strand", "first"), start=("start", "min"),
                                                         end=("end", "max"))
    g = g.sort_values(["gene", "start"]).drop_duplicates("gene")  # a few symbols map to two chromosomes
    g["chrom"] = g["chrom"].str.replace("chr", "", regex=False)
    g[["gene", "chrom", "start", "end", "strand"]].to_csv(dest, index=False)
