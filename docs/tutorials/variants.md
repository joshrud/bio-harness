# Somatic and germline variants

<a id="var-landscape"></a>
## The mutational landscape of breast cancer

Most frequently mutated genes, an oncoprint, subtype differences and a survival comparison.

**Data:** METABRIC: somatic mutations in 2,500 breast cancers (~4.7 MB download). Targeted sequencing of 173 breast-cancer genes in ~2,500 primary tumours from the METABRIC cohort, with PAM50 subtype, receptor status, grade and up to 30 years of survival follow-up. Coding mutations only (silent and non-coding changes removed).  
**Source:** Pereira et al., Nat Commun 2016;7:11479; Curtis et al., Nature 2012 (via cBioPortal datahub). **Licence:** Open data released with the publications; cBioPortal datahub ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_metabric)

**You will learn:** mutation frequency with the right denominator; oncoprints; mutation vs subtype; mutation and survival.

```bash
bioharness tutorial var-landscape
```

1. **Ask:** "Which genes are mutated most often? Give the percentage of sequenced tumours."

   **Expect:** Of 2,509 sequenced tumours, PIK3CA (39%) and TP53 (34%) dominate, then MUC16, AHNAK2, SYNE1, KMT2C, GATA3, MAP3K1 and CDH1 (9-16%).

2. **Ask:** "Oncoprint of the 15 most mutated genes."

   **Expect:** PIK3CA and TP53 mutations tend not to co-occur; missense changes dominate.

   ![The mutational landscape of breast cancer, step 2](../img/tutorials/var-landscape-2.png)

3. **Ask:** "Is TP53 mutation more common in basal tumours than luminal A? Test it."

   **Expect:** Yes, dramatically: 84% of basal tumours carry a TP53 mutation vs 12% of luminal A (odds ratio ~41, p ~ 1e-93).

4. **Ask:** "Do patients with TP53-mutant tumours die of breast cancer sooner? Kaplan-Meier by TP53 status."

   **Expect:** Yes: TP53-mutant tumours have clearly worse breast-cancer-specific survival (log-rank p ~ 6e-14).

   ![The mutational landscape of breast cancer, step 4](../img/tutorials/var-landscape-4.png)

<a id="var-hotspots"></a>
## Hotspot mutations and mutational burden

Which exact PIK3CA changes recur, and which subtypes carry the most mutations?

**Data:** METABRIC: somatic mutations in 2,500 breast cancers (~4.7 MB download). Targeted sequencing of 173 breast-cancer genes in ~2,500 primary tumours from the METABRIC cohort, with PAM50 subtype, receptor status, grade and up to 30 years of survival follow-up. Coding mutations only (silent and non-coding changes removed).  
**Source:** Pereira et al., Nat Commun 2016;7:11479; Curtis et al., Nature 2012 (via cBioPortal datahub). **Licence:** Open data released with the publications; cBioPortal datahub ODbL. [More](https://www.cbioportal.org/study/summary?id=brca_metabric)

**You will learn:** hotspots vs scattered loss-of-function; tumour mutational burden.

```bash
bioharness tutorial var-hotspots
```

1. **Ask:** "Bar chart of the 10 most common PIK3CA protein changes."

   **Expect:** H1047R (424 tumours) is by far the most common, then E545K (174) and E542K (99): classic activating hotspots in the kinase and helical domains.

   ![Hotspot mutations and mutational burden, step 1](../img/tutorials/var-hotspots-1.png)

2. **Ask:** "Box plot of tumour mutational burden by PAM50 subtype."

   **Expect:** Subtypes differ (Kruskal-Wallis p ~ 1e-21): HER2-enriched tumours carry the most mutations per Mb and claudin-low the fewest. On a 173-gene panel TMB comes in coarse steps, so several medians tie.

   ![Hotspot mutations and mutational burden, step 2](../img/tutorials/var-hotspots-2.png)
