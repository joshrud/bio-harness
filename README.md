# bio-harness

Point an AI assistant at your own data and ask questions in plain English:
*"Does Drug X improve overall survival?"*, *"which proteins change with treatment?"*,
*"fit the ELISA standard curve and give me concentrations"*, *"UMAP coloured by cell type"*.
You get the right statistics and a publication-ready figure, and every result comes with the exact
query, data snapshot and script needed to rerun it without the AI. No code required.

It is built for anyone who works with biological data: translational scientists, clinical
statisticians, bench researchers, core facilities, directors and computational biologists, in any
therapeutic area, in industry or academia. Covered out of the box:

| Area | Examples |
|---|---|
| Clinical and translational | Kaplan-Meier with numbers at risk, Cox hazard ratios and forest plots, response rates, AE tables, waterfall and swimmer plots, ROC, Bland-Altman, power; SAS/SPSS/Stata files with their labels |
| Genomics and genetics | GWAS Manhattan/QQ with lambda and loci, VCF and MAF files, oncoprints, peaks and annotation (BED/GTF), phylogenetic trees |
| Transcriptomics and single-cell | differential expression (DESeq2 on counts), volcano/MA, enrichment against your gene sets, `.h5ad` and 10x files, UMAP and marker dot plots |
| Proteomics and metabolomics | limma-style moderated tests on intensities with missing values, normalisation, imputation, PCA |
| Microbiome | Kraken/MetaPhlAn/BIOM files, alpha and beta diversity, PERMANOVA, PCoA, composition bars |
| Lab assays | plate layouts from Excel, standard curves (4PL/5PL), dose-response IC50s, plate QC (Z'), qPCR ΔΔCt, flow cytometry `.fcs` |
| Pharmacology and PK | non-compartmental PK (Cmax, AUC, half-life), dose proportionality, concentration-time plots |

See [domains](docs/domains.md) for the full map of questions, analyses, figures and file formats.

## Two ways to run it

| | **bio-harness** | **bio-harness-serve** |
|---|---|---|
| For | one scientist exploring their institution's data | a lab, core or institution sharing one server |
| Interface | [opencode](https://opencode.ai) in the browser or terminal | [LibreChat](https://www.librechat.ai) in the browser |
| Sign-in | none (your own machine) | email, OpenID Connect (Entra ID, Okta, Google...), SAML or LDAP |
| Model | your own: a cloud key or a model on your machine | one list set by the admin; cloud keys or a shared Ollama/vLLM |
| Install | the one-line installer below, or the `bio-harness` Docker image | `docker compose up` in [`serve/`](serve/) |
| Docs | [getting started](docs/getting-started.md), [Docker](docs/docker.md) | [serve.md](docs/serve.md) |

Both run the same MCP servers and analyses. Model choice for either: [docs/models.md](docs/models.md).

bio-harness is an **add-on pack, not a new chat app**. It runs inside
[opencode](https://opencode.ai) (an open-source terminal AI assistant) and works
with any other MCP client too (Claude Code, Claude Desktop, Cursor, LibreChat...).
It ships:

| Piece | What it does |
|---|---|
| `bioharness-data` MCP server | Read-only SQL over your files and databases via DuckDB: CSV/TSV/Parquet/Excel folders, [~25 bio file formats](docs/formats.md), DuckDB, SQLite, Postgres, MySQL, the **Benchling data warehouse**, and [eight more lab notebooks/LIMS](docs/eln.md) over their APIs (eLabFTW, RSpace, SciNote, Labguru, Signals Notebook, CDD Vault, LabArchives, openBIS). Schema browsing, profiling, fuzzy column search, your data dictionary. |
| `bioharness-stats` MCP server | [18 analyses](docs/reference.md#analyses) on top of established libraries (lifelines, PyDESeq2, statsmodels, SciPy): group comparisons, regression and mixed models, survival, dose-response, standard curves, differential features, enrichment, diversity, PCA, PK, ROC, agreement, qPCR, plate QC, power. Result tables become queryable as `results.<name>`. |
| `bioharness-plot` MCP server | [30 figure templates](docs/reference.md#figures) from general (box, bar, line, scatter, heatmap) to domain figures (Kaplan-Meier, forest, Manhattan, oncoprint, UMAP, dose-response, plate heatmap...), or sandboxed custom code. Full styling: journal presets, colour-blind-safe palettes with an automatic check, sizes in mm, saved lab themes. See [plot styling](docs/plot-styling.md). |
| `bioharness-provenance` MCP server | One folder per figure or analysis: SQL, data snapshot, script, package versions and hashes. List, export as a zip, re-verify, and detect when the underlying data has changed. Also searches, exports and verifies the [audit log](docs/audit.md). |
| Audit log | Every operation on every server (queries, browsing, figures, analyses, exports, refused and failed attempts) with date, user, tables read, outcome and duration, in one append-only, hash-chained file. Ask *"what did we do with the samples table this week?"* or export it as a spreadsheet. |
| 22 domain playbooks | Agent skills (clinical trials, GWAS, proteomics, microbiome, flow, qPCR, PK/PD ...) that tell the assistant which analysis fits which question and the pitfalls of each field. Served over MCP and installed into `.claude/skills`. |
| `bio-analyst` opencode agent | A system prompt and permissions tuned for careful analysis: orient on the schema, ask when a request is ambiguous, prefer tested analyses and templates, check n and tests before answering. |
| `bioharness` CLI | `demo`, `init`, `model`, `check`, `runs`, `rerun`, `audit`, `mcp-config`, `librechat-config`. |

## Quick start

macOS or Linux (on Windows, use WSL). This installs [uv](https://docs.astral.sh/uv/), bio-harness and opencode if
they're missing, then creates a demo project with example data and a mock Benchling warehouse:

```bash
curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh -s -- --demo
cd bioharness-demo
opencode auth login   # once: connect a model provider (Anthropic, OpenAI, a local model...)
opencode
```

Prefer Docker? `docker run --rm -it --init -p 127.0.0.1:4096:4096 -e ANTHROPIC_API_KEY -e BIOHARNESS_MODEL=anthropic/claude-sonnet-5-5 -e BIOHARNESS_DEMO=synthetic -v "$PWD":/workspace ghcr.io/joshrud/bio-harness`
and open <http://localhost:4096> ([details](docs/docker.md)). A model on your own machine instead of a cloud key:
`bioharness model qwen3:14b --url http://localhost:11434/v1` ([models](docs/models.md)).

Then try:

- *Make a boxplot of IL6 expression by treatment at 24 hours*
- *Volcano plot of the drug A results, label the top 10 genes*
- *PCA of all samples coloured by treatment, shaped by batch*
- *Compare reporter signal across plasmids with and without LPS* (this one uses the Benchling mock)
- *Make that boxplot Nature style, double column, vehicle in grey, and save it as my lab theme*
- *Is this figure readable for colour-blind reviewers?*

Figures land in `bioharness_runs/<run id>/`.

For a tour of every domain, use the showcase instead (`... | sh -s -- --demo --dataset showcase`, or
`bioharness demo --dataset showcase`). It writes synthetic clinical trial (SAS `.xpt`), GWAS, tumour
MAF, proteomics, single-cell `.h5ad`, MetaPhlAn, flow `.fcs`, ELISA plate (Excel), dose-response,
qPCR and PK data, each with a real effect to find, and prints questions to try.

![Figures made from the demo data with each template](docs/img/demo-figures.png)

Want real data? `bioharness demo --dataset pasilla` sets up a published fly RNA-seq knockdown
(raw counts, the messy original sample sheet and DESeq2 results). See
[docs/examples/pasilla.md](docs/examples/pasilla.md) for the dataset and an end-to-end test report.

## Use your own data

```bash
cd my-project                     # put files in ./data, or point at them with --data
bioharness init                   # or: bioharness init --data results.parquet --data lab.sqlite
bioharness check                  # lists the tables the assistant will see
opencode
```

`init` writes `harness.yaml` (your sources plus a draft data dictionary, see
[docs/harness-yaml.md](docs/harness-yaml.md)), `opencode.json` and
`.opencode/agents/bio-analyst.md`. Fill in the dictionary with units, group codes and
caveats. It's the single biggest lever on answer quality.

`init` also installs the domain playbooks into `.claude/skills/`. To let the assistant look things up
in public databases too, add `--add gget` (Ensembl, UniProt, BLAST, Enrichr ...) or `--add biomcp`
(ClinicalTrials.gov, PubMed, variant annotation).

Other clients: `bioharness init --client claude-code` writes `.mcp.json`;
`bioharness mcp-config claude-desktop` prints the block for Claude Desktop. See
[docs/clients.md](docs/clients.md).

## Benchling and other ELNs

- **Benchling data warehouse** (SQL, read-only): `bioharness init --benchling-dsn-env BENCHLING_WAREHOUSE_DSN`.
- **Benchling's hosted MCP server** (notebook entries, registry, inventory): `bioharness init --benchling-tenant <tenant>`.
- **No Benchling account?** `bioharness demo` includes a mock warehouse with the same table layout.

- **Other notebooks**: eLabFTW, RSpace, SciNote, Labguru, Revvity Signals Notebook, CDD Vault, LabArchives and
  openBIS, read-only over their APIs: `bioharness init --eln elabftw` (repeatable). Each has a built-in mock
  (`mock: true`) so you can try it without an account.

Details: [docs/benchling.md](docs/benchling.md) and [docs/eln.md](docs/eln.md).

## Safety and reproducibility

The assistant is treated as untrusted. Queries are SELECT-only and can't read files outside your data folders.
Databases are attached read-only. Masked columns never reach the model. Plot code runs in a separate process with
no network and resource limits. See [docs/security.md](docs/security.md) for what is and isn't guaranteed.

Every figure folder reruns with `python script.py` and no bio-harness installed. `bioharness rerun <id>` checks
that it still reproduces byte-for-byte, and `--requery` checks whether the source data has changed.

Every operation, not only figures, is also written to an append-only, hash-chained [audit log](docs/audit.md)
with its date, user, tables read and outcome. `bioharness audit` shows it, `--export log.csv` hands it over as a
spreadsheet, and `--verify` checks that nothing was edited or removed.

## Docs

- [Getting started](docs/getting-started.md)
- [Tutorials: 33 guided walk-throughs on real public data, from single-cell QC to CRISPR screens](docs/tutorials/README.md)
- [Choosing the model: cloud providers and self-hosted](docs/models.md)
- [bio-harness in Docker (one scientist)](docs/docker.md)
- [bio-harness-serve: shared server with sign-on (LibreChat)](docs/serve.md)
- [Domains: questions, analyses, figures and formats by field](docs/domains.md)
- [Reference: every analysis, figure and playbook](docs/reference.md)
- [File formats](docs/formats.md)
- [Real-data example and test report (pasilla RNA-seq)](docs/examples/pasilla.md)
- [Multi-domain end-to-end test (showcase)](docs/examples/showcase.md)
- [harness.yaml reference](docs/harness-yaml.md)
- [Benchling](docs/benchling.md) and [other ELNs/LIMS](docs/eln.md)
- [Other MCP clients](docs/clients.md)
- [Security model](docs/security.md)
- [Audit log](docs/audit.md)
- [Landscape review and design rationale](docs/landscape.md)

## Develop

```bash
uv venv && uv pip install -e ".[dev]" && .venv/bin/pytest
python scripts/make_demo_data.py   # regenerate the demo dataset
uv run --with pydeseq2 python scripts/make_pasilla_example.py   # rebuild the pasilla example
```

Extending:

- File format: a function decorated with `@reader(".ext")` in `src/bioharness/data/readers.py`.
- Data source type: subclass `Connector` in `src/bioharness/data/sources.py`.
- Figure: a module in `src/bioharness/plot/templates/` (see `boxplot.py`) and a case in the tests.
- Analysis: a module in `src/bioharness/stats/methods/` with `DESCRIPTION`, `PARAMS`, `REQUIRES` and
  `run(df, p)`, plus a known-answer test.
- Playbook: a folder with a `SKILL.md` in `src/bioharness/playbooks/`.

Then run `python scripts/make_reference_docs.py` to refresh [docs/reference.md](docs/reference.md).
Releases: bump the version in `pyproject.toml` and `src/bioharness/__init__.py`, add a CHANGELOG
section, and push a `vX.Y.Z` tag; the release workflow tests, publishes to PyPI and creates the
GitHub release.

MIT licensed.
