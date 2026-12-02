---
name: variants
description: "DNA-seq variant data (germline or somatic, WGS/WES/panels) from VCF or MAF: mutation frequencies, oncoprints, VAF distributions, tumour mutational burden, co-occurrence and annotation lookups."
---
# Variants (VCF / MAF)

## Tables
- VCF -> `<name>` (one row per variant: chrom, pos, ref, alt, qual, filter, `info_*`, and gene/consequence/impact/hgvs_p when SnpEff `ANN` or VEP `CSQ` is present) and `<name>_genotypes` (variant x sample: gt, is_alt, dp, ad_ref, ad_alt, vaf).
- MAF -> one row per mutation with `Hugo_Symbol`, `Tumor_Sample_Barcode`, `Variant_Classification`, `t_alt_count`, `t_depth` ...

## Usual questions -> tools
| Question | Do this |
|---|---|
| "Which genes are most often mutated?" | SQL count of distinct samples per gene (exclude Silent/synonymous unless asked); `bar` template. |
| "Oncoprint of the top genes" | `oncoprint` template (sample, gene, alteration). Pass `all_samples` (from the clinical table) so unmutated samples count. |
| "TMB per sample / by group" | count non-synonymous coding mutations per sample / Mb of target (ask for the panel/exome size; ~30-38 Mb for exomes); `boxplot` + `compare_groups`. |
| "VAF distribution" | `histogram` of vaf (genotypes table or `t_alt_count / t_depth`), per sample with `hue`. Clonal ~0.5 (diploid, pure tumour), subclonal lower. |
| "Do mutations in A and B co-occur / exclude?" | per-sample 0/1 flags in SQL, `contingency` (Fisher) on A vs B; many pairs -> `by` and report BH. |
| "Is mutation X associated with response/survival?" | join to clinical; `contingency` or `survival` with group = mutated. |
| "What is this variant?" | Pair with BioMCP / MyVariant / ClinVar MCP servers if connected; otherwise report the annotation fields present. |

## Pitfalls
- FILTER != PASS variants are usually excluded; say whether you did.
- Multi-allelic sites: alt may list several alleles.
- Germline vs somatic: don't call a germline VCF "mutations in the tumour".
- Calling variants from BAM/FASTQ is upstream (nf-core/sarek, GATK, DeepVariant).
