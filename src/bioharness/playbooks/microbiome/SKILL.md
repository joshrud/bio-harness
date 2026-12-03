---
name: microbiome
description: "Microbiome and metagenomics (16S/ITS amplicon, shotgun): taxa tables from BIOM, QIIME 2, Kraken2/Bracken, MetaPhlAn; alpha/beta diversity, PERMANOVA, composition bars, differential abundance."
---
# Microbiome

## Tables
- BIOM -> `<name>` long (sample, taxon, count) + `<name>_taxonomy` (kingdom..species) + `<name>_samples` (if embedded).
- QIIME 2 exports: `feature-table.tsv` (wide; the first line is a comment: use `options: {skip: 1}` if needed), `taxonomy.tsv` (Feature ID, Taxon string).
- Kraken2 reports (`*.kreport`) and MetaPhlAn profiles: one table per file plus stacked `kraken_reports` / `metaphlan_profiles` with a `file` column when there are several.

## Usual questions -> tools
| Question | Do this |
|---|---|
| "Is diversity different between groups?" | `run_analysis` `diversity` (sample, taxon, count, group) -> alpha table + Kruskal tests. Plot `boxplot` of shannon by group from `results.<name>`. Mention depth: rarefy (`rarefy: <min depth>`) if depths differ > 10x. |
| "Do communities differ?" | same call gives PCoA (`results.<name>_pcoa`) and PERMANOVA; plot `ordination` with x_var/y_var from the summary. Note PERMANOVA is sensitive to dispersion. |
| "What's in my samples?" | `composition` at genus or phylum (join taxonomy, aggregate counts by rank in SQL), top 10 + Other. |
| "Pie chart of who is there" | `pie` template (category = taxon, value = relative_abundance) after filtering ONE rank in SQL; `facet` = body site / group gives one pie per group; top_n groups the rest as Other. |
| "Horizontal gene transfer / genomic islands" | `run_analysis` `hgt_islands` on one row per gene with its CDS sequence and start (FASTA `.ffn` joined to a GFF/gene table): GC, GC3 and codon-usage (Karlin B) z-scores, atypical genes merged into islands with mobility genes listed. Plot `genome_track` (start, gc, color = island status). Give `name` (gene names) so ribosomal proteins are not flagged. |
| "Which taxa differ?" | `differential_features` with transform `clr` and method `moderated_t` or `wilcoxon`; filter rare taxa (`min_valid`). State that this is a compositional approximation (ANCOM-BC / ALDEx2 / MaAsLin2 are the field standards). |

## Pitfalls
- Relative abundances are compositional: an increase in one taxon lowers the others.
- Don't compare raw counts across samples with different depths.
- Contaminants/negative controls: ask if blanks exist and exclude them.
