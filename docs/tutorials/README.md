# Tutorials

Guided walk-throughs on real, openly licensed public data. Each one is a list of plain-English requests you type into the assistant, with the result you should see. Data is downloaded on first use (checked against a SHA-256 hash) and cached, never bundled.

```bash
bioharness tutorial list            # what is available
bioharness tutorial sc-qc           # download the data and set up a project for one tutorial
cd tutorial-pbmc3k && opencode      # then type the prompts from TUTORIAL.md
```

Every step is replayed against the real data by `bioharness tutorial verify`, so the expected results below are what the tools actually produce.

| Area | Tutorials | Data |
|---|---|---|
| [Single-cell RNA-seq](single-cell.md) | [Quality control: which cells are good?](single-cell.md#sc-qc)<br>[Find doublets, and check them against a known answer](single-cell.md#sc-doublets)<br>[Cluster cells and plot a UMAP](single-cell.md#sc-umap)<br>[Cell-type proportions](single-cell.md#sc-composition) | 10x Genomics PBMC 3k (single-cell RNA-seq)<br>10x Genomics human/mouse cell mix (doublet ground truth) |
| [Copy number (CNV)](copy-number.md) | [Call gains, losses and amplifications from segments](copy-number.md#cnv-call)<br>[Plot copy number for one gene (ERBB2/HER2)](copy-number.md#cnv-gene)<br>[Genome-wide gain and loss frequencies](copy-number.md#cnv-landscape)<br>[Call copy number from raw bins (segmentation)](copy-number.md#cnv-bins) | One tumour's raw copy-ratio bins (CNVkit example)<br>TCGA breast cancer copy number (PanCancer Atlas) |
| [Microbiome and metagenomics](microbiome.md) | [Pie charts of who is there](microbiome.md#mg-pie)<br>[Community composition by body site](microbiome.md#mg-composition)<br>[Diversity: which sites are richest, and do sites differ?](microbiome.md#mg-diversity)<br>[Detect horizontally transferred genes and genomic islands](microbiome.md#mg-hgt) | E. coli K-12 genome with gene annotation<br>Human Microbiome Project: who lives where on the body |
| [Clinical trials (efficacy and safety)](clinical.md) | [Did adjuvant chemotherapy prolong survival?](clinical.md#ct-survival)<br>[Demographics and adverse events from ADaM datasets](clinical.md#ct-safety)<br>[The first randomised trial: streptomycin for tuberculosis](clinical.md#ct-strep) | Adjuvant chemotherapy for stage III colon cancer<br>CDISC pilot study: xanomeline patch in Alzheimer's disease (ADaM)<br>The 1948 streptomycin trial for tuberculosis |
| [Pharmacokinetics (PK)](pk.md) | [Non-compartmental PK analysis of oral theophylline](pk.md#pk-nca)<br>[PK by dose group from an ADPC dataset](pk.md#pk-adpc) | CDISC pilot study: xanomeline patch in Alzheimer's disease (ADaM)<br>Theophylline: oral PK in 12 volunteers |
| [Lab assays (dose-response, ELISA, qPCR)](assays.md) | [Fit a dose-response curve and compare potencies](assays.md#assay-ic50)<br>[ELISA: standard curve and back-calculated concentrations](assays.md#assay-elisa)<br>[qPCR fold change with the 2^-ddCt method](assays.md#assay-qpcr) | Dose-response: ferulic acid on ryegrass, and two herbicides on white mustard<br>ELISA standard curves for recombinant DNase in rat serum<br>qPCR: c-myc expression in kidney vs brain |
| [Biomarkers and diagnostics](biomarkers.md) | [How well do CSF tau and amyloid detect cognitive impairment?](biomarkers.md#bm-roc) | Alzheimer's disease CSF biomarkers (Knight ADRC) |
| [General statistics for experiments](statistics.md) | [A two-factor experiment: dose and supplement](statistics.md#stats-factorial) | Vitamin C and tooth growth in guinea pigs |
| [Proteomics](proteomics.md) | [Which proteins separate basal from luminal breast tumours?](proteomics.md#prot-subtypes) | CPTAC breast cancer proteome (TMT mass spectrometry) |
| [Metabolomics](metabolomics.md) | [Which plasma metabolites differ in breast cancer?](metabolomics.md#metab-case-control) | Plasma metabolomics: breast cancer vs healthy controls |
| [CRISPR screens](crispr.md) | [Find essential genes in a CRISPR knockout screen](crispr.md#crispr-essential) | Genome-wide CRISPR knockout screen in leukaemia cells (subset) |
| [Cheminformatics](chemistry.md) | [What makes a molecule soluble?](chemistry.md#chem-solubility) | ESOL: aqueous solubility of 1,128 small molecules |
| [Somatic and germline variants](variants.md) | [The mutational landscape of breast cancer](variants.md#var-landscape)<br>[Hotspot mutations and mutational burden](variants.md#var-hotspots) | METABRIC: somatic mutations in 2,500 breast cancers |
| [Imaging and high-content screening](imaging.md) | [Cell Painting plate QC and hit finding](imaging.md#img-plate) | Cell Painting: one compound plate from the JUMP pilot |
| [Flow cytometry](flow.md) | [Find CD4 and CD8 T cells in a flow file](flow.md#flow-tcells) | Flow cytometry: an 8-colour T-cell stimulation sample |
| [Bulk RNA-seq](bulk-rna.md) | [Differential expression from raw counts](bulk-rna.md#rna-de) | pasilla: RNA-seq after knocking down a splicing factor in fly cells |
| [Sequencing QC](sequencing-qc.md) | [Is my sequencing run any good?](sequencing-qc.md#seq-qc) | FASTQ reads from a yeast RNA-seq run (nf-core test data) |
| [Structural biology](structure.md) | [Explore a protein structure without a molecular viewer](structure.md#struct-capsid) | Crystal structure of the HIV-1 capsid C-terminal domain (PDB 1A8O) |
