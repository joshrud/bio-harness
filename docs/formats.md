# File formats

Drop files into your data folder (or pass them with `bioharness init --data PATH`) and they appear as
tables. Nothing is converted in place: bio formats are read once into a Parquet cache under
`.bioharness/cache/` and re-read only when the file changes. Text tables (CSV, TSV, TXT, JSON,
Parquet) are queried directly.

| Area | Formats (extensions) | Tables you get |
|---|---|---|
| Spreadsheets | Excel `.xlsx .xlsm .xls` | one table per sheet; a sheet laid out as a 96/384-well plate grid becomes a long table (`well`, `row`, `col`, `value`) |
| Plate readers | CSV/TSV exports shaped as a plate grid (detected automatically, or `format: plate`) | long table per plate |
| Clinical and stats packages | SAS `.xpt .sas7bdat`, SPSS `.sav .zsav .por`, Stata `.dta` | the dataset, with variable labels shown as column descriptions |
| R | `.rds .rdata .rda` (install the `r` extra) | one table per data frame |
| Variants | VCF `.vcf .vcf.gz .vcf.bgz` | `variants` (one row per variant, INFO fields as columns, SnpEff ANN / VEP CSQ split out) and `genotypes` (sample, GT, DP, GQ, AD) |
| Somatic mutations | MAF `.maf .maf.gz .maf.txt` | one row per mutation |
| Intervals and peaks | BED `.bed`, `.narrowPeak .broadPeak .bedGraph .bdg` (gzipped too) | one row per interval with named columns |
| Annotation | GTF/GFF `.gtf .gff .gff3` (gzipped too) | one row per feature, attributes split into columns (gene_id, gene_name, ...) |
| Gene sets | GMT `.gmt` | long table (`set`, `gene`), ready for the enrichment analysis |
| Single-cell | AnnData `.h5ad`, 10x `.h5`, Matrix Market `.mtx` (with its features/barcodes files) | `.h5ad`: `obs` (cell metadata plus UMAP/PCA/spatial coordinates), `var` (genes) and `expression` (long: cell, gene, value, zeros left out); `.h5`/`.mtx`: the long expression table |
| Flow cytometry | FCS `.fcs` | one row per event, channels named by marker; a folder of FCS files is also stacked into `fcs_events` with a `file` column |
| Microbiome | BIOM `.biom` (JSON and HDF5), Kraken reports `.kreport .k2report`, MetaPhlAn profiles (detected) | long counts with taxonomy columns; folders of Kraken or MetaPhlAn files are stacked into `kraken_reports` / `metaphlan_profiles` |
| Counts | featureCounts output (detected) | one row per gene, sample columns renamed from BAM paths |
| Sequences | FASTA `.fa .fasta .fna .faa`, FASTQ `.fq .fastq` (gzipped too) | one row per sequence: id, length, GC %, N count (FASTA adds the sequence; FASTQ adds mean quality and Q30 fraction) |
| Trees | Newick `.nwk .newick .tree .treefile .tre` | one row per node (node_id, parent_id, name, branch_length, is_tip, root_distance), for the `tree` figure |
| Structures | PDB `.pdb .ent`, mmCIF `.cif .mmcif` | one row per atom, plus a `residues` table (chain, residue, B-factor, which holds pLDDT for AlphaFold models) |
| Chemistry | SDF/MOL `.sdf .sd .mol` | one row per molecule with its properties; SMILES and descriptors with the `chem` extra (RDKit) |
| Columnar | Parquet, Feather/Arrow `.feather .arrow .ipc` | the table |

Databases (DuckDB, SQLite, Postgres, MySQL, the Benchling warehouse) are attached read-only; see
[harness.yaml](harness-yaml.md).

## Options

Per source in `harness.yaml`:

```yaml
sources:
  - name: data
    path: data
    options:
      format: plate          # force a reader for files whose extension doesn't say (plate, kraken, metaphlan, featurecounts)
      layer: counts          # .h5ad: read a layer instead of X
      genes: [CD3E, MS4A1]   # .h5ad/.h5/.mtx: keep only these genes in `expression`
      max_events: 200000     # .fcs: subsample events above this
```

`bioharness check` lists every table, and notes any file it could not read and why.
