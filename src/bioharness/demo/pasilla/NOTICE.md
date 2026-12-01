# pasilla example data

Real RNA-seq data from Brooks AN, Yang L, Duff MO, Hansen KD, Park JW, Dudoit S, Brenner SE,
Graveley BR. *Conservation of an RNA regulatory map between Drosophila and mammals.*
Genome Research 21:193-202 (2011), doi:10.1101/gr.108662.110. GEO accession GSE18508.

Drosophila S2-DRSC cells treated with dsRNA against *pasilla* (ps, FlyBase FBgn0261552), the fly
homologue of mammalian NOVA1/NOVA2, versus untreated controls.

- `gene_counts.tsv.gz` and `sample_annotation.csv`: the per-gene read counts and sample sheet
  from the Bioconductor data package `pasilla` (inst/extdata/pasilla_gene_counts.tsv and
  pasilla_sample_annotation.csv), unchanged apart from gzip. That package is licensed LGPL.
- `deseq2_treated_vs_untreated.csv.gz`: derived by bio-harness with pydeseq2, design
  `~ type + condition`, genes with >= 10 total counts. Rebuild with `scripts/make_pasilla_example.py`.
