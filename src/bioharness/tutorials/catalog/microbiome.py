"""Metagenomics / microbiome: Human Microbiome Project body sites, and HGT islands in an E. coli genome."""

from __future__ import annotations

from pathlib import Path

from .. import Dataset, Remote, Step, Tutorial, dataset, domain, tutorial
from ._checks import between, greater, less, true

domain("microbiome", "Microbiome and metagenomics")

HMP = "https://human-microbiome-project.s3.amazonaws.com/HHS"
RANKS = {"k": "kingdom", "p": "phylum", "c": "class", "o": "order", "f": "family", "g": "genus", "s": "species"}


def _prep_hmp(files, data: Path) -> None:
    import pandas as pd

    ab = pd.read_csv(files["HMP.ab.txt.bz2"], sep="\t", index_col=0)
    sam = pd.read_csv(files["hmp_samples.txt"], sep="\t", header=None).iloc[:, :2]
    sam.columns = ["body_site", "sample"]
    sam = sam.drop_duplicates("sample")
    long = ab.reset_index().melt(id_vars=ab.index.name or "index", var_name="sample", value_name="relative_abundance")
    long = long.rename(columns={long.columns[0]: "clade"})
    long = long[long["relative_abundance"] > 0]
    last = long["clade"].str.split("|").str[-1]
    long["rank"] = last.str[0].map(RANKS)
    long["taxon"] = last.str[3:].str.replace("_", " ", regex=False)
    long = long[["sample", "rank", "taxon", "relative_abundance", "clade"]]
    long.to_parquet(data / "metaphlan_profiles.parquet", index=False)
    area = {"stool": "gut", "anterior_nares": "airways", "throat": "oral", "saliva": "oral", "buccal_mucosa": "oral",
            "tongue_dorsum": "oral", "palatine_tonsils": "oral", "supragingival_plaque": "oral",
            "subgingival_plaque": "oral", "attached_keratinized_gingiva": "oral", "hard_palate": "oral",
            "left_retroauricular_crease": "skin", "right_retroauricular_crease": "skin",
            "posterior_fornix": "vaginal", "mid_vagina": "vaginal", "vaginal_introitus": "vaginal"}
    sam = sam[sam["sample"].isin(set(long["sample"]))]
    sam["area"] = sam["body_site"].map(area).fillna("other")
    sam[["sample", "body_site", "area"]].to_csv(data / "samples.csv", index=False)


dataset(Dataset(
    key="hmp-body-sites",
    title="Human Microbiome Project: who lives where on the body",
    description=("MetaPhlAn taxonomic profiles of 690 shotgun metagenomes from healthy adults, sampled at 15 "
                 "body sites (stool, mouth, nose, skin, vagina) by the NIH Human Microbiome Project. Relative "
                 "abundances in %, at every rank from kingdom to species."),
    citation="Human Microbiome Project Consortium, Nature 2012 (HMSMCP MetaPhlAn profiles, Segata et al. 2012)",
    license="NIH HMP public data (no restrictions; cite the consortium)",
    homepage="https://www.hmpdacc.org/hmp/HMSMCP/",
    remotes=[Remote("HMP.ab.txt.bz2", f"{HMP}/HMSMCP/HMP.ab.txt.bz2",
                    "cb40c7efc5272544f2b10da45bad10d0c130313754e77c2e7ef4c753244f08e6", 0.3),
             Remote("hmp_samples.txt", f"{HMP}/HMGI/sam.txt",
                    "f594f225dde309092f7192f4dbc508acc6c4800880f1fa3094f6b30fff01c29b", 0.15)],
    prepare=_prep_hmp,
    dictionary={"tables": {
        "metaphlan_profiles": {
            "description": "long format: one row per sample x taxon with abundance > 0. Each rank sums to ~100% per "
                           "sample, so ALWAYS filter on one rank (e.g. rank = 'genus') before summing or plotting",
            "columns": {"rank": "kingdom, phylum, class, order, family, genus or species",
                        "taxon": "taxon name at that rank", "relative_abundance": "percent of the sample (0-100)",
                        "clade": "full MetaPhlAn lineage k__|p__|...", "sample": "HMP sample id (SRS...)"}},
        "samples": {"description": "one row per sample",
                    "columns": {"body_site": "one of 15 HMP sampling sites, e.g. stool, tongue_dorsum, posterior_fornix",
                                "area": "gut, oral, airways, skin or vaginal"}},
    }},
))

_DH10B = "https://ngi-igenomes.s3.amazonaws.com/igenomes/Escherichia_coli_K_12_DH10B/Ensembl/EB1"


def _prep_ecoli(files, data: Path) -> None:
    import re

    import pandas as pd

    seq = "".join(line.strip() for line in open(files["genome.fa"]) if not line.startswith(">")).upper()
    (data / "ecoli_dh10b.fna").write_text(">chromosome Escherichia coli K-12 DH10B\n"
                                          + "\n".join(seq[i:i + 80] for i in range(0, len(seq), 80)) + "\n")
    rows = []
    for line in open(files["genes.gtf"]):
        f = line.rstrip("\n").split("\t")
        if len(f) < 9 or f[2] != "CDS":
            continue
        a = dict(re.findall(r'(\w+) "([^"]*)"', f[8]))
        rows.append({"locus_tag": a.get("gene_id"), "gene": a.get("gene_name"), "start": int(f[3]), "end": int(f[4]),
                     "strand": f[6], "protein_id": a.get("protein_id")})
    g = pd.DataFrame(rows).groupby("locus_tag", as_index=False).agg(
        gene=("gene", "first"), start=("start", "min"), end=("end", "max"), strand=("strand", "first"),
        protein_id=("protein_id", "first"))
    g = g.sort_values("start")
    comp = str.maketrans("ACGT", "TGCA")
    with open(data / "ecoli_dh10b_cds.ffn", "w") as out:
        for r in g.itertuples():
            s = seq[r.start - 1: r.end + 3]  # Ensembl CDS excludes the stop codon
            if r.strand == "-":
                s = seq[r.start - 4: r.end].translate(comp)[::-1]
            out.write(f">{r.locus_tag} {r.gene}\n{s}\n")
    g.to_csv(data / "ecoli_dh10b_genes.csv", index=False)


dataset(Dataset(
    key="ecoli-genome",
    title="E. coli K-12 genome with gene annotation",
    description=("The complete genome of Escherichia coli K-12 substrain DH10B (4.7 Mb) with its 4,100 "
                 "protein-coding genes: the genome FASTA, a gene table (positions, names) and the coding "
                 "sequences, the same three files a genome annotator such as Prokka or Bakta writes for a "
                 "metagenome-assembled genome. K-12 carries several well-studied cryptic prophages (DLP12, e14, "
                 "rac, Qin, CP4-6, CP4-57 ...) acquired by horizontal transfer."),
    citation="Durfee et al., J Bacteriol 2008 (GenBank CP000948), Ensembl Bacteria annotation via Illumina iGenomes",
    license="INSDC/Ensembl public data (no restrictions)",
    homepage="https://www.ncbi.nlm.nih.gov/nuccore/CP000948",
    remotes=[Remote("genome.fa", f"{_DH10B}/Sequence/WholeGenomeFasta/genome.fa",
                    "b309bbe44a8a5fff8a2b96020884747cdbf91230d8af9b768001573b788003d0", 4.8),
             Remote("genes.gtf", f"{_DH10B}/Annotation/Genes/genes.gtf",
                    "e42ee57612a280abaf9ef28b660663f156434f2ca1083c8d0832d25410def881", 7.6)],
    prepare=_prep_ecoli,
    dictionary={"tables": {
        "ecoli_dh10b_genes": {"description": "one row per protein-coding gene",
                              "columns": {"locus_tag": "gene id (ECDH10B_nnnn); joins to ecoli_dh10b_cds.id",
                                          "gene": "gene name (int* = integrase, ins* = insertion-sequence transposase)",
                                          "start": "first base (1-based)", "end": "last base", "strand": "+ or -"}},
        "ecoli_dh10b_cds": {"description": "coding sequences (start to stop codon, sense strand) from the .ffn file",
                            "columns": {"id": "locus tag", "description": "gene name", "sequence": "nucleotide sequence",
                                        "gc_percent": "GC content of the gene"}},
        "ecoli_dh10b": {"description": "the genome FASTA: one row (the chromosome); sequence is truncated for display"},
    }},
))

_GENUS = ("SELECT p.sample, s.body_site, p.taxon, p.relative_abundance FROM metaphlan_profiles p "
          "JOIN samples s USING (sample) WHERE p.rank = 'genus'")

tutorial(Tutorial(
    id="mg-pie", domain="microbiome", dataset="hmp-body-sites",
    title="Pie charts of who is there",
    summary="Summarise the community at each body site as pie charts of the main genera and phyla.",
    learn=["filtering to one taxonomic rank", "averaging relative abundances", "pie vs stacked bars"],
    steps=[
        Step("Pie chart of the average stool community at genus level.",
             "Bacteroides is about half the pie (51%), then Alistipes (12%), Eubacterium, Prevotella, "
             "Parabacteroides, Ruminococcus and Faecalibacterium.",
             {"plot": "pie", "sql": _GENUS + " AND s.body_site = 'stool'",
              "params": {"category": "taxon", "value": "relative_abundance", "top_n": 8,
                         "title": "Stool, mean genus abundance"}},
             lambda s: true(s["top"] == "Bacteroides"), figure=True),
        Step("Now one pie per body area (gut, oral, airways, skin, vaginal), genus level.",
             "Each area has its own dominant genus: Bacteroides in the gut (51%), Streptococcus in the mouth "
             "(29%), Propionibacterium on skin (74%) and in the nose (45%), Lactobacillus in the vagina (92%).",
             {"plot": "pie", "sql": ("SELECT s.area, p.taxon, p.relative_abundance FROM metaphlan_profiles p "
                                     "JOIN samples s USING (sample) WHERE p.rank = 'genus'"),
              "params": {"category": "taxon", "value": "relative_abundance", "facet": "area", "top_n": 10}},
             lambda s: (true(s["largest_slice_per_facet"]["gut"] == "Bacteroides"),
                        true(s["largest_slice_per_facet"]["oral"] == "Streptococcus"),
                        true(s["largest_slice_per_facet"]["vaginal"] == "Lactobacillus")), figure=True),
        Step("Same for phylum level in stool, as a donut.",
             "Bacteroidetes (~76%) and Firmicutes (~20%) make up nearly all of the gut community.",
             {"plot": "pie", "sql": ("SELECT p.taxon, p.relative_abundance FROM metaphlan_profiles p JOIN samples s "
                                     "USING (sample) WHERE p.rank = 'phylum' AND s.body_site = 'stool'"),
              "params": {"category": "taxon", "value": "relative_abundance", "donut": True, "labels": "both"}},
             lambda s: true(sum(v for k, v in s["slices_pct"]["all"].items() if k in ("Bacteroidetes", "Firmicutes")) > 85)),
    ]))

tutorial(Tutorial(
    id="mg-composition", domain="microbiome", dataset="hmp-body-sites",
    title="Community composition by body site",
    summary="Stacked bars per sample, and a table of the dominant genus at every site.",
    learn=["stacked relative-abundance bars", "ranking taxa within groups"],
    steps=[
        Step("Stacked bar chart of genus composition for 10 stool and 10 tongue samples.",
             "Stool bars are mostly Bacteroides; tongue bars are mostly Streptococcus, Veillonella, Prevotella "
             "and Haemophilus.",
             {"plot": "composition", "sql": (
                 "WITH pick AS (SELECT sample, body_site FROM samples WHERE body_site IN ('stool', 'tongue_dorsum') "
                 "QUALIFY row_number() OVER (PARTITION BY body_site ORDER BY sample) <= 10) "
                 "SELECT p.sample, k.body_site, p.taxon, p.relative_abundance FROM metaphlan_profiles p "
                 "JOIN pick k USING (sample) WHERE p.rank = 'genus'"),
              "params": {"sample": "sample", "category": "taxon", "value": "relative_abundance", "group": "body_site",
                         "top_n": 10}}, figure=True),
        Step("What is the most abundant genus at each body site, on average?",
             "Stool: Bacteroides (51%); most oral sites: Streptococcus (throat: Neisseria; plaque: Prevotella "
             "or Corynebacterium); skin and nose: Propionibacterium; vaginal sites: Lactobacillus (89-99%).",
             {"query": ("WITH m AS (SELECT s.body_site, p.taxon, sum(p.relative_abundance) / any_value(n.n) AS mean_pct "
                        "FROM metaphlan_profiles p JOIN samples s USING (sample) "
                        "JOIN (SELECT body_site, count(*) n FROM samples GROUP BY 1) n ON n.body_site = s.body_site "
                        "WHERE p.rank = 'genus' GROUP BY 1, 2) "
                        "SELECT body_site, arg_max(taxon, mean_pct) AS top_genus, round(max(mean_pct), 1) AS mean_pct "
                        "FROM m GROUP BY 1 ORDER BY 1")},
             lambda df: (true(df.set_index("body_site").loc["stool", "top_genus"] == "Bacteroides"),
                         true(df.set_index("body_site").loc["posterior_fornix", "top_genus"] == "Lactobacillus"))),
    ]))

tutorial(Tutorial(
    id="mg-diversity", domain="microbiome", dataset="hmp-body-sites",
    title="Diversity: which sites are richest, and do sites differ?",
    summary="Alpha diversity per body area, then beta diversity (Bray-Curtis PCoA) with PERMANOVA.",
    learn=["Shannon and richness", "PCoA ordination", "PERMANOVA and its caveats"],
    steps=[
        Step("Compare species-level Shannon diversity across body areas; save as hmp_div.",
             "690 samples, 397 species. The vagina (Lactobacillus-dominated) is the least diverse "
             "(Kruskal-Wallis p ~ 1e-77), and body areas separate strongly (PERMANOVA R2 ~ 0.38, p at the "
             "permutation floor).",
             {"analysis": "diversity", "save_as": "hmp_div",
              "sql": ("SELECT p.sample, s.area, p.taxon, p.relative_abundance FROM metaphlan_profiles p "
                      "JOIN samples s USING (sample) WHERE p.rank = 'species'"),
              "params": {"sample": "sample", "taxon": "taxon", "count": "relative_abundance", "group": "area",
                         "permutations": 199}},
             lambda s: (less(s["permanova"]["p"], 0.01), greater(s["permanova"]["R2"], 0.15))),
        Step("Box plot of Shannon diversity by area.",
             "Vaginal samples sit lowest; oral and gut highest.",
             {"plot": "boxplot", "sql": "SELECT area, shannon FROM results.hmp_div",
              "params": {"x": "area", "y": "shannon", "order": ["gut", "oral", "airways", "skin", "vaginal"]}},
             lambda s: less(s["test"]["p"], 1e-10), figure=True),
        Step("PCoA of Bray-Curtis distances coloured by area.",
             "Separate clouds for gut, oral, vaginal and skin/airways samples.",
             {"plot": "ordination", "sql": "SELECT * FROM results.hmp_div_pcoa",
              "params": {"x": "PCo1", "y": "PCo2", "group": "area"}}, figure=True),
    ]))

_CDS = ("SELECT g.locus_tag, g.gene, g.start, g.\"end\", c.sequence FROM ecoli_dh10b_genes g "
        "JOIN ecoli_dh10b_cds c ON c.id = g.locus_tag")
_HGT = {"analysis": "hgt_islands", "sql": _CDS, "save_as": "ecoli_hgt",
        "params": {"gene": "locus_tag", "sequence": "sequence", "start": "start", "end": "end", "name": "gene"}}

tutorial(Tutorial(
    id="mg-hgt", domain="microbiome", dataset="ecoli-genome",
    title="Detect horizontally transferred genes and genomic islands",
    summary=("Screen every gene of an E. coli genome for foreign composition, merge neighbours into islands and "
             "check them against the known prophages."),
    learn=["GC content, GC3 and codon-usage bias", "from atypical genes to islands",
           "how to sanity-check islands (integrases at the edges)"],
    steps=[
        Step("Find horizontally transferred genes and genomic islands in the E. coli genome; save as ecoli_hgt.",
             "3,725 genes of 300 bp or more at ~51.5% GC; about a fifth look compositionally atypical and they "
             "merge into ~55 candidate islands. The largest include the known cryptic prophages CP4-6 (intF, "
             "~0.25 Mb), rac (intR, recE, racR, ~1.5 Mb), Qin (stfQ, dicA, ~1.72 Mb) and KpLE2 (intB, ~4.6 Mb), "
             "plus the O-antigen (rfb) cluster and the phn operon.",
             _HGT,
             lambda s: (between(s["genome_mean_gc"], 50, 53), between(s["islands"], 20, 120),
                        true({"intF", "intR", "intB"} <= {x.strip() for i in s["largest_islands"]
                                                          for x in i.get("mobility_genes", "").split(",")}))),
        Step("Plot GC content of every gene along the genome, highlighting genes in islands.",
             "Most genes sit near 52% GC; island genes form low-GC clusters scattered around the chromosome.",
             {"plot": "genome_track", "sql": ("SELECT start, gc, CASE WHEN island IS NULL THEN 'background' ELSE "
                                              "'island' END AS status FROM results.ecoli_hgt"),
              "params": {"start": "start", "y": "gc", "color": "status", "kind": "points", "hlines": [52],
                         "ylabel": "gene GC %"}}, figure=True),
        Step("List the islands with their genes. Which ones look like prophages?",
             "Islands carrying an integrase (int*) next to phage genes are prophages: rac (intR, recE, racR), "
             "CP4-6 (intF), KpLE2 (intB) and a lambda-like island (cI, cII, Rz). Islands of IS elements "
             "(ins*) and the rfb O-antigen cluster are other classic transfers.",
             {"query": ("SELECT island, start, \"end\", genes, mean_gc, mobility_genes, gene_names FROM "
                        "results.ecoli_hgt_islands ORDER BY genes DESC LIMIT 15")},
             lambda df: true(df["mobility_genes"].fillna("").str.contains(r"\bint", regex=True).sum() >= 2)),
        Step("Are island genes really different? Box plot of codon-usage distance for island vs other genes.",
             "Island genes have much higher codon-usage distance (Mann-Whitney p << 0.001).",
             {"plot": "boxplot", "sql": ("SELECT CASE WHEN island IS NULL THEN 'rest of genome' ELSE 'island' END AS "
                                         "where_, codon_b FROM results.ecoli_hgt"),
              "params": {"x": "where_", "y": "codon_b", "xlabel": "", "ylabel": "codon usage distance (Karlin B)"}},
             lambda s: less(s["test"]["p"], 1e-10), figure=True),
    ]))
