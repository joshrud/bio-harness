# Example: real RNA-seq data (pasilla knockdown)

```bash
bioharness demo --dataset pasilla      # creates ./pasilla-demo
cd pasilla-demo && opencode            # or: bioharness demo --dataset pasilla --client claude-code; claude
```

## The data

Brooks et al., *Genome Research* 2011 (GEO GSE18508): Drosophila S2 cells with the splicing
factor *pasilla* (ps, FBgn0261552) knocked down by RNAi, 3 treated vs 4 untreated samples. It is the
dataset used in the DESeq2 vignette, taken from the Bioconductor `pasilla` package (LGPL). Three tables:

| table | what it is | why it's a good test |
|---|---|---|
| `gene_counts` | raw counts, 14,599 genes x 7 samples | **wide** format; the assistant has to UNPIVOT and normalise |
| `sample_annotation` | the sample sheet exactly as published | column names with spaces, sample names that don't match the count columns (`treated1fb` vs `treated1`), read counts stored as text (`"12242535 (x2)"`), and a batch effect (single-read vs paired-end) |
| `deseq2_treated_vs_untreated` | DESeq2 results, `~ type + condition` | what a researcher usually has next to their counts |

`harness.yaml` ships with a filled-in data dictionary and two example queries. `scripts/make_pasilla_example.py`
rebuilds everything from the upstream files (hash-checked) with pydeseq2.

![Figures made by the assistant from plain-English requests](../img/pasilla-figures.png)

## Test report (2026-12-01)

Each request was sent once, in a fresh session, through Claude Code as the MCP client
(`claude -p` with the three bio-harness servers, the `bio-analyst` prompt, and every other tool
disabled), so the model could only see the data through bio-harness. opencode wasn't tested because
there was no model API key in the test environment; the MCP servers are the same.

**Round 1: raw files only** (counts + sample sheet dropped into `data/`, `bioharness init`, no dictionary
filled in). All 5 requests produced a figure.

| request | result |
|---|---|
| boxplot of library size, treated vs untreated | correct; the model also explained why the sheet's "total number of reads" isn't the same thing |
| PCA coloured by condition, shaped by sequencing type | correct log2-CPM PCA on the top 500 genes; PC2 separates the library types, which it pointed out |
| heatmap of the 40 most variable genes with a condition bar | template worked but labels overlapped, so it redrew it with custom code |
| volcano plot of treated vs untreated | no DE table existed, so it wrote a limma-trend-style test in the sandbox. The first try **failed: `statsmodels` was allowed by the sandbox but not installed** (fixed). Top hits matched DESeq2, and it told the user to rerun with a standard package |
| is pasilla knocked down? | found FBgn0261552 from its own knowledge (no symbols in the data), CPM-normalised, ~3.6-fold lower, Welch t p = 0.004 |

**Round 2: `bioharness demo --dataset pasilla`** (dictionary + DESeq2 table). 6 requests, all correct;
fewer turns and a bit over half the cost per session of round 1 ($0.23 to $0.43 vs $0.45 to $0.85). The volcano used the DESeq2 table and the
template, and "make a boxplot of expression by condition" (no gene named) defaulted to pasilla and said
so.

**What broke, and status**

- Fixed: `statsmodels` missing from the plot sandbox's environment (now a dependency).
- Fixed: `bioharness init` wrote a `uvx --from git+...` launcher when bioharness was run by path
  (e.g. `.venv/bin/bioharness`) rather than from `PATH`. It now uses the running script.
- Open (plot layout, handed to the plot customization work): the boxplot's test label overlaps the
  top whisker; the heatmap's colour bar and legend overlap the title; the volcano and PCA legends cover
  point labels. The model spotted this in the returned image every time: in 4 of 11 sessions it
  redrew the figure (extra turns and cost), in 3 more it flagged it to the user.
- Gap: no differential-expression tool. Without a DE table the model writes its own statistics in
  the sandbox, which is plausible but not a standard method. A stats server (DESeq2/limma via
  pydeseq2) would close this.
- Gap: gene symbols. FlyBase IDs only; the model relied on remembering that pasilla is FBgn0261552.
  An annotation table (or a lookup tool) would make "plot gene X" reliable for non-famous genes.
