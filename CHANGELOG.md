# Changelog

## Unreleased

Two ways to ship bio-harness, sharing one core, and more lab notebooks.

### Added
- **Audit log** of every operation: each MCP tool call on every server (queries, table browsing, lookups,
  figures, analyses, exports, refused and failed attempts) and the CLI commands that touch data, appended to
  `bioharness_audit/audit.jsonl` with UTC time, user, arguments, tables read, outcome or error, duration and
  the provenance run it created. ELN/LIMS fetches are logged as their own `eln_sync` entries. Hash-chained (HMAC with `BIOHARNESS_AUDIT_KEY`) so edits and deletions show
  up in `bioharness audit --verify`. Search, export (CSV/JSONL/JSON) and verify it in plain English through
  the new `audit_log`, `export_audit_log` and `verify_audit_log` tools, or with `bioharness audit`.
  Multi-user servers take the signed-in user from an `X-Bioharness-User` header when
  `BIOHARNESS_TRUST_USER_HEADER=1`. Settings: `audit` and `audit_dir` in harness.yaml. See [docs/audit.md](docs/audit.md).
- Run folders record the `user` who made them.
- **Eight more lab notebooks/LIMS as read-only sources** over their APIs: eLabFTW, RSpace, SciNote, Labguru,
  Revvity Signals Notebook, CDD Vault, LabArchives and openBIS. Records are flattened into tables (custom
  fields become columns), cached as Parquet and queried with SQL like any file. Each ships a mock server
  (`options: {mock: true}`) so it can be tried and tested without an account. See [docs/eln.md](docs/eln.md).
- `bioharness init --eln TYPE` adds a starter source with credentials read from environment variables.
- **Model choice**: `bioharness model` and `init --model` pick a cloud model (`provider/model`, any of the
  ~300 providers in opencode's catalog, key from the environment) or a self-hosted OpenAI-compatible server
  (`--url`: Ollama, vLLM, LM Studio, llama.cpp, LiteLLM). `bioharness model --list` shows the common providers.
  See [docs/models.md](docs/models.md).
- **`bio-harness` Docker image** (one scientist): opencode plus the MCP servers, browser UI on port 4096 or
  the terminal UI, runs as the owner of the project folder, works offline. `compose.yaml` with
  `compose.ollama.yaml` / `compose.vllm.yaml` for a local model. See [docs/docker.md](docs/docker.md).
- **bio-harness-serve** (many users): `serve/compose.yaml` runs the MCP servers over HTTP behind LibreChat
  with sign-on (email, OpenID Connect, SAML, LDAP) and one admin-managed list of models.
  `bioharness librechat-config` writes its `librechat.yaml`. See [docs/serve.md](docs/serve.md).
- CI builds both images, smoke-tests them offline (`tests/docker/smoke.sh`) and publishes
  `ghcr.io/joshrud/bio-harness` and `ghcr.io/joshrud/bio-harness-serve` for amd64 and arm64.

## 0.2.0

Opens bio-harness up from RNA-seq to every common bio-analysis domain.

### Added
- **`bioharness-stats` MCP server** with 18 analyses wrapping established libraries: `compare_groups`,
  `correlation`, `contingency`, `regression` (OLS, logistic, Poisson, negative binomial, mixed models),
  `survival` (Kaplan-Meier, log-rank, Cox with proportional-hazards check), `dose_response` (4PL/3PL,
  Michaelis-Menten, exponential growth, EC50 comparison), `standard_curve` (4PL/5PL/linear, back-calculation),
  `plate_qc` (Z', percent of control, robust Z), `qpcr_ddct`, `roc`, `agreement` (Bland-Altman, Lin's CCC),
  `differential_features` (DESeq2, limma-style moderated t, Welch, Wilcoxon), `enrichment` (over-representation
  against GMT or your own gene sets), `diversity` (alpha, Bray-Curtis/Jaccard, PCoA, PERMANOVA), `pca`, `pk_nca`, `power` and
  `adjust_pvalues`. Results are saved with full provenance and queryable as `results.<name>`.
- **File formats**: Excel (including plate-layout grids), plate-reader CSVs, SAS/SPSS/Stata with labels,
  R data, VCF, MAF, BED/narrowPeak/bedGraph, GTF/GFF, GMT, AnnData `.h5ad`, 10x `.h5`, Matrix Market,
  FCS, BIOM, Kraken, MetaPhlAn, featureCounts, FASTA/FASTQ, Newick, PDB/mmCIF, SDF, Feather. Converted
  once into a Parquet cache. Folders of FCS/Kraken/MetaPhlAn files are stacked into one table.
- **23 domain figure templates**: Kaplan-Meier with risk table, forest, Manhattan, QQ, dose-response,
  standard curve, ROC, Bland-Altman, waterfall, swimmer, PK profile, MA, embedding (UMAP/t-SNE/spatial),
  marker dot plot, enrichment, rank, composition, ordination, oncoprint, plate heatmap, 2D density (flow),
  histogram and tree.
- **21 domain playbooks** as Agent Skills (clinical trials, biomarkers, GWAS, variants, bulk RNA-seq,
  single-cell, epigenomics, proteomics, metabolomics, microbiome, flow cytometry, plate assays, qPCR,
  pharmacology, PK/PD, imaging/HCS, CRISPR screens, sequencing QC, structural biology, cheminformatics,
  general statistics). Served by `list_playbooks` / `get_playbook` and installed into `.claude/skills/`.
- `bioharness demo --dataset showcase`: synthetic data for every domain in native formats, with known effects.
- `bioharness init --add gget` / `--add biomcp` registers public bio lookup servers alongside your data.
- Docs: [domains](docs/domains.md), [file formats](docs/formats.md), generated [reference](docs/reference.md).
- Release workflow publishing to PyPI with trusted publishing; the installer now prefers the PyPI release.

### Changed
- The bio-analyst agent prompt covers the stats server, domain figures and playbooks.
- Kaplan-Meier time axes use round steps (every 6 months, or 1/2/5/10 units).

## 0.1.0

First release: data, plot and provenance MCP servers, journal-ready plot styling, the bio-analyst
opencode agent, Benchling warehouse support, and the synthetic and pasilla demos.
