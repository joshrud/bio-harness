"""Sequencing QC (nf-core RNA-seq test reads) and structural biology (a PDB entry from the Biopython tests)."""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, true
from ._sources import github

domain("sequencing-qc", "Sequencing QC")
domain("structure", "Structural biology")

NFCORE = "9dd6d014f560e182047992834a8d267214fbccd1"  # nf-core/test-datasets, rnaseq branch
_READS = {"SRR6357070_1.fastq.gz": "3f50541fa9cf2bedc87e7b682ada0fccfdfcd6d27b9bb81f17be230ff140ebe7",
          "SRR6357070_2.fastq.gz": "8590e1e01e568fba256aa7dced40519604cbb111ee44ab106a3dcb869660aaf4",
          "SRR6357073_1.fastq.gz": "c564e722216fb74116b237cc88d76cd33cf198216fb01fd9febd735a4503d18f"}


def _prep_reads(files, data: Path) -> None:
    for name in _READS:
        shutil.copy(files[name], data / ("run_" + name))


dataset(Dataset(
    key="yeast-reads",
    title="FASTQ reads from a yeast RNA-seq run (nf-core test data)",
    description=("50,000-read subsets of paired-end RNA-seq runs from Saccharomyces cerevisiae (GEO GSE110004), "
                 "used by nf-core to test its pipelines: read 1 and read 2 of one run, and read 1 of another."),
    citation="nf-core/test-datasets (rnaseq branch); Ewels et al., Nat Biotechnol 2020",
    license="MIT (nf-core/test-datasets)",
    homepage="https://github.com/nf-core/test-datasets/tree/rnaseq",
    remotes=[Remote(n, github("nf-core/test-datasets", NFCORE, f"testdata/GSE110004/{n}"), h, 2.2)
             for n, h in _READS.items()],
    prepare=_prep_reads,
    dictionary={},
))

BIOPYTHON = "6d4ed9775cdc40d1f9c61c08f537f2a9a8a18d44"


def _prep_pdb(files, data: Path) -> None:
    shutil.copy(files["1A8O.pdb"], data / "hiv_capsid_1a8o.pdb")


dataset(Dataset(
    key="hiv-capsid",
    title="Crystal structure of the HIV-1 capsid C-terminal domain (PDB 1A8O)",
    description=("Atomic coordinates of the dimerisation domain of the HIV-1 capsid protein, solved by X-ray "
                 "crystallography at 1.7 A (Gamble et al. 1997). One chain, ~70 residues, with B-factors."),
    citation="Gamble et al., Science 1997;278:849; PDB 1A8O (file from the Biopython test suite)",
    license="PDB data: CC0 1.0 (wwPDB); Biopython test files under the Biopython licence",
    homepage="https://www.rcsb.org/structure/1A8O",
    remotes=[Remote("1A8O.pdb", github("biopython/biopython", BIOPYTHON, "Tests/PDB/1A8O.pdb"),
                    "2928bb4a4680a104be0d7555cd7e7f36bd6731531f476cb7eb7209ccfa7ebadb", 0.08)],
    prepare=_prep_pdb,
    dictionary={},
))

_ALL = ("SELECT 'run 70, read 1' AS file, * FROM run_SRR6357070_1 UNION ALL "
        "SELECT 'run 70, read 2', * FROM run_SRR6357070_2 UNION ALL "
        "SELECT 'run 73, read 1', * FROM run_SRR6357073_1")

tutorial(Tutorial(
    id="seq-qc", domain="sequencing-qc", dataset="yeast-reads",
    title="Is my sequencing run any good?",
    summary="Per-file read counts, quality and GC distributions, and the share of reads below Q30.",
    learn=["what Q30 means", "read 1 vs read 2 quality", "GC content as a contamination check"],
    steps=[
        Step("For each FASTQ file give the number of reads, mean length, mean quality, % of bases >= Q30 and mean GC.",
             "50,000 reads per file, 101 bp, mean Phred quality ~35 with 90-92% of bases at Q30 or better; GC "
             "~40%, typical of yeast transcripts. Read 2 is a touch worse than read 1, as usual.",
             {"query": ("SELECT file, count(*) AS reads, round(avg(length), 1) AS mean_length, "
                        "round(avg(mean_quality), 2) AS mean_q, round(100 * avg(q30_fraction), 1) AS pct_q30, "
                        "round(avg(gc_percent), 1) AS mean_gc FROM (" + _ALL + ") GROUP BY 1 ORDER BY 1")},
             lambda df: (true((df["reads"] == 50000).all()), between(df["mean_gc"].mean(), 35, 48))),
        Step("Histogram of per-read mean quality, coloured by file.",
             "All three files peak around Q36-37 (median) with a thin tail of poor reads.",
             {"plot": "histogram", "sql": "SELECT file, mean_quality FROM (" + _ALL + ")",
              "params": {"x": "mean_quality", "hue": "file", "kind": "density"}}, figure=True),
        Step("Histogram of per-read GC content for read 1 of run 70.",
             "A single smooth peak near 40% (median 40.6%): no sign of a second, contaminating organism.",
             {"plot": "histogram", "sql": "SELECT gc_percent FROM run_SRR6357070_1",
              "params": {"x": "gc_percent", "bins": 50}}, figure=True),
    ]))

tutorial(Tutorial(
    id="struct-capsid", domain="structure", dataset="hiv-capsid",
    title="Explore a protein structure without a molecular viewer",
    summary="Residue composition, B-factor (flexibility) along the chain, and a contact map from CA distances.",
    learn=["what a B-factor tells you", "contact maps", "working with atom tables"],
    steps=[
        Step("How many residues and atoms are in the structure, and which amino acids are most common?",
             "66 residues with coordinates (capsid residues 152-220, a few unresolved); Thr, Leu, Ala and Glu are "
             "the most common.",
             {"query": ("SELECT resname, count(*) AS residues FROM hiv_capsid_1a8o_residues GROUP BY 1 "
                        "ORDER BY 2 DESC")},
             lambda df: between(df["residues"].sum(), 60, 90)),
        Step("Line plot of B-factor along the chain.",
             "B-factors are low overall (~20 A^2, a well-ordered crystal); the peaks near residues 176, 197 and "
             "204-205 mark the more flexible loops between helices.",
             {"plot": "line", "sql": "SELECT resnum, b_factor FROM hiv_capsid_1a8o_residues",
              "params": {"x": "resnum", "y": "b_factor", "xlabel": "residue", "ylabel": "B-factor (A^2)"}},
             figure=True),
        Step("Contact map: heatmap of CA-CA distances between all residue pairs.",
             "Bands parallel to the diagonal are helices; off-diagonal patches show helices packing together.",
             {"plot": "heatmap", "sql": ("SELECT a.resnum AS residue_i, b.resnum AS residue_j, "
                                         "sqrt(power(a.x - b.x, 2) + power(a.y - b.y, 2) + power(a.z - b.z, 2)) AS distance "
                                         "FROM hiv_capsid_1a8o_residues a, hiv_capsid_1a8o_residues b "
                                         "WHERE a.x IS NOT NULL AND b.x IS NOT NULL"),
              "params": {"row": "residue_i", "col": "residue_j", "value": "distance", "zscore": False,
                         "cluster": False}}, figure=True),
    ]))
