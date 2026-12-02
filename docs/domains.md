# Domain map: what bio-harness needs to cover

bio-harness is for anyone in biology who has data and a question, not just RNA-seq users: a
translational scientist with a biomarker spreadsheet, a clinical statistician with SAS datasets,
a bench scientist with plate-reader exports, a director who wants a figure for Monday, and a
computational biologist who wants the boring 80% done for them. Therapeutic area and industry
versus academia don't matter.

This page maps each domain to the questions people ask, the analyses and plots that answer
them, the files the data arrives in, and the established tools and MCP servers we wrap or point
to instead of rebuilding. The last column of each section says what bio-harness does today.

**How to read the "bio-harness" lines**

- **Built in**: works out of the box (a reader, a stats tool, a plot template or a playbook).
- **Via SQL + templates**: no dedicated tool, but the generic pieces (DuckDB SQL, box/bar/line/
  scatter/heatmap templates, compare_groups) answer it well.
- **Upstream**: the heavy lifting (alignment, variant calling, peak calling, search engines,
  spectral deconvolution, image segmentation) happens in established pipelines first. bio-harness
  reads their *outputs*. We don't rerun a 40-hour pipeline from a chat box.
- **Pair with**: an existing MCP server that complements bio-harness (public databases, literature).

## Design principles that come out of the survey

1. **Most bio data reaching a non-coder is already a table.** Count matrices, variant tables,
   protein intensities, OTU tables, plate reads, CDISC datasets, flow event tables. A broad set of
   *readers* that turn domain files into tables gets us most of the way.
2. **The same ~15 statistical procedures recur in every domain.** Group comparisons, correlation,
   regression, survival, dose-response, ROC, per-feature differential testing with FDR,
   enrichment, diversity/ordination. One stats server covers them all, with the domain only
   changing defaults (counts vs intensities vs Ct values).
3. **The same ~25 plot types recur.** A domain-specific plot (Manhattan, Kaplan-Meier, oncoprint,
   PCoA, standard curve) is a template; anything else falls back to sandboxed custom code.
4. **Domain knowledge lives in playbooks.** Short markdown guides (one per domain) tell the
   assistant which test fits which question, what the usual QC is, and what not to do (e.g. never
   t-test raw counts; never compare microbiome relative abundances without a compositional
   caveat). They ship as Agent Skills for Claude Code / opencode and through an MCP tool for every
   other client.
5. **Upstream pipelines and public databases are someone else's job.** We read nf-core / Galaxy /
   Cell Ranger / MaxQuant outputs and point to existing MCP servers for PubMed, ChEMBL, UniProt,
   Ensembl, ClinicalTrials.gov and friends.

---

## 1. Genomics and sequencing

### 1.1 Bulk RNA-seq / transcriptomics (the current demo)
- **Questions**: Is gene X up with treatment? Which genes change? Which pathways? Do samples
  cluster by condition or by batch?
- **Analyses**: library-size normalisation (CPM/TPM, DESeq2 median-of-ratios), differential
  expression (DESeq2, edgeR, limma-voom), PCA, sample correlation, over-representation and GSEA.
- **Plots**: volcano, MA, PCA, heatmap of top genes, boxplot of one gene, enrichment dot/bar.
- **Files**: count matrix (TSV/CSV, featureCounts `.txt`, Salmon `quant.sf`, RSEM), sample sheet,
  DE result tables, `.gmt` gene sets.
- **Tools**: nf-core/rnaseq, DESeq2, edgeR, limma, pydeseq2, GSEApy, clusterProfiler.
- **Pair with**: gget-mcp, Ensembl / BioThings MCP (gene symbols), Reactome / KEGG / GO MCP.
- **bio-harness**: Built in. `differential_features` (pydeseq2 for counts), `enrichment`,
  `pca` stats tool; volcano, MA, PCA, heatmap, enrichment dot-plot templates; `rna-seq` playbook.

### 1.2 Single-cell and single-nucleus RNA-seq
- **Questions**: What cell types are there? Which genes mark cluster 3? How do proportions shift
  between conditions? Is gene X expressed in T cells?
- **Analyses**: QC (genes/cell, counts, % mito), normalisation, HVGs, PCA/UMAP, clustering,
  marker genes, annotation, pseudobulk DE, composition analysis (scCODA, propeller).
- **Plots**: UMAP/t-SNE coloured by cluster or gene, dot plot of markers, violin per cluster,
  stacked bar of cell-type proportions, QC violins.
- **Files**: `.h5ad` (AnnData), 10x `filtered_feature_bc_matrix.h5` / `matrix.mtx`, Seurat `.rds`,
  `.loom`, cell metadata CSVs.
- **Tools**: Cell Ranger, scanpy, Seurat, scvi-tools, CellTypist, decoupler.
- **Pair with**: scMCP (scanpy operations), 10x Genomics Cloud connector, CELLxGENE via gget.
- **bio-harness**: Built in for exploring processed data: `.h5ad` reader (obs with embeddings,
  var, expression of genes on demand as a long table), embedding and dot-plot templates,
  composition bar, pseudobulk via SQL + `differential_features`; `single-cell` playbook.
  Upstream: clustering from raw matrices (scanpy / scMCP).

### 1.3 Spatial transcriptomics (Visium, Xenium, MERFISH, CosMx)
- **Questions**: Where is gene X expressed? Which regions differ? Which cell types neighbour?
- **Analyses**: spatial clustering, spatially variable genes (Moran's I), deconvolution,
  neighbourhood enrichment.
- **Plots**: spot/cell scatter in tissue coordinates coloured by gene or cluster.
- **Files**: `.h5ad` with `obsm['spatial']`, Space Ranger outputs, Xenium `cells.parquet`.
- **Tools**: Squidpy, Giotto, Space Ranger, cell2location.
- **bio-harness**: Built in for display: spatial coordinates come through the `.h5ad` reader as
  columns, `embedding` template draws them (equal aspect). Upstream: segmentation, deconvolution.

### 1.4 DNA variant analysis: germline and somatic (WGS/WES/panels)
- **Questions**: Which samples carry a mutation in TP53? What's the mutational burden by arm?
  Which variants are pathogenic? Allele frequencies per sample?
- **Analyses**: variant filtering, annotation (VEP, SnpEff, ClinVar), TMB, mutation frequency per
  gene, co-occurrence / mutual exclusivity, mutational signatures, VAF distributions, CNV segments.
- **Plots**: oncoprint (sample x gene mutation matrix), lollipop along a protein, mutation
  frequency bar, VAF histogram, TMB boxplot, CNV segment plot, signature bars.
- **Files**: VCF/BCF (`.vcf`, `.vcf.gz`), MAF (`.maf`), annotated TSV exports, SEG files, BED.
- **Tools**: nf-core/sarek, GATK, DeepVariant, bcftools, VEP, maftools, SigProfiler.
- **Pair with**: BioMCP (variants, ClinVar), BioThings/MyVariant MCP, OncoKB.
- **bio-harness**: Built in: VCF reader (variants + long genotype table with GT/DP/AD/VAF), MAF
  reader, BED readers; oncoprint, mutation-frequency bar via `bar`, VAF histogram via
  `histogram` (no lollipop plot yet: use custom code); `contingency` for co-occurrence (Fisher); `variants` playbook. Upstream: calling.

### 1.5 GWAS, QTL and population genetics
- **Questions**: Which loci are associated? Is the test inflated? What's the lead SNP at 6p21?
- **Analyses**: association (PLINK, REGENIE, SAIGE), genomic inflation (lambda GC), clumping,
  fine-mapping, heritability, PCA of genotypes, Fst, LD.
- **Plots**: Manhattan, QQ, regional association, PCA of ancestry.
- **Files**: summary statistics TSV (`.assoc`, `.glm.*`, `.regenie`, GWAS Catalog format),
  PLINK `.bed/.bim/.fam`, VCF.
- **Tools**: PLINK 2, REGENIE, LDSC, LocusZoom, qmplot.
- **bio-harness**: Built in: Manhattan and QQ templates (with lambda GC), sumstats read as TSV;
  `gwas` playbook. Upstream: running the association.

### 1.6 Epigenomics: ChIP-seq, ATAC-seq, CUT&RUN, methylation
- **Questions**: Where are the peaks? Which peaks differ between conditions? Is the promoter of X
  methylated? Which motifs are enriched?
- **Analyses**: peak calling (MACS2), differential binding (DiffBind, DESeq2 on peak counts),
  annotation to nearest gene, motif enrichment (HOMER), differential methylation (DSS, methylKit,
  limma on M-values), FRiP and other QC.
- **Plots**: peak-width/score distributions, peak annotation bar, volcano of differential peaks,
  profile/heatmap around TSS (deepTools), methylation beta boxplots and heatmaps.
- **Files**: BED, narrowPeak/broadPeak, bigWig, bedGraph, Bismark coverage, IDAT/beta matrices.
- **Tools**: nf-core/chipseq, nf-core/atacseq, nf-core/methylseq, MACS2, deepTools, HOMER,
  minfi, sesame.
- **bio-harness**: Built in: BED/narrowPeak/broadPeak/bedGraph readers, peak counts and
  beta-value matrices through `differential_features`; `epigenomics` playbook. Upstream:
  alignment, calling, bigWig profiles.

### 1.7 CRISPR and functional genomic screens
- **Questions**: Which genes are depleted? Are the hits essential everywhere? Is the screen good?
- **Analyses**: guide count normalisation, gene-level scoring (MAGeCK RRA/MLE, BAGEL2,
  CRISPRcleanR), log-fold changes, Gini index and guide representation QC.
- **Plots**: rank plot (gene LFC vs rank, hits labelled), volcano, guide-level dot plots,
  count distribution / Gini QC.
- **Files**: MAGeCK `count.txt`, `gene_summary.txt`, `sgrna_summary.txt` (all TSV).
- **Tools**: MAGeCK, nf-core/crisprseq, BAGEL2, DepMap.
- **bio-harness**: Built in: MAGeCK outputs read as tables, `rank` and volcano templates,
  `crispr-screen` playbook. Upstream: counting guides from FASTQ.

### 1.8 Metagenomics and microbiome (16S/ITS amplicon, shotgun)
- **Questions**: Which taxa differ between groups? Is diversity lower in patients? Do samples
  separate by diet? Which pathways are enriched?
- **Analyses**: rarefaction, alpha diversity (observed, Shannon, Simpson, Chao1), beta diversity
  (Bray-Curtis, Jaccard, UniFrac), PERMANOVA, PCoA/NMDS, differential abundance (ANCOM-BC,
  ALDEx2, MaAsLin2, DESeq2 with caveats), CLR transform.
- **Plots**: stacked relative-abundance bars, alpha-diversity boxplots, PCoA with ellipses,
  heatmap of top taxa, differential-abundance bars.
- **Files**: BIOM (`.biom`, JSON or HDF5), QIIME 2 exports (`feature-table.tsv`, `taxonomy.tsv`),
  Kraken2 reports, Bracken, MetaPhlAn profiles, HUMAnN tables, phyloseq CSV exports.
- **Tools**: QIIME 2, DADA2, Kraken2/Bracken, MetaPhlAn, HUMAnN, nf-core/ampliseq and /mag,
  phyloseq, vegan, scikit-bio.
- **bio-harness**: Built in: BIOM, Kraken2 report and MetaPhlAn readers, `diversity` stats tool
  (alpha, Bray-Curtis/Jaccard, PERMANOVA, PCoA), `composition` and `ordination` templates,
  `differential_features` with CLR; `microbiome` playbook. Upstream: denoising, classification.

### 1.9 Sequencing QC and run metrics
- **Questions**: Did the run work? Which samples failed? Read depth per sample?
- **Analyses**: per-sample read counts, duplication, Q30, insert size, mapping rate.
- **Plots**: bar/box of QC metrics per sample, QC heatmap.
- **Files**: MultiQC `multiqc_data/*.txt` and `multiqc_data.json`, FastQC zips, `.fasta/.fastq`.
- **Tools**: FastQC, MultiQC, SeqKit.
- **Pair with**: bio-mcp-seqkit.
- **bio-harness**: Built in: MultiQC general-stats TSVs read as tables, FASTA/FASTQ readers
  (id, length, GC, mean quality; capped for huge files); `sequencing-qc` playbook.

### 1.10 Long-read, assembly, phylogenetics and comparative genomics
- **Questions**: How good is my assembly? How are these isolates related? Which genes are core?
- **Analyses**: N50/BUSCO, ANI, pangenome (Panaroo/Roary), phylogenetic inference (IQ-TREE,
  RAxML), tree annotation.
- **Plots**: assembly stats bars, phylogenetic tree with metadata strips, gene presence/absence
  heatmap.
- **Files**: FASTA, GFF3, Newick (`.nwk`, `.tree`), Roary/Panaroo `gene_presence_absence.csv`.
- **Tools**: Flye, Hifiasm, QUAST, BUSCO, IQ-TREE, ete3, ggtree.
- **bio-harness**: Built in: FASTA/GFF readers, Newick reader (nodes/edges table) and `tree`
  template; presence/absence heatmaps via `heatmap`. Upstream: assembly and tree building.

## 2. Proteomics, metabolomics and other mass spectrometry

### 2.1 Proteomics (DDA/DIA label-free, TMT, Olink, SomaScan)
- **Questions**: Which proteins change? Is my target detected? How many missing values? Do
  replicates agree?
- **Analyses**: log2 transform, normalisation (median, quantile), missing-value handling and
  imputation, differential abundance (limma, MSstats, t-test with FDR), PCA, CV per group,
  enrichment. Olink NPX / SomaScan RFU are already log-scaled panels.
- **Plots**: volcano, intensity boxplots per sample, missingness heatmap, PCA, CV distributions,
  protein-level boxplots, enrichment.
- **Files**: MaxQuant `proteinGroups.txt`, DIA-NN `report.pg_matrix.tsv` / `report.tsv`,
  Spectronaut exports, FragPipe `combined_protein.tsv`, mzTab, Olink NPX CSV/XLSX, SomaScan ADAT.
- **Tools**: MaxQuant, DIA-NN, FragPipe, Spectronaut, MSstats, limma, OlinkAnalyze.
- **Pair with**: UniProt, STRING, Human Protein Atlas MCPs.
- **bio-harness**: Built in: all the tabular exports read as TSV; Excel reader for vendor
  exports; `differential_features` (Welch t / moderated-variance t with BH, optional log2 and
  median normalisation, minimum-valid-values filter), volcano, PCA, CV and missingness via
  templates; `proteomics` playbook. Upstream: spectral search and quantification.

### 2.2 Metabolomics and lipidomics
- **Questions**: Which metabolites differ? Do QC samples drift? Which pathways?
- **Analyses**: normalisation (TIC, PQN), log/Pareto scaling, QC-RSD filtering, univariate tests
  with FDR, PCA, PLS-DA, pathway enrichment.
- **Plots**: PCA, volcano, heatmap, QC drift over injection order, box per metabolite.
- **Files**: feature tables (CSV/TSV/XLSX) from MS-DIAL, XCMS, Compound Discoverer, MetaboAnalyst.
- **Tools**: XCMS, MS-DIAL, MetaboAnalyst, mixOmics.
- **bio-harness**: Built in: same path as proteomics (`differential_features`, PCA,
  templates), QC drift via `line`; `metabolomics` playbook.

### 2.3 Structural biology and protein biophysics
- **Questions**: Where are the mutations on the structure? What's the pLDDT? Binding affinity?
- **Analyses**: per-residue confidence, contact maps, SPR/BLI kinetic fits, thermal shift (Tm).
- **Plots**: per-residue line plots, contact maps (heatmap), sensorgrams, melt curves.
- **Files**: PDB/mmCIF, AlphaFold JSON, instrument CSV exports.
- **Tools**: PyMOL, ChimeraX, Biopython, AlphaFold DB.
- **Pair with**: PDB, AlphaFold, UniProt MCPs.
- **bio-harness**: Built in: PDB/mmCIF reader (atoms/residues table: chain, residue, B-factor or
  pLDDT), per-residue plots via `line`, melt curves via `dose_response`/`line`. 3D rendering
  stays in PyMOL/ChimeraX.

## 3. Cytometry and imaging

### 3.1 Flow and mass cytometry (FACS, spectral, CyTOF)
- **Questions**: What % of live cells are CD8+? Does treatment change the MFI? Which populations
  expand?
- **Analyses**: compensation, transform (arcsinh/logicle), gating (often already done in FlowJo),
  population frequencies, MFI comparisons, clustering (FlowSOM), UMAP.
- **Plots**: 2-D density/hexbin of two markers, histograms overlay, frequency boxplots,
  marker heatmap per cluster.
- **Files**: `.fcs` (FCS 2.0/3.x), FlowJo population-statistics CSV/XLSX exports.
- **Tools**: FlowJo, FlowKit, CytoExploreR, FlowSOM, cytofkit, OMIQ.
- **bio-harness**: Built in: FCS reader (events with channel names and marker labels; optional
  arcsinh; subsampled for large files, with the fraction recorded), `density2d` and `histogram`
  templates, group comparisons on FlowJo exports; `flow-cytometry` playbook. Upstream: gating
  (FlowJo/FlowKit).

### 3.2 Microscopy, high-content screening and digital pathology
- **Questions**: Does the compound change nuclear size? Which wells are hits? What's the Z'?
- **Analyses**: per-cell features from CellProfiler, per-well aggregation, plate normalisation,
  Z-prime, hit calling, dose-response.
- **Plots**: plate heatmaps, feature boxplots, dose-response, PCA of morphological profiles.
- **Files**: CellProfiler CSV/SQLite exports, Harmony/Columbus exports, QuPath measurement TSVs.
  Raw images (TIFF, OME-TIFF, CZI, ND2, SVS) are out of scope for SQL.
- **Tools**: CellProfiler, QuPath, Fiji/ImageJ, napari, pycytominer.
- **Pair with**: Owkin pathology MCP.
- **bio-harness**: Built in: tables and SQLite read directly, `plate_heatmap`, `zprime` via
  `plate_qc`, `dose_response`; `imaging-hcs` playbook. Upstream: segmentation.

## 4. Lab assays (the bench scientist's daily data)

### 4.1 Plate-reader assays: ELISA, MSD, AlphaLISA, luminescence, absorbance, viability
- **Questions**: What's the concentration of my unknowns? Is the standard curve good? Did the
  drug reduce viability? Which wells are outliers?
- **Analyses**: blank subtraction, standard curve fit (linear, 4PL/5PL), back-calculation of
  unknowns with %CV and in-range flags, LOD/LLOQ, normalisation to controls, Z-prime.
- **Plots**: standard curve with unknowns overlaid, plate heatmap, bar/box of concentrations.
- **Files**: plate-shaped CSV/XLSX grids (A-H x 1-12 or 384), instrument exports (SoftMax Pro,
  Gen5, MSD Discovery Workbench, EnVision), plate maps.
- **Tools**: GraphPad Prism, SoftMax Pro, drc (R), Allotrope ASM converters.
- **bio-harness**: Built in: `plate` reader option (8x12 or 16x24 grids to well-level long
  tables, joinable to plate maps), `standard_curve` stats tool (linear/4PL/5PL, unknowns,
  in-range flags), `plate_qc` (Z', S/B, CV), `plate_heatmap` and `standard_curve` templates;
  `plate-assays` playbook.

### 4.2 qPCR / RT-qPCR / ddPCR
- **Questions**: What's the fold change of gene X versus control, normalised to GAPDH? Is it
  significant?
- **Analyses**: replicate Ct averaging and outlier flags, delta-Ct, delta-delta-Ct (Livak),
  efficiency-corrected (Pfaffl), standard curves for absolute quantity, ddPCR copies/uL.
- **Plots**: fold-change bar with error bars and points, delta-Ct boxplots.
- **Files**: QuantStudio / Bio-Rad CFX / LightCycler exports (CSV/XLSX), ddPCR CSV.
- **Tools**: qbase+, pcr (R), Design & Analysis software.
- **bio-harness**: Built in: `qpcr_ddct` stats tool (per-sample delta-Ct, group fold change with
  CIs, test on delta-Ct), bar template; `qpcr` playbook.

### 4.3 Dose-response and pharmacology (IC50/EC50, enzyme kinetics, binding)
- **Questions**: What's the IC50? Is compound A more potent than B? Km and Vmax?
- **Analyses**: 4-parameter logistic (Hill) fit, IC50/EC50 with CI, curve comparison (extra
  sum-of-squares F test), Michaelis-Menten, Schild, synergy scores (Bliss, Loewe, ZIP).
- **Plots**: dose-response curves with points and fitted lines (log x), potency forest plot,
  synergy heatmap.
- **Files**: CSV/XLSX, plate-reader outputs.
- **Tools**: GraphPad Prism, drc, SynergyFinder.
- **Pair with**: ChEMBL / PubChem MCPs for compound context.
- **bio-harness**: Built in: `dose_response` stats tool (4PL per group, IC50/EC50 with CI, Hill,
  top/bottom, R²) and template, Michaelis-Menten via `dose_response` model `mm`, synergy via the
  playbook and custom code; `pharmacology` playbook.

### 4.4 Western blot, gel and densitometry; cell counting; growth curves
- **Questions**: Is band intensity lower after knockdown? Doubling time?
- **Analyses**: normalise to loading control, compare groups; exponential growth fit.
- **Files**: Image Lab / ImageJ densitometry CSVs, cell counter exports, plate reader kinetics.
- **bio-harness**: Via SQL + templates (`compare_groups`, `bar`, `line`); growth-rate fits via
  `dose_response` model `exp`.

## 5. Clinical, translational and epidemiological data

### 5.1 Clinical trial statistics (efficacy and safety)
- **Questions**: Is time to progression longer on drug? What's the hazard ratio adjusted for
  stage? Response rate by arm? Which AEs are more frequent? Is the effect consistent across
  subgroups?
- **Analyses**: Kaplan-Meier, log-rank, Cox PH (with assumption check), RMST; logistic regression
  and odds ratios; response rates with exact CIs; MMRM / mixed models for repeated measures;
  ANCOVA on change from baseline; AE incidence tables; subgroup analyses; sample size and power.
- **Plots**: Kaplan-Meier with numbers at risk, forest plot (subgroups or covariates), waterfall
  of best % change, swimmer plot, spider plot, AE bar/dot plots, mean change over visits.
- **Files**: CDISC SDTM/ADaM as SAS transport (`.xpt`) or `.sas7bdat`, SPSS `.sav`, Stata `.dta`,
  REDCap / EDC CSV exports, Excel listings.
- **Tools**: SAS, R (survival, survminer, admiral, gtsummary, mmrm), lifelines, statsmodels.
- **Pair with**: ClinicalTrials.gov MCP (design and endpoints of comparable trials).
- **bio-harness**: Built in: `.xpt`, `.sas7bdat`, `.sav`, `.dta` readers (SAS labels go into the
  data dictionary), `survival` stats tool (KM medians with CI, log-rank, Cox HR with CI and
  proportional-hazards check), `regression` (OLS, logistic, Poisson, mixed models), `power`,
  `contingency`; Kaplan-Meier, forest, waterfall and swimmer templates (spider plots via `line`
  with one line per subject);
  `clinical-trials` playbook. Note: exploratory only, not validated for regulatory submission.

### 5.2 Biomarkers and diagnostics
- **Questions**: Does the biomarker separate responders? What cut-off? Is it prognostic after
  adjusting for age? Do two assays agree?
- **Analyses**: ROC/AUC with CI, Youden cut-off, sensitivity/specificity/PPV/NPV, logistic
  models, Bland-Altman agreement, correlation (Pearson/Spearman), Cox for prognostic markers,
  multiple testing across panels.
- **Plots**: ROC curve, Bland-Altman, scatter with fit, boxplot by response, correlation heatmap.
- **bio-harness**: Built in: `roc` and `agreement` stats tools, `correlation` (pairwise or
  matrix with FDR), ROC and Bland-Altman templates; `biomarkers` playbook.

### 5.3 Pharmacokinetics and pharmacodynamics (PK/PD)
- **Questions**: What's Cmax and AUC by dose? Is exposure dose-proportional? Half-life?
- **Analyses**: non-compartmental analysis (Cmax, Tmax, AUClast, AUCinf, t½, CL/F, Vz/F),
  dose proportionality (power model), exposure-response; compartmental modelling and population
  PK are upstream (NONMEM, Monolix, nlmixr2).
- **Plots**: concentration-time (linear and log) per subject and mean ± SD by dose, AUC vs dose.
- **Files**: CSV/XLSX, ADaM ADPC/ADPP (`.xpt`), Phoenix WinNonlin exports.
- **Tools**: Phoenix WinNonlin, PKNCA (R), NonCompart, NONMEM.
- **bio-harness**: Built in: `pk_nca` stats tool (per subject, with lambda-z regression points
  recorded), `pk_profile` template; `pk-pd` playbook. Upstream: population PK.

### 5.4 Real-world data, epidemiology and registries
- **Questions**: Incidence by year? Risk factors for outcome? Matched comparison?
- **Analyses**: rates and incidence, logistic/Poisson/Cox regression, propensity scores,
  standardisation.
- **Files**: OMOP CDM databases (Postgres), CSV extracts, FHIR exports.
- **Pair with**: FHIR MCP servers (EHR access) where the organisation allows it.
- **bio-harness**: Via SQL (OMOP is Postgres) + `regression`, `survival`, `contingency`;
  masked columns for identifiers.

## 6. Chemistry and drug discovery
- **Questions**: Which scaffolds are most potent? SAR around R1? Property distributions?
- **Analyses**: physchem properties (MW, cLogP, TPSA, HBD/HBA, Lipinski), fingerprints and
  similarity, clustering, matched molecular pairs, activity cliffs, potency summaries.
- **Plots**: property scatter coloured by potency, potency distributions per series, chemical
  space PCA/UMAP, compound grids (structures).
- **Files**: SDF/MOL, SMILES CSV, assay result exports from Benchling / CDD Vault / Dotmatics.
- **Tools**: RDKit, DataWarrior, KNIME.
- **Pair with**: ChEMBL, PubChem, SureChEMBL MCPs.
- **bio-harness**: Built in: SDF reader (properties as columns; SMILES kept), descriptor
  computation when RDKit is installed (`bioharness[chem]`), then the generic stats/plots;
  `cheminformatics` playbook. Structure drawing needs RDKit.

## 7. Cross-cutting: lab systems, metadata, public data
- **ELN/LIMS**: Benchling (warehouse and hosted MCP), eLabFTW, RSpace, SciNote, Labguru, Revvity Signals
  Notebook, CDD Vault, LabArchives and openBIS: see [benchling.md](benchling.md) and [eln.md](eln.md).
- **Spreadsheets**: Excel is the lingua franca. Every sheet becomes a table; merged headers and
  plate grids are handled by reader options.
- **Instrument data standards**: Allotrope Simple Model JSON (read as JSON).
- **Public data**: GEO, SRA, CELLxGENE, TCGA/GDC, DepMap, UK Biobank summary stats. Pair with
  gget-mcp, BioMCP, NCBI Datasets / Ensembl / GEO MCP servers.
- **Literature**: PubMed, bioRxiv, Europe PMC MCP servers (BioMCP covers several).

---

## Coverage matrix (statistics)

| Stats tool | What it does | Domains that use it |
|---|---|---|
| `compare_groups` | t / Welch / paired t, Mann-Whitney, Wilcoxon, one-way and Welch ANOVA, Kruskal-Wallis, with normality and variance checks, effect sizes and Holm-adjusted pairwise post-hoc | everything |
| `correlation` | Pearson / Spearman / Kendall, one pair or a matrix with FDR | biomarkers, omics QC, clinical |
| `contingency` | chi-square / Fisher exact, odds ratio and risk difference with CI | clinical, variants (co-occurrence), AE tables |
| `regression` | OLS, logistic, Poisson, negative binomial, linear mixed models from a formula; coefficient table with CI | clinical, epidemiology, any adjusted analysis |
| `survival` | Kaplan-Meier with medians, log-rank, Cox PH with HR/CI and PH test | clinical, translational, preclinical survival |
| `dose_response` | 4PL / 3PL fits per group with IC50/EC50 and CI, Michaelis-Menten | pharmacology, viability, enzyme kinetics |
| `standard_curve` | linear / 4PL / 5PL standard curve and back-calculated unknowns | ELISA, MSD, BCA, qPCR absolute |
| `plate_qc` | Z', S/B, S/N, CV per plate | HTS, HCS, plate assays |
| `qpcr_ddct` | delta-Ct / delta-delta-Ct fold change with CI | qPCR |
| `roc` | ROC/AUC with CI, Youden cut-off, sensitivity/specificity | biomarkers, diagnostics |
| `agreement` | Bland-Altman bias and limits of agreement, Lin's CCC | assay comparison, method transfer |
| `differential_features` | per-feature differential testing with BH FDR: DESeq2 (counts), Welch/moderated t (intensities, Ct, NPX, betas), Wilcoxon; optional log2/median/CLR transforms and missingness filters | RNA-seq, proteomics, metabolomics, microbiome, methylation, peaks, CRISPR |
| `enrichment` | over-representation (hypergeometric + BH) against gene sets in the data or a `.gmt` file | omics |
| `diversity` | alpha (observed, Shannon, Simpson, Chao1), beta (Bray-Curtis, Jaccard), PERMANOVA, PCoA | microbiome, ecology, TCR repertoires |
| `pca` | PCA with scaling options, explained variance, loadings | omics QC, any multivariate data |
| `pk_nca` | non-compartmental PK parameters per subject | PK/PD |
| `power` | sample size / power for t-tests, proportions, ANOVA, correlation | study design, clinical |
| `adjust_pvalues` | Bonferroni, Holm, BH, BY | anything with many tests |

Every stats call is saved like a figure: a run folder with the query, data snapshot, a
self-contained `script.py` that recomputes the result, and the result table. The result is
queryable straight away as `results.<name>`, so "now make a volcano of that" just works.

## Coverage matrix (plot templates)

General: boxplot/violin, bar, line, scatter, histogram/density, heatmap, PCA.
Omics: volcano, MA, embedding (UMAP/t-SNE/spatial), dot plot (markers), enrichment dot-plot,
rank (CRISPR/gene rank), composition (stacked bars), ordination (PCoA with ellipses).
Genetics: Manhattan, QQ, oncoprint, tree.
Clinical: Kaplan-Meier with risk table, forest, waterfall, swimmer, ROC, Bland-Altman,
PK profile.
Lab assays: dose-response, standard curve, plate heatmap, density2d (flow).

## Existing MCP servers worth pairing with

bio-harness covers *your* data. These cover the world's data; add them to the same client.

| Area | Servers |
|---|---|
| Multi-source biomedical | [BioMCP](https://github.com/genomoncology/biomcp) (PubMed, trials, variants), [gget-mcp](https://github.com/longevity-genie/gget-mcp) (Ensembl, BLAST, AlphaFold, CELLxGENE, COSMIC), [BioContextAI](https://github.com/biocontext) |
| Literature | PubMed, bioRxiv/medRxiv, Consensus, Wiley (Anthropic life-sciences connectors); [pubmed-mcp-server](https://github.com/cyanheads/pubmed-mcp-server) |
| Chemistry / drugs | [ChEMBL](https://github.com/Augmented-Nature/ChEMBL-MCP-Server), [PubChem](https://github.com/Augmented-Nature/PubChem-MCP-Server), [SureChEMBL](https://github.com/Augmented-Nature/SureChEMBL-MCP-Server), Open Targets |
| Proteins / structure | [UniProt](https://github.com/Augmented-Nature/Augmented-Nature-UniProt-MCP-Server), [PDB](https://github.com/Augmented-Nature/PDB-MCP-Server), [AlphaFold](https://github.com/Augmented-Nature/AlphaFold-MCP-Server), [STRING](https://github.com/Augmented-Nature/STRING-db-MCP-Server), [Protein Atlas](https://github.com/Augmented-Nature/ProteinAtlas-MCP-Server) |
| Genes / pathways | [Ensembl](https://github.com/Augmented-Nature/Ensembl-MCP-Server), [NCBI Datasets](https://github.com/Augmented-Nature/NCBI-Datasets-MCP-Server), [BioThings](https://github.com/Augmented-Nature/BioThings-MCP-Server), [Reactome](https://github.com/Augmented-Nature/Reactome-MCP-Server), [KEGG](https://github.com/Augmented-Nature/KEGG-MCP-Server), [Gene Ontology](https://github.com/Augmented-Nature/GeneOntology-MCP-Server) |
| Sequence tools | [bio-mcp](https://github.com/bio-mcp) (BLAST, SeqKit, BWA, InterPro) |
| Single cell | [scMCP](https://github.com/scmcphub/scmcp), 10x Genomics Cloud connector |
| Clinical | ClinicalTrials.gov ([cyanheads](https://github.com/cyanheads/clinicaltrialsgov-mcp-server)), FHIR ([WSO2](https://github.com/wso2/fhir-mcp-server)) |
| Workflow engines | [Galaxy MCP](https://pypi.org/project/galaxy-mcp), nf-core pipelines via the agent's shell |

`bioharness init --add gget --add biomcp` registers those two (they run locally with `uvx` and
reach public databases over the internet; they never see your files).

## What is deliberately out of scope

- Running primary pipelines (alignment, variant calling, spectral search, segmentation). They
  need hours, clusters and careful parameter choices; use nf-core, Galaxy or vendor software and
  point bio-harness at the outputs.
- Raw images and raw spectra as data. We read the measurement tables made from them.
- Regulatory-grade (GxP/21 CFR Part 11) validated statistics. Provenance makes every result
  reproducible and reviewable, but it isn't a validated system.

## Sources

- [ChatForest review of bioinformatics and life-science MCP servers](https://chatforest.com/reviews/bioinformatics-life-sciences-mcp-servers/)
  and its [DEV Community version](https://dev.to/grove_chatforest/bioinformatics-life-sciences-mcp-servers-genomics-drug-discovery-clinical-trials-and-40-25c7)
- [MCPmed: a call for MCP-enabled bioinformatics web services](https://arxiv.org/html/2507.08055v1)
- [gget-mcp on PyPI](https://pypi.org/project/gget-mcp/)
- Tool documentation for nf-core, scanpy, QIIME 2, MaxQuant, DIA-NN, MAGeCK, PLINK, lifelines,
  statsmodels, pydeseq2 and FlowKit.
