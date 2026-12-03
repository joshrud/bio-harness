# Reference: analyses, figures and playbooks

Generated from the code by `scripts/make_reference_docs.py`; don't edit by hand. You never need to
type these names: ask in plain English and the assistant picks the analysis and figure. This page is
for checking what is available and what each option means.

- [Analyses](#analyses) (`bioharness-stats` server, `run_analysis`)
- [Figures](#figures) (`bioharness-plot` server, `make_plot`)
- [Playbooks](#playbooks) (domain guidance the assistant loads with `get_playbook`)

## Analyses

Each analysis saves its result tables in the run folder and makes them queryable as `results.<name>` (and `results.<name>_<part>`) for follow-up questions and figures.

### `adjust_pvalues`

Multiple-testing correction for a column of p-values (e.g. many genes, many endpoints, many subgroups): Benjamini-Hochberg FDR (default), Benjamini-Yekutieli, Holm or Bonferroni. Returns the input with p_adj added, optionally within groups (`by`).

| Parameter | Meaning |
|---|---|
| `p` | required: p-value column |
| `method` | bh (default) / by / holm / bonferroni |
| `by` | optional: correct separately within each level of this column |

### `agreement`

Agreement between two measurement methods on the same samples (assay comparison, method transfer, inter-rater): Bland-Altman bias and 95% limits of agreement with CIs, proportional-bias check, Lin's concordance correlation coefficient and Pearson r. Returns per-sample mean and difference for plotting.

| Parameter | Meaning |
|---|---|
| `method1` | required: column with measurements from method 1 |
| `method2` | required: column with measurements from method 2 |
| `id` | optional: sample id column carried into the per-sample table |
| `log` | true to compare on the log scale (ratio limits), useful when error grows with the level |

### `compare_groups`

Compare a numeric value between groups: t-test / Welch / Mann-Whitney for two groups, ANOVA / Welch ANOVA / Kruskal-Wallis for more, paired t / Wilcoxon / Friedman with pair_id. 'auto' checks normality and variances and says which test it chose. Reports n, mean, SD, median per group, effect size, and Holm-adjusted pairwise comparisons. With `by`, runs separately for each level (e.g. per gene or per timepoint).

| Parameter | Meaning |
|---|---|
| `value` | required: numeric column |
| `group` | required: column with the groups to compare |
| `test` | auto (default) / t / welch / mannwhitney / anova / welch_anova / kruskal / paired_t / wilcoxon / friedman |
| `pair_id` | optional: subject/donor column for paired or repeated-measures designs |
| `by` | optional: column (or list) to run the comparison separately within, e.g. gene or timepoint |
| `reference` | optional: control group; pairwise tests are then each-vs-reference instead of all pairs |
| `order` | optional: list giving group order |
| `alternative` | two-sided (default) / less / greater (two-group tests only) |

### `contingency`

Association between two categorical columns (e.g. response by arm, mutation A vs mutation B, adverse event by treatment): counts and row percentages, chi-square or Fisher's exact test (chosen automatically when expected counts are small), and for 2x2 tables the odds ratio and risk difference with 95% CIs. Works on one row per subject, or on pre-counted data with `count`. With `by`, tests within each level (e.g. per AE term).

| Parameter | Meaning |
|---|---|
| `row` | required: categorical column (e.g. treatment arm) |
| `col` | required: categorical outcome column (e.g. responder yes/no) |
| `count` | optional: column with counts if the data are already aggregated |
| `test` | auto (default) / chisq / fisher |
| `by` | optional: run separately within each level (e.g. per adverse-event term), BH-adjusted |
| `row_order / col_order` | optional lists; for 2x2 the first row/col are 'exposed'/'event' |

### `copy_number`

Copy-number calling for tumour DNA (WGS/WES/panel/arrays). Input is log2 copy ratios, either SEGMENTS (sample, chrom, start, end, log2 / seg.mean, as in .seg or CNVkit .cns files) or BINS (one row per target or window, as in CNVkit .cnr); bins are first segmented with circular-binary-style segmentation. Each segment gets an estimated copy number (optionally corrected for tumour purity and ploidy) and a call: deep deletion, loss, neutral, gain or amplification. With a gene table (extra_sql genes: gene, chrom, start, end) it reports per-gene copy number per sample and the share of samples gaining or losing each gene. Also returns genome-wide gain/loss frequencies in 1 Mb bins and the fraction of the genome altered per sample.

| Parameter | Meaning |
|---|---|
| `sample` | sample column (optional when there is one sample) |
| `chrom / start / end` | required: genomic position columns (chromosome names with or without 'chr') |
| `log2` | required: log2 copy ratio column (seg.mean, log2) |
| `input` | auto (default) / segments / bins. auto: bins when rows are many and short per sample |
| `weight` | optional bin weight column (bins input), e.g. CNVkit weight |
| `gain / loss` | log2 thresholds for gain / loss (default 0.2 / -0.2) |
| `amp / deep_del` | log2 thresholds for amplification / deep deletion (default 0.8 / -1.0) |
| `purity` | optional tumour purity 0-1 to correct copy-number estimates (default 1) |
| `ploidy` | baseline ploidy (default 2) |
| `genes` | optional list of gene names to keep from the gene table (default all; per-sample rows only when <= 500 genes) |
| `min_bins` | minimum bins per segment when segmenting (default 5) |
| `alpha` | significance for accepting a change point when segmenting (default 0.01) |
| `exclude_sex_chromosomes` | leave chrX/chrY out of frequencies and fraction altered (default true) |

### `correlation`

Correlation between numeric columns: Pearson (with 95% CI), Spearman or Kendall. Give x and y for one pair, or `columns` for every pair (a matrix, BH-adjusted). With `by`, correlates within each level (e.g. per gene).

| Parameter | Meaning |
|---|---|
| `x` | numeric column (one-pair mode) |
| `y` | numeric column (one-pair mode) |
| `columns` | list of numeric columns (matrix mode; all pairs) |
| `method` | pearson (default) / spearman / kendall |
| `by` | optional: column to correlate within, e.g. gene |

### `crispr_screen`

Pooled CRISPR (or shRNA) screen hit calling from raw guide read counts, MAGeCK-style: median-ratio normalisation, guide log2 fold changes between two conditions (e.g. final vs initial time point, drug vs vehicle), then robust rank aggregation (alpha-RRA) of each gene's guides with permutation p-values and FDR, separately for depletion (essential / sensitising genes) and enrichment (resistance genes). Also reports screen QC per sample: reads, zero-count guides and Gini index. Input: long table of guide, gene, sample, count plus a condition column (join a sample sheet).

| Parameter | Meaning |
|---|---|
| `guide` | required: sgRNA id column |
| `gene` | required: gene column (controls such as NonTargeting are kept as genes) |
| `sample` | required: sample column |
| `count` | required: raw read count column |
| `group` | required: condition column (e.g. timepoint or treatment) |
| `case` | required: level of group to test (e.g. final, drug) |
| `control` | required: reference level (e.g. initial, vehicle, plasmid) |
| `min_count` | drop guides whose mean control count is below this (default 10) |
| `alpha` | RRA: only guides in the top alpha fraction count towards a gene's score (default 0.25) |
| `permutations` | null draws per guide number for RRA p-values (default 20000) |

### `differential_features`

Per-feature differential testing between two groups with Benjamini-Hochberg FDR, for any omics table: genes (RNA-seq counts -> DESeq2), proteins (MaxQuant/DIA-NN intensities, Olink NPX, SomaScan), metabolites, lipids, taxa, peaks, CpG beta values, CRISPR guides. Methods: deseq2 (raw integer counts), moderated_t (limma-style empirical-Bayes t, good default for log intensities, supports covariates such as batch or donor for paired designs), welch, wilcoxon. Optional log2/CLR transform, median/CPM/total-sum normalisation, minimum-valid-values filter and half-minimum imputation. Input is LONG format: one row per feature x sample, with the group (and covariates) joined on. Output: one row per feature with log2fc, p, padj.

| Parameter | Meaning |
|---|---|
| `feature` | required: feature id column (gene, protein, metabolite, taxon ...) |
| `sample` | required: sample id column |
| `value` | required: abundance column (raw counts for deseq2) |
| `group` | required: condition column |
| `case` | group level of interest (numerator) |
| `control` | reference group level (denominator) |
| `method` | auto (default: deseq2 for integer counts, else moderated_t) / deseq2 / moderated_t / welch / wilcoxon |
| `covariates` | optional list of sample-level columns to adjust for (deseq2, moderated_t), e.g. ['batch'] or ['donor'] |
| `transform` | auto (default) / none / log2 / log2p1 / clr. auto: log2 for unlogged intensities, none for counts with deseq2 |
| `normalize` | none (default) / median / cpm / tss (relative abundance). Applied before the transform |
| `min_valid` | minimum non-missing values per group to test a feature (default 2) |
| `impute` | none (default) / halfmin (replace missing with half the feature minimum, after filtering) |
| `zero_is_missing` | treat 0 as missing (default: true for intensities, false for counts) |

### `diversity`

Microbiome / ecology diversity from a long count table (sample, taxon, count): alpha diversity per sample (observed, Shannon, Simpson, Chao1, depth) with a Kruskal-Wallis test across groups, beta diversity (Bray-Curtis or Jaccard) with PCoA coordinates and PERMANOVA. Optional rarefying to an even depth. Also works for TCR/BCR clonotype repertoires and any community-count data.

| Parameter | Meaning |
|---|---|
| `sample` | required: sample id column |
| `taxon` | required: taxon / OTU / ASV / clonotype column |
| `count` | required: count (or relative abundance) column |
| `group` | optional: column for group tests (joined sample metadata) |
| `metric` | bray (default) / jaccard |
| `rarefy` | optional: depth to rarefy to (samples below it are dropped), seeded |
| `permutations` | PERMANOVA permutations (default 999) |

### `dose_response`

Fit dose-response or kinetic curves per group: 4-parameter logistic (Hill) giving IC50/EC50 with 95% CI, Hill slope, top, bottom and R²; 3PL (bottom fixed at 0); Michaelis-Menten (Vmax, Km); exponential growth (rate, doubling time). Also returns a fitted-curve table for plotting. Concentrations of 0 are kept for the fit's baseline but can't sit on a log axis.

| Parameter | Meaning |
|---|---|
| `dose` | required: concentration/dose (or substrate, or time for growth) column |
| `response` | required: response column (e.g. % viability, signal, rate, OD) |
| `group` | optional: fit one curve per group (compound, cell line ...) |
| `model` | 4pl (default) / 3pl / mm (Michaelis-Menten) / exp (exponential growth) |
| `compare` | true to test whether EC50s differ between groups (extra sum-of-squares F test vs shared EC50) |

### `enrichment`

Over-representation analysis (hypergeometric test, BH-adjusted) of a gene/protein/metabolite hit list against gene sets (GO, KEGG, Reactome, MSigDB hallmarks, your own lists). The main query is the tested feature list (the background): one row per feature, with a selection column or p/fold-change columns to threshold. Gene sets come from `sets_sql`, a second query returning (set, gene) rows, e.g. from a .gmt file in the data folder.

| Parameter | Meaning |
|---|---|
| `feature` | required: feature id column in the main query (must use the same ids as the gene sets) |
| `sets_sql` | required: SQL returning gene sets as rows with columns `set` and `gene` (see the .gmt reader) |
| `selected` | optional: boolean/0-1 column marking hits; otherwise thresholds below are used |
| `padj` | optional: adjusted p column for thresholding (default padj_threshold 0.05) |
| `log2fc` | optional: fold-change column; with direction 'up'/'down' or abs threshold |
| `padj_threshold` | default 0.05 |
| `fc_threshold` | absolute log2 fold-change threshold (default 0) |
| `direction` | both (default) / up / down |
| `min_size / max_size` | gene-set size limits after intersecting with the background (default 5 / 500) |

### `hgt_islands`

Horizontal gene transfer (HGT) screen for a bacterial genome or metagenome-assembled genome, by sequence composition: genes that arrived recently from another species still carry the donor's GC content and codon usage. For every protein-coding gene it computes GC%, GC at third codon positions (GC3) and the codon-usage distance from the genome's own average (Karlin's B), turns them into z-scores, flags atypical genes and merges runs of neighbouring atypical genes into candidate genomic islands (prophages, pathogenicity islands, integrative elements). Input: one row per gene with its nucleotide sequence (e.g. a Prokka/Bakta .ffn joined to its .gff) and position. Compositional methods miss old or GC-matched transfers; confirm candidates with phylogeny or by looking for integrases, transposases and tRNA sites at the edges.

| Parameter | Meaning |
|---|---|
| `gene` | required: gene / locus tag column |
| `sequence` | required: coding nucleotide sequence column (start to stop codon, sense strand) |
| `start` | required: gene start position (bp) |
| `end` | optional: gene end position |
| `contig` | optional: contig / chromosome column (islands never span contigs) |
| `name` | optional: gene name or product column, listed per island (helps spot integrases, transposases) |
| `z` | z-score above which a gene is atypical (default 1.5) |
| `min_genes` | minimum atypical genes in an island (default 4) |
| `window` | look-ahead in genes when chaining atypical genes into an island (default 3: gaps of up to 2 typical genes) |
| `min_length` | skip genes shorter than this many bp (default 300) |

### `pca`

Principal component analysis of samples. Long input (feature, sample, value) for omics, or `columns` (a list of numeric columns, one row per sample) for clinical/lab panels. Options: log2, scaling, keep the top-N most variable features. Returns sample scores (with other per-sample columns carried along for colouring), variance explained and top loadings.

| Parameter | Meaning |
|---|---|
| `feature / sample / value` | long-format input |
| `columns` | wide-format input: list of numeric columns (one row per sample); give `id` too |
| `id` | wide-format sample id column |
| `log2` | log2(x+1) first (default false) |
| `scale` | standardise each feature to unit variance (default true) |
| `top_n` | keep the N most variable features (default all; 500 is typical for RNA-seq) |
| `n_components` | default 5 |

### `pk_nca`

Non-compartmental pharmacokinetics per subject from concentration-time data: Cmax, Tmax, Clast, Tlast, AUC0-last (linear-up/log-down), AUC0-inf, % extrapolated, terminal rate constant lambda_z (best adjusted R² over the last >= 3 points after Cmax), half-life, and CL/F and Vz/F when dose is given. Also summarises each group with geometric means and CV%. Exploratory; not a validated NCA.

| Parameter | Meaning |
|---|---|
| `subject` | required: subject id column |
| `time` | required: nominal or actual time after dose |
| `conc` | required: concentration column (BLQ as 0 or NULL) |
| `dose` | optional: dose column (same for every row of a subject) for CL/F and Vz/F |
| `group` | optional: dose group / cohort column for the summary |
| `auc_method` | linear-up-log-down (default) / linear |
| `min_lambda_points` | minimum points for lambda_z (default 3) |

### `plate_qc`

Assay quality per plate from control wells: Z' (Z-prime), signal/background, signal/noise and %CV of positive and negative controls. Optionally normalises every well to percent of control (0% = negative, 100% = positive) and computes a robust Z-score per well for hit calling.

| Parameter | Meaning |
|---|---|
| `value` | required: signal column |
| `well_type` | required: column saying what each well is |
| `positive` | label of positive-control wells in well_type (e.g. 'pos') |
| `negative` | label of negative-control wells (e.g. 'neg' or 'DMSO') |
| `plate` | optional: plate id column (QC per plate) |
| `normalize` | true to add percent_activity and robust_z for every well |

### `power`

Sample size or power for study planning (statsmodels): two-sample t-test, paired t-test, one-way ANOVA, two proportions, correlation, and log-rank (events needed, Schoenfeld). Give everything but the unknown (n or power). Effect sizes can come from pilot data: pass means and SD instead of Cohen's d. Needs no data query; use `SELECT 1` as the SQL.

| Parameter | Meaning |
|---|---|
| `test` | t2 (default) / paired_t / anova / proportions / correlation / logrank |
| `effect_size` | Cohen's d (t-tests), Cohen's f (anova), r (correlation) |
| `mean1 / mean2 / sd` | alternative to effect_size for t-tests |
| `p1 / p2` | proportions for the proportions test |
| `hazard_ratio` | for logrank (also give power; returns events needed) |
| `groups` | number of groups (anova) |
| `n` | sample size per group (leave out to solve for it) |
| `power` | target power, e.g. 0.8 (leave out to solve for it) |
| `alpha` | default 0.05 |
| `ratio` | n2/n1 allocation ratio (default 1) |

### `qpcr_ddct`

Relative qPCR quantification. Averages technical replicate Cts, computes delta-Ct against one or more reference genes (geometric mean), delta-delta-Ct against the control group, and fold change 2^-ddCt (or Pfaffl with per-gene efficiencies). Tests each group against control on delta-Ct (Welch t) and gives fold change with a 95% CI.

| Parameter | Meaning |
|---|---|
| `sample` | required: biological sample column |
| `target` | required: gene/target column |
| `ct` | required: Ct (Cq) column |
| `group` | required: condition column |
| `reference_genes` | required: list of housekeeping genes, e.g. ['GAPDH', 'ACTB'] |
| `control` | required: control level of group |
| `efficiency` | optional dict {gene: amplification efficiency, 2.0 = 100%}; default 2 for all |
| `undetermined_ct` | optional: Ct to use for 'Undetermined' wells (default: leave them out) |
| `max_rep_sd` | flag technical replicates whose Ct SD exceeds this (default 0.5) |

### `regression`

Regression model from an R-style formula (statsmodels): linear (OLS), logistic, Poisson, negative binomial, or a linear mixed model with random intercepts (e.g. repeated measures per patient). Returns one row per term with estimate, SE, 95% CI and p; odds ratios (logistic) or rate ratios (Poisson/NB) as exp(estimate). Use it for adjusted comparisons, ANCOVA (change ~ baseline + arm), interactions and trends.

| Parameter | Meaning |
|---|---|
| `formula` | required: e.g. 'response ~ C(arm) + age + sex' or 'log2_value ~ treatment * timepoint'. Wrap categorical numbers in C(); Q('name with spaces') for awkward column names; np.log(x) allowed |
| `family` | ols (default) / logistic / poisson / negbin / mixed |
| `groups` | mixed only: column with the grouping factor (e.g. subject_id) for random intercepts |
| `reference` | optional dict {column: reference level} for categorical variables |

### `roc`

Diagnostic/biomarker performance: ROC curve, AUC with a bootstrap 95% CI, the Youden-optimal cut-off and the sensitivity, specificity, PPV and NPV there (or at a cut-off you give). With `marker` in long format, evaluates many markers at once. Returns the curve for plotting.

| Parameter | Meaning |
|---|---|
| `score` | required: numeric biomarker / predicted-probability column |
| `outcome` | required: true class column (binary) |
| `positive` | value of outcome that counts as positive (default: 1/True/'yes'/the second sorted level) |
| `marker` | optional: column naming the marker (long format, one ROC per marker) |
| `cutoff` | optional: evaluate at this cut-off instead of Youden's |
| `n_boot` | bootstrap resamples for the AUC CI (default 1000) |

### `sc_cluster`

Standard single-cell RNA-seq workflow on raw counts (scanpy): normalise to 10,000 counts per cell and log1p, pick highly variable genes, PCA, nearest-neighbour graph, Leiden clusters and a UMAP. Also finds marker genes per cluster (Wilcoxon, cluster vs rest) and, if you give known marker genes per cell type, labels each cluster with the best-matching cell type. Input is long format (cell, gene, count); filter low-quality cells and doublets in SQL first. Output: one row per cell with cluster, cell_type, UMAP_1/UMAP_2 and PC_1..PC_n (part `markers` holds the marker genes; part `cluster_scores` the marker-set scores).

| Parameter | Meaning |
|---|---|
| `cell` | required: cell / barcode column |
| `gene` | required: gene column |
| `count` | required: raw UMI count column |
| `resolution` | Leiden resolution; higher gives more clusters (default 0.5) |
| `n_top_genes` | highly variable genes (default 2000) |
| `n_pcs` | principal components for the neighbour graph (default 30) |
| `n_neighbors` | neighbours per cell (default 15) |
| `batch` | optional per-cell batch/sample column for highly-variable-gene selection |
| `marker_sets` | optional {cell_type: [marker genes]}; each cluster gets the cell type whose markers score highest |
| `n_markers` | marker genes reported per cluster (default 25) |
| `seed` | random seed (default 0) |

### `sc_doublets`

Single-cell doublet detection with Scrublet (Wolock et al. 2019, as implemented in scanpy): simulates artificial doublets by adding random pairs of cells and scores each real cell by how many simulated doublets surround it. Input is raw counts in long format (cell, gene, count), ideally after removing low-quality cells. Returns one row per cell with doublet_score and predicted_doublet; run it per sample (give `sample`) when several 10x lanes are mixed. Only detects heterotypic doublets (two different cell types).

| Parameter | Meaning |
|---|---|
| `cell` | required: cell / barcode column |
| `gene` | required: gene column |
| `count` | required: raw UMI count column |
| `sample` | optional: run separately per sample / 10x lane |
| `expected_rate` | expected doublet rate (default: 0.8% per 1,000 cells loaded, the 10x guide, i.e. n_cells/1000*0.008) |
| `threshold` | optional doublet_score cut-off; default is chosen automatically from the simulated-doublet histogram |
| `n_pcs` | principal components (default 30) |

### `sc_qc`

Single-cell RNA-seq quality control from raw counts in long format (cell, gene, count). Per cell: total UMIs, genes detected, % mitochondrial (genes starting MT-/mt-), % ribosomal (RPS/RPL) and % haemoglobin reads. Flags outliers with the scverse-recommended median absolute deviation (MAD) rule on log counts, log genes and % mito (computed per sample when `sample` is given), plus optional hard limits. Returns one row per cell with `qc_pass` and the reason a cell failed, ready to plot (violin/histogram/scatter) or to filter on in SQL.

| Parameter | Meaning |
|---|---|
| `cell` | required: cell / barcode column |
| `gene` | required: gene symbol column (mitochondrial genes must start with MT- or mt-) |
| `count` | required: raw UMI count column (not log-normalised) |
| `sample` | optional: sample column; thresholds are then computed per sample |
| `nmads` | MADs from the median that count as an outlier for log counts and log genes (default 5) |
| `mito_nmads` | MADs for % mito (default 3) |
| `max_pct_mito` | hard upper limit on % mito (default 20; set null to use only the MAD rule) |
| `min_genes` | hard lower limit on genes detected (default 200) |
| `min_cells_per_gene` | report genes seen in fewer cells than this (default 3) |

### `standard_curve`

Standard curve for ELISA, MSD, BCA, Bradford, AlphaLISA or qPCR absolute quantification: fit the standards (linear, log-log linear, 4PL or 5PL), back-calculate every unknown, multiply by dilution, average replicates with %CV, and flag results outside the standard range. Also reports % recovery of each standard.

| Parameter | Meaning |
|---|---|
| `signal` | required: measured signal column (OD, RLU, Ct ...) |
| `concentration` | required: known concentration column; NULL/empty for unknown samples |
| `sample` | optional: sample id column used to average replicate wells of unknowns |
| `is_standard` | optional: boolean/text column marking standards (default: rows with a concentration) |
| `dilution` | optional: dilution-factor column applied to back-calculated unknowns |
| `blank` | optional: signal to subtract, or 'auto' to subtract the mean signal of concentration-0 standards |
| `model` | 4pl (default) / 5pl / linear / loglog |
| `plate` | optional: fit one curve per plate column |

### `survival`

Time-to-event analysis (lifelines): Kaplan-Meier median survival with 95% CI and survival at chosen times per group, log-rank test, and a Cox proportional-hazards model (hazard ratios with CI, adjusted for covariates, with a proportional-hazards check). CDISC ADTTE data: pass censor='CNSR' instead of event.

| Parameter | Meaning |
|---|---|
| `time` | required: follow-up time column |
| `event` | event indicator column (1/True = event happened, 0 = censored); or give censor |
| `censor` | censoring indicator column (1 = censored), e.g. CNSR in ADTTE |
| `event_value` | optional: the value in `event` that means an event, e.g. 'Dead' |
| `group` | optional: column to compare (e.g. arm). The first level in group_order is the Cox reference |
| `group_order` | optional list of group levels |
| `covariates` | optional list of extra Cox covariates (numeric or categorical) |
| `strata` | optional: column for a stratified Cox model / stratified log-rank |
| `timepoints` | optional list of times for survival-rate estimates, e.g. [12, 24] |

## Figures

Every figure also takes `style` (journal presets, palettes, sizes, fonts; see [plot styling](plot-styling.md)).

### `bar`

Bar chart of the mean of a numeric column per group with error bars (SD, SEM or 95% CI) and the individual points overlaid.

| Parameter | Meaning |
|---|---|
| `x` | required: grouping column |
| `y` | required: numeric column (raw values; the template computes the mean) |
| `hue` | optional: second grouping column |
| `error` | sd / sem / ci95 (default sem) |
| `order` | optional: list giving the order of x groups |
| `sort` | optional: desc / asc to order the bars by their mean (ignored when order is given) |
| `hue_order` | optional: list giving the order of hue groups |
| `points` | overlay individual points (default true) |
| `show_n` | add (n=...) to the group labels (default true) |
| `title / xlabel / ylabel` | optional labels |

### `bland_altman`

Bland-Altman agreement plot: difference between two methods against their mean, with the mean bias and 95% limits of agreement drawn and labelled.

| Parameter | Meaning |
|---|---|
| `method1` | required: column with method 1 values |
| `method2` | required: column with method 2 values |
| `percent` | plot the difference as % of the mean (default false) |
| `hue` | optional: colour points by this column |
| `title / xlabel / ylabel` | optional |

### `boxplot`

Box, violin or strip plot of a numeric column by group, with every point shown, n per group in the tick labels, and an optional significance test (Mann-Whitney / Welch t for 2 groups, Kruskal-Wallis for more).

| Parameter | Meaning |
|---|---|
| `x` | required: grouping column (e.g. treatment) |
| `y` | required: numeric column (e.g. expression) |
| `hue` | optional: second grouping column (e.g. timepoint) |
| `kind` | box / violin / strip (default box) |
| `order` | optional: list giving the order of x groups |
| `hue_order` | optional: list giving the order of hue groups |
| `points` | show individual points (default true) |
| `test` | auto / mannwhitney / ttest / kruskal / none (default auto; ignored when hue is set) |
| `test_label` | where to print the test result: top (inside, default) / title (under the title) / none |
| `show_n` | add (n=...) to the group labels (default true) |
| `log_y` | log10 y axis (default false) |
| `title / xlabel / ylabel` | optional labels |

### `composition`

Stacked relative-abundance bars (microbiome taxa per sample, cell-type proportions per sample or condition, variant classes per patient): each bar sums to 100%, the top-N categories get colours and the rest are pooled as 'Other'. Bars can be faceted or ordered by a group.

| Parameter | Meaning |
|---|---|
| `sample` | required: bar column (sample, patient, condition) |
| `category` | required: stacked category column (taxon, cell type) |
| `value` | optional: abundance column (default: count rows) |
| `group` | optional: group column; bars are ordered by group and the group is shown below |
| `top_n` | categories to show (default 10) |
| `normalize` | scale each bar to 100% (default true) |
| `title / ylabel` | optional |

### `density2d`

Two-marker density plot for flow/mass cytometry (or any large scatter): hexbin density of events, log or arcsinh axes, optional quadrant gate with the % of events in each quadrant; one panel per sample/group.

| Parameter | Meaning |
|---|---|
| `x` | required: x channel/marker column |
| `y` | required: y channel/marker column |
| `facet` | optional: one panel per value (sample, condition) |
| `transform` | none / log / arcsinh (default arcsinh with cofactor 150 for raw fluorescence > 1000, else none) |
| `cofactor` | arcsinh cofactor (default 150; 5 for CyTOF) |
| `gate_x / gate_y` | optional quadrant thresholds in the data's own (raw) units, e.g. 1000; drawn on the transformed axes |
| `title` | optional |

### `dose_response`

Dose-response curves: points (or mean +/- SD per dose) on a log-dose axis with a fitted 4-parameter logistic curve per group, and the IC50/EC50 for each group in the legend.

| Parameter | Meaning |
|---|---|
| `dose` | required: concentration column (> 0 for the log axis; 0 = vehicle, drawn at the left edge) |
| `response` | required: response column |
| `group` | optional: one curve per group (compound, cell line) |
| `summary_points` | true to draw mean +/- SD per dose instead of every replicate (default false) |
| `fit` | draw the 4PL fit (default true) |
| `dose_unit` | e.g. 'µM' for the axis label |
| `order` | optional list of groups |
| `title / xlabel / ylabel` | optional labels |

### `dotplot`

Dot plot of features by groups (single-cell marker genes by cluster, proteins by condition): dot colour = mean expression, dot size = fraction of cells/samples where the feature is detected (> 0). Long input: one row per cell (or sample) x feature.

| Parameter | Meaning |
|---|---|
| `feature` | required: gene/feature column |
| `group` | required: cluster / cell type column |
| `value` | required: expression column |
| `scale` | standardise each feature's means across groups (default true) |
| `feature_order / group_order` | optional lists |
| `title` | optional |

### `embedding`

Embedding scatter for single-cell / spatial / chemical-space data: UMAP, t-SNE, PCA or tissue coordinates, coloured by a category (cluster, cell type, sample; labels drawn at cluster centres) or by a continuous value (gene expression, score). Handles hundreds of thousands of points.

| Parameter | Meaning |
|---|---|
| `x` | required: first coordinate column (e.g. UMAP_1, spatial_x) |
| `y` | required: second coordinate column |
| `color` | optional: column to colour by (categorical or numeric) |
| `label_clusters` | write category names at their centres (default true for <= 40 categories) |
| `equal_aspect` | same scale on both axes (default true; use for spatial data) |
| `point_size` | marker area (default scales with n) |
| `vmax_quantile` | clip continuous colours at this quantile (default 0.99) |
| `title` | optional |

### `enrichment`

Enrichment dot plot of the top gene sets (e.g. results.<name> from the enrichment analysis): x = gene ratio or fold enrichment, dot size = overlap, colour = -log10 adjusted p.

| Parameter | Meaning |
|---|---|
| `term` | required: gene-set name column (e.g. set) |
| `p` | required: adjusted p column (e.g. padj) |
| `x` | x-axis column (default gene_ratio if present, else fold_enrichment) |
| `size` | size column (default overlap) |
| `top_n` | show this many most significant sets (default 15) |
| `title` | optional |

### `forest`

Forest plot: one row per term/subgroup/study with a point estimate and 95% CI, a reference line (1 for ratios, 0 for differences) and the numbers printed on the right. Use it on results tables such as results.<name>_cox (hazard ratios), regression odds ratios, subgroup analyses or meta-analyses.

| Parameter | Meaning |
|---|---|
| `label` | required: row label column (term, subgroup) |
| `estimate` | required: point estimate column (e.g. hazard_ratio) |
| `ci_low` | required: lower CI column |
| `ci_high` | required: upper CI column |
| `p` | optional: p-value column, printed next to each row |
| `group` | optional: section column (rows grouped under headers) |
| `log_scale` | log x axis (default: true when the reference is 1) |
| `reference` | reference line (default 1 if all estimates > 0 and the column looks like a ratio, else 0) |
| `favours` | optional [left text, right text], e.g. ['Favours drug', 'Favours placebo'] |
| `title / xlabel` | optional labels |

### `genome_track`

Values along the genome: copy-number profiles (bin log2 ratios as points with segments as lines), gain/loss frequency across many tumours (gains up, losses down), GC content or other per-window scores along a bacterial genome with flagged regions (genomic islands), coverage, methylation. Chromosomes are laid end to end with alternating shading, or zoom into one region. Genes or loci can be marked by name.

| Parameter | Meaning |
|---|---|
| `y` | required: value column (log2 ratio, % gained, GC %, score) |
| `start` | required: position (or start) column in base pairs |
| `end` | optional: end column; with it each row is drawn as a horizontal segment (copy-number segments) |
| `chrom` | optional: chromosome column (needed for genome-wide plots) |
| `y2` | optional: second value drawn downwards as a mirror (e.g. pct_loss under pct_gain), as filled areas |
| `kind` | auto (default) / points / segments / area. auto: segments with end, area with y2, else points |
| `color` | optional: category column to colour by (e.g. call: gain/loss/neutral, or island yes/no) |
| `region` | optional zoom, e.g. 'chr17', 'chr17:30-45' (Mb) or '4.5-4.7' (Mb, single-chromosome data) |
| `mark` | optional list of loci to label: [{'label': 'ERBB2', 'chrom': '17', 'pos': 37850000}] |
| `highlight` | optional list of regions to shade: [{'chrom': '1', 'start': 1e6, 'end': 2e6, 'label': '...'}] |
| `hlines` | optional y values for dashed reference lines (default 0 for log2-like data) |
| `ylim` | optional [low, high] |
| `title / ylabel` | optional |

### `heatmap`

Heatmap of a matrix (e.g. genes x samples) from long data (row, column, value), optionally z-scored per row and hierarchically clustered, with an optional annotation colour bar for columns.

| Parameter | Meaning |
|---|---|
| `row` | required: column giving heatmap rows (e.g. gene) |
| `col` | required: column giving heatmap columns (e.g. sample_id) |
| `value` | required: numeric column |
| `zscore` | z-score each row (default true) |
| `cluster` | cluster rows and columns (default true); or cluster_rows / cluster_cols separately |
| `col_annotation` | optional: column (constant per heatmap column) used to colour a bar above, e.g. treatment |
| `annotation_order` | optional: list giving the order of col_annotation groups (legend and colours) |
| `col_order` | optional: list giving the column order (used when columns aren't clustered) |
| `vmin / vmax` | optional: colour scale limits |
| `max_rows` | refuse to draw more than this many rows (default 200) |
| `title` | optional title |

### `histogram`

Histogram or density curve of a numeric column, optionally overlaid by group (e.g. VAF distribution, read lengths, marker intensity per sample, age by arm), with medians marked.

| Parameter | Meaning |
|---|---|
| `x` | required: numeric column |
| `hue` | optional: group column (overlaid) |
| `kind` | hist (default) / density / both |
| `bins` | number of bins (default auto) |
| `log_x` | log10 x axis (default false) |
| `stat` | count (default) / density / percent |
| `title / xlabel` | optional |

### `kaplan_meier`

Kaplan-Meier survival curves by group with censoring ticks, optional 95% CI bands, a numbers-at-risk table under the plot, median survival per group and the log-rank p-value. One row per subject.

| Parameter | Meaning |
|---|---|
| `time` | required: follow-up time column |
| `event` | event column (1 = event, 0 = censored); or give censor |
| `censor` | censoring column (1 = censored), e.g. CNSR in ADTTE |
| `group` | optional: column to split curves by (e.g. arm) |
| `order` | optional list of group levels |
| `ci` | draw 95% confidence bands (default true) |
| `risk_table` | numbers at risk under the plot (default true) |
| `time_unit` | label for the x axis unit, e.g. 'months' |
| `breaks` | optional list of times for the x ticks and risk table |
| `title / xlabel / ylabel` | optional labels |

### `line`

Line plot of a numeric column over an ordered x (time course, dose series), mean ± error per group.

| Parameter | Meaning |
|---|---|
| `x` | required: numeric or ordered x (e.g. timepoint_h, dose) |
| `y` | required: numeric column |
| `hue` | optional: one line per value of this column |
| `hue_order` | optional: list giving the order of hue groups (legend and colours) |
| `units` | optional: column identifying repeated subjects; draws one thin line per subject instead of error bands |
| `error` | sd / sem / ci95 (default sem) |
| `markers` | draw a marker at each point (default true) |
| `log_x / log_y` | log10 axes (default false) |
| `title / xlabel / ylabel` | optional labels |

### `ma`

MA plot of differential results: log2 fold change against mean abundance (log scale), significant features coloured, top hits labelled. Complements the volcano plot for RNA-seq and proteomics.

| Parameter | Meaning |
|---|---|
| `mean` | required: mean abundance column (e.g. baseMean, or mean of log intensities) |
| `fc` | required: log2 fold-change column |
| `p` | required: adjusted p column |
| `label` | optional: feature name column |
| `p_threshold` | default 0.05 |
| `log_x` | log x axis (default true when all means > 0) |
| `top_n` | label this many (default 10) |
| `title` | optional |

### `manhattan`

Manhattan plot of association results (GWAS, EWAS, QTL, burden tests): -log10 p along the genome, chromosomes in alternating colours, genome-wide (5e-8) and suggestive (1e-5) lines, top hits labelled.

| Parameter | Meaning |
|---|---|
| `chrom` | required: chromosome column (1-22, X, Y, MT; 'chr' prefix ok) |
| `pos` | required: base-pair position column |
| `p` | required: p-value column |
| `label` | optional: SNP/gene name column for labelling top hits |
| `top_n` | label this many independent top hits (default 10, one per 1 Mb window) |
| `genomewide` | significance line (default 5e-8) |
| `suggestive` | suggestive line (default 1e-5; null to hide) |
| `title` | optional |

### `oncoprint`

Oncoprint: genes x samples grid of alterations (mutation types, CNAs, fusions) with genes ordered by frequency, samples sorted to show mutual exclusivity, % altered per gene on the right and alterations per sample on top. Long input: one row per sample x gene x alteration (e.g. a MAF or VCF genotype table).

| Parameter | Meaning |
|---|---|
| `sample` | required: sample column (e.g. Tumor_Sample_Barcode) |
| `gene` | required: gene column (e.g. Hugo_Symbol) |
| `alteration` | optional: alteration type column (e.g. Variant_Classification); default 'altered' |
| `top_n` | genes to show (default 20, most frequently altered) |
| `all_samples` | optional: list of all sample ids, so unaltered samples are counted |
| `title` | optional |

### `ordination`

Ordination scatter (PCoA/NMDS/PCA scores, e.g. results.<name>_pcoa from the diversity analysis or results.<name> from pca): samples coloured by group with 95% confidence ellipses and group centroids, variance explained in the axis labels when given.

| Parameter | Meaning |
|---|---|
| `x` | required: first axis column (e.g. PCo1) |
| `y` | required: second axis column (e.g. PCo2) |
| `group` | optional: colour/ellipse group column |
| `label` | optional: point label column (sample) |
| `ellipses` | draw 95% ellipses per group (default true, groups with n >= 3) |
| `x_var / y_var` | optional fraction of variance explained, e.g. 0.31, added to axis labels |
| `title` | optional |

### `pca`

PCA of samples from long data (sample, feature, value), e.g. expression per sample and gene. Features are centred (and optionally scaled); points are coloured by a sample-level column.

| Parameter | Meaning |
|---|---|
| `sample` | required: column identifying samples (points) |
| `feature` | required: column identifying features (e.g. gene) |
| `value` | required: numeric column |
| `hue` | optional: sample-level column to colour by (e.g. treatment) |
| `hue_order` | optional: list giving the order of hue groups (legend and colours), e.g. ["untreated", "treated"] |
| `style` | optional: sample-level column for marker shape (e.g. batch) |
| `scale` | scale features to unit variance (default true) |
| `top_variable` | use only the N most variable features (default all) |
| `components` | which two PCs to plot, e.g. [1, 3] (default [1, 2]) |
| `label` | label points with sample ids (default false) |
| `title` | optional title |

### `pie`

Pie or donut chart of parts of a whole: taxa in a microbiome sample, cell types in a sample, variant classes, responders vs non-responders. Shows the top-N categories and pools the rest as 'Other'. With `facet`, draws one pie per group (body site, condition, patient) in a grid with shared colours. Use `value` for abundances; without it, rows are counted.

| Parameter | Meaning |
|---|---|
| `category` | required: slice column (taxon, cell type, class) |
| `value` | optional: abundance column (summed per slice; default: count rows) |
| `facet` | optional: one pie per level of this column |
| `top_n` | slices to show before pooling the rest as 'Other' (default 8) |
| `donut` | draw a ring instead of a full pie (default false) |
| `labels` | percent (default) / name / both / none: what to write on the slices |
| `min_label_pct` | don't label slices smaller than this percentage (default 3) |
| `ncols` | pies per row with facet (default up to 4) |
| `title` | optional |

### `pk_profile`

Concentration-time profiles: mean +/- SD per dose group (or one thin line per subject with `subject`), on a linear or log y axis. Concentrations of 0 / below quantification are left off the log axis.

| Parameter | Meaning |
|---|---|
| `time` | required: time column |
| `conc` | required: concentration column |
| `group` | optional: dose group / cohort column |
| `subject` | optional: subject column; draws individual profiles |
| `log_y` | log y axis (default true) |
| `show_mean` | with subject: also draw the group mean (default true) |
| `time_unit / conc_unit` | axis label units |
| `title` | optional |

### `plate_heatmap`

Plate heatmap: a 96/384/1536-well plate drawn as a grid coloured by a value, to spot edge effects, gradients, pipetting errors and outlier wells. Wells can be named 'B03' or given as row/column. One panel per plate with `plate`.

| Parameter | Meaning |
|---|---|
| `value` | required: numeric column |
| `well` | well id column like A01/B3 (or give row and col) |
| `row / col` | row letter and column number columns |
| `plate` | optional: one panel per plate |
| `annotate` | print values in wells (default true for 96-well) |
| `title` | optional |

### `qq`

QQ plot of p-values (observed vs expected -log10 p under the null) with a 95% band and the genomic inflation factor lambda. Checks whether a GWAS, DE or screen's p-values are inflated.

| Parameter | Meaning |
|---|---|
| `p` | required: p-value column |
| `group` | optional: one series per group |
| `title` | optional |

### `rank`

Rank plot: every feature's score sorted (e.g. CRISPR gene log fold change or MAGeCK score, protein abundance, DepMap effect), with the extreme hits and any named genes highlighted and labelled.

| Parameter | Meaning |
|---|---|
| `value` | required: score column |
| `label` | required: feature name column |
| `top_n` | label this many at each end (default 10) |
| `highlight` | optional list of feature names to always mark |
| `ascending` | rank from most negative (default true; depletion screens) |
| `title / ylabel` | optional |

### `roc`

ROC curve(s) for one or more biomarkers or models, AUC in the legend, diagonal reference, and the Youden-optimal point marked. One row per subject with a score and the true outcome.

| Parameter | Meaning |
|---|---|
| `score` | required: numeric score column |
| `outcome` | required: true class column (binary) |
| `positive` | value of outcome that counts as positive (default 1/True/yes or the second sorted level) |
| `marker` | optional: column naming the marker (long format, one curve per marker) |
| `title` | optional |

### `scatter`

Scatter plot of two numeric columns, optionally coloured by group, with optional linear fit and correlation.

| Parameter | Meaning |
|---|---|
| `x` | required: numeric column |
| `y` | required: numeric column |
| `hue` | optional: column to colour points by (a numeric column with many values gets a colour scale) |
| `hue_order` | optional: list giving the order of hue groups |
| `fit` | draw a linear fit (default false) |
| `corr` | pearson / spearman / none (default spearman) |
| `label` | optional: column with point labels (only labels up to 30 points) |
| `log_x / log_y` | log10 axes (default false) |
| `title / xlabel / ylabel` | optional labels |

### `standard_curve`

Standard curve (ELISA, MSD, BCA): standards as points with a 4PL (or linear) fit, and unknown samples overlaid at their back-calculated concentrations, coloured by whether they fall inside the standard range. Give rows with a known concentration (standards) and rows with a `calculated` concentration (unknowns, e.g. from the standard_curve analysis, UNION ALL'd in SQL).

| Parameter | Meaning |
|---|---|
| `concentration` | required: known concentration (standards; NULL for unknowns) |
| `signal` | required: signal column |
| `calculated` | optional: back-calculated concentration column for unknowns |
| `model` | 4pl (default) / linear |
| `log_x` | log x axis (default true for 4pl) |
| `unit` | concentration unit label |
| `title / xlabel / ylabel` | optional |

### `swimmer`

Swimmer plot: one horizontal bar per subject showing time on study/treatment, coloured by arm or cohort, with optional event markers (response, progression, death) and an arrow for subjects still ongoing.

| Parameter | Meaning |
|---|---|
| `id` | required: subject id column |
| `end` | required: time on treatment / follow-up column |
| `color_by` | optional: arm/cohort column |
| `ongoing` | optional: boolean column; true draws an arrow at the end of the bar |
| `event_time` | optional: time of an event per row (long format: several rows per subject allowed) |
| `event_type` | optional: label of the event (e.g. CR, PR, PD, Death) |
| `time_unit` | axis label unit |
| `title` | optional |

### `tree`

Phylogenetic / clustering tree (rectangular) from a Newick file read as a table (node_id, parent_id, name, branch_length), with tips optionally coloured by a metadata column joined in SQL.

| Parameter | Meaning |
|---|---|
| `node` | node id column (default node_id) |
| `parent` | parent id column (default parent_id) |
| `length` | branch length column (default branch_length; missing = 1) |
| `name` | tip label column (default name) |
| `color` | optional: column to colour tip labels/points by |
| `title` | optional |

### `volcano`

Volcano plot of differential-expression results: log2 fold change vs -log10 p, significant hits coloured and the top hits labelled.

| Parameter | Meaning |
|---|---|
| `fc` | required: log2 fold-change column |
| `p` | required: p-value column (use the adjusted p / FDR column if there is one) |
| `label` | optional: column with feature names (e.g. gene) |
| `fc_threshold` | absolute log2FC cut-off (default 1) |
| `p_threshold` | p cut-off (default 0.05) |
| `top_n` | label this many most significant hits (default 10) |
| `highlight` | optional: list of feature names to always label |
| `title / xlabel / ylabel` | optional labels |

### `waterfall`

Waterfall plot: one bar per subject sorted from largest increase to largest decrease (e.g. best % change in tumour size), coloured by a group or response category, with optional reference lines (e.g. +20% / -30% RECIST). Also works for ranked CRISPR/gene scores when there are few enough items.

| Parameter | Meaning |
|---|---|
| `value` | required: numeric column (e.g. best_pct_change) |
| `id` | optional: subject id column (for the summary) |
| `color_by` | optional: column for bar colours (e.g. arm or best overall response) |
| `lines` | reference lines (default [20, -30] if the value looks like % change, else none) |
| `order` | optional list of colour levels |
| `title / ylabel` | optional |

## Playbooks

| Playbook | When it applies |
|---|---|
| `biomarkers` | Translational biomarker and diagnostic analyses: ROC/AUC and cut-offs, association of a marker with response or survival, correlation between assays, method agreement (Bland-Altman), panels with many markers. |
| `bulk-rna-seq` | Bulk RNA-seq and other count-matrix transcriptomics: normalising counts, differential expression, PCA, heatmaps, volcano/MA plots and pathway enrichment. Use when the data are gene x sample read counts, TPMs, or DESeq2/edgeR/limma results. |
| `cheminformatics` | Compound and SAR data (SDF/SMILES files, assay exports from Benchling, CDD Vault, Dotmatics): potency by series, property distributions, chemical space, matched pairs. |
| `clinical-trials` | Clinical trial and clinical study data (CDISC SDTM/ADaM .xpt or .sas7bdat, EDC/REDCap exports): demographics tables, efficacy endpoints, Kaplan-Meier, Cox, response rates, adverse events, subgroup forest plots, waterfall and swimmer plots. |
| `copy-number` | Copy-number alterations (CNV/CNA) from segment files (.seg, CNVkit .cns, ASCAT, GISTIC input) or binned log2 ratios (.cnr): calling gains/losses/amplifications, per-gene copy number, genome-wide frequency plots. |
| `crispr-screen` | Pooled CRISPR / RNAi / ORF screens (MAGeCK, BAGEL2 outputs or raw guide counts): hit calling, rank plots, screen QC. |
| `epigenomics` | ChIP-seq, ATAC-seq, CUT&RUN and DNA methylation: peaks from BED/narrowPeak, differential binding/accessibility, methylation beta values, peak annotation summaries. |
| `flow-cytometry` | Flow, spectral and mass cytometry (.fcs files or FlowJo exports): population frequencies, MFI comparisons, 2-D density plots with gates, marker distributions. |
| `general-statistics` | Choosing and reporting statistical tests for any lab or clinical data: which test for which design, paired vs independent, multiple testing, effect sizes, sample size. Read before any 'is it significant?' question. |
| `gwas` | GWAS, QTL and association summary statistics: Manhattan and QQ plots, genomic inflation, lead loci, regional lookups. |
| `imaging-hcs` | High-content screening, microscopy and digital pathology measurement tables (CellProfiler, Harmony/Columbus, QuPath): per-well aggregation, plate effects, Z', hit calling, morphology profiles. |
| `metabolomics` | Metabolomics and lipidomics feature tables (MS-DIAL, XCMS, Compound Discoverer, MetaboAnalyst exports): QC drift, normalisation, univariate tests with FDR, PCA, heatmaps. |
| `microbiome` | Microbiome and metagenomics (16S/ITS amplicon, shotgun): taxa tables from BIOM, QIIME 2, Kraken2/Bracken, MetaPhlAn; alpha/beta diversity, PERMANOVA, composition bars, differential abundance. |
| `pharmacology` | Dose-response and pharmacology: IC50/EC50 fitting, comparing potency between compounds, enzyme kinetics (Michaelis-Menten), growth curves, synergy. |
| `pk-pd` | Pharmacokinetics and pharmacodynamics: concentration-time profiles, non-compartmental analysis (Cmax, AUC, half-life, clearance), dose proportionality, exposure-response. |
| `plate-assays` | Plate-reader assays (ELISA, MSD, AlphaLISA, luminescence, absorbance, BCA, viability): plate layouts, standard curves and back-calculation, Z', normalisation to controls, plate heatmaps. |
| `proteomics` | Mass-spec proteomics (MaxQuant, DIA-NN, Spectronaut, FragPipe) and affinity panels (Olink NPX, SomaScan): normalisation, missing values, differential abundance, volcano, PCA, CVs. |
| `qpcr` | RT-qPCR relative quantification: Ct values, reference genes, delta-delta-Ct fold changes, efficiency correction, statistics on delta-Ct. |
| `sequencing-qc` | Sequencing run and library QC: MultiQC/FastQC metrics, read counts, GC, duplication, mapping rates, FASTA/FASTQ summaries, assembly statistics. |
| `single-cell` | Single-cell and single-nucleus RNA-seq and spatial transcriptomics from .h5ad, 10x .h5 or .mtx: cell-type composition, UMAP/spatial plots, marker dot plots, pseudobulk differential expression. |
| `structural-biology` | Protein structures and biophysics: PDB/mmCIF/AlphaFold models (per-residue B-factor or pLDDT), mutations mapped to residues, thermal shift and binding curves. |
| `variants` | DNA-seq variant data (germline or somatic, WGS/WES/panels) from VCF or MAF: mutation frequencies, oncoprints, VAF distributions, tumour mutational burden, co-occurrence and annotation lookups. |
