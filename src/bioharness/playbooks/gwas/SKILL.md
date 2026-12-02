---
name: gwas
description: "GWAS, QTL and association summary statistics: Manhattan and QQ plots, genomic inflation, lead loci, regional lookups."
---
# GWAS / association results

Summary statistics are plain tables (PLINK `.glm.*`, REGENIE, SAIGE, GWAS Catalog TSV). Typical columns: CHROM/#CHROM, POS/BP, ID/SNP, A1/ALT, BETA or OR, SE, P, (A1_FREQ, N).

| Question | Do this |
|---|---|
| "Manhattan plot" | `manhattan` template (chrom, pos, p, label=SNP id). Summary reports lead loci (1 Mb windows) and lambda. For millions of rows, `WHERE p < 0.01 OR random() < 0.05` keeps the plot light: say so. |
| "Is there inflation?" | `qq` template; lambda_GC > 1.1 suggests stratification or polygenicity, check with the user. |
| "Top hits" | `SELECT ... ORDER BY p LIMIT 20`; genome-wide significance is p < 5e-8. |
| "Region around a gene/SNP" | filter chrom and pos +/- 500 kb; `scatter` of pos vs -log10(p). |
| "Effect of a SNP on a trait in my cohort" | if genotype calls are in a table: `compare_groups` / `regression` of trait ~ genotype dosage + covariates. |

Running the association itself (PLINK/REGENIE) is upstream. Report N and the model if the file says them.
