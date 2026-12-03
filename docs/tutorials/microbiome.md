# Microbiome and metagenomics

<a id="mg-pie"></a>
## Pie charts of who is there

Summarise the community at each body site as pie charts of the main genera and phyla.

**Data:** Human Microbiome Project: who lives where on the body (~0.4 MB download). MetaPhlAn taxonomic profiles of 690 shotgun metagenomes from healthy adults, sampled at 15 body sites (stool, mouth, nose, skin, vagina) by the NIH Human Microbiome Project. Relative abundances in %, at every rank from kingdom to species.  
**Source:** Human Microbiome Project Consortium, Nature 2012 (HMSMCP MetaPhlAn profiles, Segata et al. 2012). **Licence:** NIH HMP public data (no restrictions; cite the consortium). [More](https://www.hmpdacc.org/hmp/HMSMCP/)

**You will learn:** filtering to one taxonomic rank; averaging relative abundances; pie vs stacked bars.

```bash
bioharness tutorial mg-pie
```

1. **Ask:** "Pie chart of the average stool community at genus level."

   **Expect:** Bacteroides is about half the pie (51%), then Alistipes (12%), Eubacterium, Prevotella, Parabacteroides, Ruminococcus and Faecalibacterium.

   ![Pie charts of who is there, step 1](../img/tutorials/mg-pie-1.png)

2. **Ask:** "Now one pie per body area (gut, oral, airways, skin, vaginal), genus level."

   **Expect:** Each area has its own dominant genus: Bacteroides in the gut (51%), Streptococcus in the mouth (29%), Propionibacterium on skin (74%) and in the nose (45%), Lactobacillus in the vagina (92%).

   ![Pie charts of who is there, step 2](../img/tutorials/mg-pie-2.png)

3. **Ask:** "Same for phylum level in stool, as a donut."

   **Expect:** Bacteroidetes (~76%) and Firmicutes (~20%) make up nearly all of the gut community.

<a id="mg-composition"></a>
## Community composition by body site

Stacked bars per sample, and a table of the dominant genus at every site.

**Data:** Human Microbiome Project: who lives where on the body (~0.4 MB download). MetaPhlAn taxonomic profiles of 690 shotgun metagenomes from healthy adults, sampled at 15 body sites (stool, mouth, nose, skin, vagina) by the NIH Human Microbiome Project. Relative abundances in %, at every rank from kingdom to species.  
**Source:** Human Microbiome Project Consortium, Nature 2012 (HMSMCP MetaPhlAn profiles, Segata et al. 2012). **Licence:** NIH HMP public data (no restrictions; cite the consortium). [More](https://www.hmpdacc.org/hmp/HMSMCP/)

**You will learn:** stacked relative-abundance bars; ranking taxa within groups.

```bash
bioharness tutorial mg-composition
```

1. **Ask:** "Stacked bar chart of genus composition for 10 stool and 10 tongue samples."

   **Expect:** Stool bars are mostly Bacteroides; tongue bars are mostly Streptococcus, Veillonella, Prevotella and Haemophilus.

   ![Community composition by body site, step 1](../img/tutorials/mg-composition-1.png)

2. **Ask:** "What is the most abundant genus at each body site, on average?"

   **Expect:** Stool: Bacteroides (51%); most oral sites: Streptococcus (throat: Neisseria; plaque: Prevotella or Corynebacterium); skin and nose: Propionibacterium; vaginal sites: Lactobacillus (89-99%).

<a id="mg-diversity"></a>
## Diversity: which sites are richest, and do sites differ?

Alpha diversity per body area, then beta diversity (Bray-Curtis PCoA) with PERMANOVA.

**Data:** Human Microbiome Project: who lives where on the body (~0.4 MB download). MetaPhlAn taxonomic profiles of 690 shotgun metagenomes from healthy adults, sampled at 15 body sites (stool, mouth, nose, skin, vagina) by the NIH Human Microbiome Project. Relative abundances in %, at every rank from kingdom to species.  
**Source:** Human Microbiome Project Consortium, Nature 2012 (HMSMCP MetaPhlAn profiles, Segata et al. 2012). **Licence:** NIH HMP public data (no restrictions; cite the consortium). [More](https://www.hmpdacc.org/hmp/HMSMCP/)

**You will learn:** Shannon and richness; PCoA ordination; PERMANOVA and its caveats.

```bash
bioharness tutorial mg-diversity
```

1. **Ask:** "Compare species-level Shannon diversity across body areas; save as hmp_div."

   **Expect:** 690 samples, 397 species. The vagina (Lactobacillus-dominated) is the least diverse (Kruskal-Wallis p ~ 1e-77), and body areas separate strongly (PERMANOVA R2 ~ 0.38, p at the permutation floor).

2. **Ask:** "Box plot of Shannon diversity by area."

   **Expect:** Vaginal samples sit lowest; oral and gut highest.

   ![Diversity: which sites are richest, and do sites differ?, step 2](../img/tutorials/mg-diversity-2.png)

3. **Ask:** "PCoA of Bray-Curtis distances coloured by area."

   **Expect:** Separate clouds for gut, oral, vaginal and skin/airways samples.

   ![Diversity: which sites are richest, and do sites differ?, step 3](../img/tutorials/mg-diversity-3.png)

<a id="mg-hgt"></a>
## Detect horizontally transferred genes and genomic islands

Screen every gene of an E. coli genome for foreign composition, merge neighbours into islands and check them against the known prophages.

**Data:** E. coli K-12 genome with gene annotation (~12.4 MB download). The complete genome of Escherichia coli K-12 substrain DH10B (4.7 Mb) with its 4,100 protein-coding genes: the genome FASTA, a gene table (positions, names) and the coding sequences, the same three files a genome annotator such as Prokka or Bakta writes for a metagenome-assembled genome. K-12 carries several well-studied cryptic prophages (DLP12, e14, rac, Qin, CP4-6, CP4-57 ...) acquired by horizontal transfer.  
**Source:** Durfee et al., J Bacteriol 2008 (GenBank CP000948), Ensembl Bacteria annotation via Illumina iGenomes. **Licence:** INSDC/Ensembl public data (no restrictions). [More](https://www.ncbi.nlm.nih.gov/nuccore/CP000948)

**You will learn:** GC content, GC3 and codon-usage bias; from atypical genes to islands; how to sanity-check islands (integrases at the edges).

```bash
bioharness tutorial mg-hgt
```

1. **Ask:** "Find horizontally transferred genes and genomic islands in the E. coli genome; save as ecoli_hgt."

   **Expect:** 3,725 genes of 300 bp or more at ~51.5% GC; about a fifth look compositionally atypical and they merge into ~55 candidate islands. The largest include the known cryptic prophages CP4-6 (intF, ~0.25 Mb), rac (intR, recE, racR, ~1.5 Mb), Qin (stfQ, dicA, ~1.72 Mb) and KpLE2 (intB, ~4.6 Mb), plus the O-antigen (rfb) cluster and the phn operon.

2. **Ask:** "Plot GC content of every gene along the genome, highlighting genes in islands."

   **Expect:** Most genes sit near 52% GC; island genes form low-GC clusters scattered around the chromosome.

   ![Detect horizontally transferred genes and genomic islands, step 2](../img/tutorials/mg-hgt-2.png)

3. **Ask:** "List the islands with their genes. Which ones look like prophages?"

   **Expect:** Islands carrying an integrase (int*) next to phage genes are prophages: rac (intR, recE, racR), CP4-6 (intF), KpLE2 (intB) and a lambda-like island (cI, cII, Rz). Islands of IS elements (ins*) and the rfb O-antigen cluster are other classic transfers.

4. **Ask:** "Are island genes really different? Box plot of codon-usage distance for island vs other genes."

   **Expect:** Island genes have much higher codon-usage distance (Mann-Whitney p << 0.001).

   ![Detect horizontally transferred genes and genomic islands, step 4](../img/tutorials/mg-hgt-4.png)
