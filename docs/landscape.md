# Landscape: LLM harnesses for plain-English analysis of research data

*Last updated: 2026-12-01*

**Goal of bio-harness:** a researcher points the harness at their own database (or files), the LLM can see the schema and data, and they type things like *"make a boxplot of expression of GENE by treatment group"* and get a correct, reproducible figure back.

This document surveys what already exists, recommends what to build on, lists the MCP servers worth creating, and sets out infrastructure and non-functional requirements.

---

## 1. TL;DR recommendations

1. **Don't build an agent framework from scratch.** The agent loop, tool calling and code execution are solved problems. Use an off-the-shelf MCP-capable client (Claude Desktop / Claude Code, Jupyter AI, LibreChat or Open WebUI) and put the value into **MCP servers** that expose the researcher's data safely and render figures reproducibly.
2. **Build three small MCP servers first** (section 4): `data` (read-only schema + query over SQL/Parquet/CSV/AnnData via DuckDB), `plot` (sandboxed Python execution that returns a PNG/SVG plus the exact script), and `provenance` (logs every query, script, figure and data hash).
3. **Ship local-first, then add a web server.** Start as a pip/uv-installable package plus a config file that any MCP client can load. Researchers' data often can't leave the lab, so a desktop/local mode is a must. Add a self-hosted web UI (Docker Compose) for labs that want a shared deployment.
4. **Borrow, don't fork, from the bio projects.** Biomni and BioChatter are great references for bio tool catalogs and knowledge-graph connection, but they are heavy research agents, not lightweight "talk to my database" harnesses.
5. **Reproducibility is the differentiator.** Every figure should come with its query, script, environment lock and data hash, so a reviewer can rerun it without the LLM.

---

## 2. What already exists

### 2a. Biomedical agents and harnesses

| Project | What it is | Relevance to bio-harness |
|---|---|---|
| **[Biomni](https://github.com/snap-stanford/Biomni)** (Stanford SNAP) | General-purpose biomedical AI agent with a large curated tool/database/software environment and a code-executing agent loop. [Paper](https://pubmed.ncbi.nlm.nih.gov/40501924/), [preprint PDF](https://cs.stanford.edu/people/jure/pubs/biomni-biorxiv25.pdf), [Stanford HAI](https://hai.stanford.edu/news/stanford-scientists-build-an-ai-lab-partner), [Stanford News 2026](https://news.stanford.edu/stories/2026/07/biomni-ai-powered-biomedical-co-scientist). | Closest in spirit (agent writes and runs analysis code). Very large environment and broad scope; better as a source of tools and prompts than as our base. |
| **[BioChatter](https://github.com/biocypher/biochatter)** (EMBL-EBI / Saez-Rodriguez lab, BioCypher ecosystem) | Python framework for biomedical LLM apps: KG (BioCypher) connection, RAG, model-agnostic, with reference web apps. [Paper (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12216031), [arXiv](https://arxiv.org/abs/2305.06488v4), [EMBL news](https://www.embl.org/news/science-technology/biochatter-making-large-language-models-accessible-for-biomedical-research/), [ChatGSE app](https://github.com/biocypher/chatgse). | Strong on "LLM sees my knowledge graph". Useful if a lab's database is a KG. Less focused on figure generation. |
| **[AutoBA](https://pubmed.ncbi.nlm.nih.gov/39361263/)** | Agent for automated multi-omic analysis pipelines ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11600294/)). | Pipeline-level automation (FASTQ → results), not interactive plotting. |
| **[BioMCP](https://mcpservers.org/servers/genomoncology/biomcp)** (GenomOncology) | MCP server over public biomedical sources (PubMed, ClinicalTrials.gov, variant DBs). | Good add-on so the LLM can annotate the researcher's results with literature/variants. Not about private data. |
| **[scMCP / scanpy-mcp](https://github.com/scmcphub/scmcp)** | MCP servers exposing scanpy-style single-cell operations and plots ([PyPI](https://pypi.org/project/scanpy-mcp/)). | Direct template for a domain-specific "analysis tools" server. |
| **[Galaxy MCP](https://pypi.org/project/galaxy-mcp)** | MCP server for driving a Galaxy instance (tools, histories, workflows). | Bridge for labs that already run Galaxy. |
| **[BioContextAI KB](https://pypi.org/project/biocontext_kb/)** | Community MCP server/registry for biomedical knowledge bases. | Reuse instead of writing our own public-DB connectors. |
| **[Claude for Life Sciences](https://www.anthropic.com/news/claude-for-life-sciences)** and **[Claude Science (beta)](https://www.anthropic.com/news/claude-science-ai-workbench)** | Commercial: connectors to Benchling, 10x Genomics, PubMed, etc., and a scientific workbench. [Benchling connector](https://claude.com/resources/tutorials/using-the-benchling-connector-in-claude), [getting started](https://support.claude.com/en/articles/12614768-getting-started-with-claude-for-life-sciences), [Claude Science docs](https://claude.com/docs/claude-science/overview). | Shows the market direction: MCP connectors + a capable model. bio-harness can be the open, self-hosted, "bring your own lab database" piece that plugs into these clients. |

### 2b. General "chat with your data / make a chart" tools

| Project | What it is | Takeaway |
|---|---|---|
| **[PandasAI](https://github.com/sinaptik-ai/pandas-ai)** | Natural-language questions and charts over DataFrames and SQL sources; generates and runs pandas/matplotlib code. | Proven UX for "make a boxplot of X". Its code-exec model is the right pattern; we add sandboxing and provenance. |
| **[LIDA](https://github.com/microsoft/lida)** (Microsoft) | Grammar-agnostic visualization generation: summarize data → goals → generate viz code → self-evaluate and repair. [Paper](https://arxiv.org/pdf/2310.17894v2.pdf) (comparison context). | The summarize/generate/evaluate/repair loop is worth copying for plot quality. |
| **[Vanna](https://github.com/vanna-ai/vanna)** | Trainable text-to-SQL agent (RAG over schema, docs and example queries) with Plotly output. [Overview](https://jimmysong.io/ai/vanna). | Key idea: store **schema docs + example question/SQL pairs** per database to boost SQL accuracy. We should support a `harness.yaml` with exactly this. |
| **[Data Interpreter](https://aclanthology.org/2025.findings-acl.1016/)** (MetaGPT) | LLM agent for data-science tasks using hierarchical task graphs. | Planning approach for multi-step analyses. |
| **[Jupyter AI](https://github.com/jupyterlab/jupyter-ai)** | JupyterLab extension: chat and agents inside notebooks. | Many bio researchers live in Jupyter; a natural front end. |
| **[Jupyter MCP Server](https://github.com/datalayer/jupyter-mcp-server)** (Datalayer) | MCP server letting any MCP client read/write/execute notebook cells. | Gives us a reproducible, human-editable record of every analysis for free. |
| **[mcptools](https://tidyverse.org/blog/2025/07/mcptools-0-1-0/)** (Posit) | Run R sessions as MCP servers / use MCP from R. [README](https://raw.githubusercontent.com/posit-dev/mcptools/HEAD/README.md). | Lets us support ggplot2/Bioconductor users, not just Python. |
| **[Zaturn](https://github.com/kdqed/zaturn)**, **[mcp-visualization-duckdb](https://mcpservers.org/fr/servers/xoniks/mcp-visualization-duckdb)**, **[MotherDuck MCP](https://motherduck.com/product/mcp-server.md)** | MCP servers for SQL + charts over DuckDB/files. [Fivetran write-up](https://www.fivetran.com/blog/run-local-ai-queries-on-your-data-lake-with-duckdb-and-claude). | Closest existing equivalents of our `data` server. Good to study; generic, not bio-aware and light on provenance. |
| **[LibreChat](https://www.librechat.ai/docs/features/code_interpreter)** / **[Open WebUI](https://docs.openwebui.com/alternatives/librechat.md)** | Self-hostable chat UIs with MCP and code-interpreter support. | Ready-made web front ends; avoids writing our own chat UI. |
| ChatGPT Advanced Data Analysis, Julius, etc. | Hosted "upload a CSV, get charts" products. | Great UX, but data must be uploaded to a vendor and they can't reach a lab database directly. That gap is our niche. |

### 2c. What's missing (the gap bio-harness fills)

- **Bring-your-own-database in minutes:** existing bio agents ship their own data lake; generic tools aren't bio-aware (AnnData, h5ad, VCF, count matrices, sample metadata joins).
- **Reproducible figures by default:** few tools emit a rerunnable script + data hash + environment for every plot.
- **Data stays local:** most chart-from-English products are SaaS.
- **Client-agnostic:** packaging as MCP servers means it works in Claude Desktop, Claude Code, Jupyter AI, LibreChat, Open WebUI, Cursor, etc.

---

## 3. Build on an existing project, or start fresh?

**Recommendation: start a thin new project built on MCP and existing libraries, not a fork of any one agent.**

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| Fork Biomni | Huge bio tool catalog, proven agent loop | Very heavy environment, research-agent scope, harder to keep data local and minimal | Borrow tools/prompts only |
| Extend BioChatter | Mature, model-agnostic, KG strength | Tied to its own app architecture; plotting not central | Integrate when a lab uses BioCypher KGs |
| Extend PandasAI / Vanna / LIDA | Good NL→SQL / NL→chart engines | Generic, not MCP-native or bio-aware, provenance is thin | Reuse ideas (Vanna-style schema docs, LIDA repair loop); maybe call as libraries |
| **New MCP servers + existing client** | Small surface, works with any client, easy to audit, swaps models freely | We own the server code | **Do this** |

---

## 4. MCP servers to create

Build in this order. Each is a small Python package (FastMCP / official MCP Python SDK).

### 4.1 `bioharness-data` (must have)
Gives the LLM eyes on the researcher's data, read-only.
- **Connectors:** Postgres, MySQL, SQLite, DuckDB, Parquet/CSV/TSV/Excel folders, AnnData (`.h5ad`), optionally S3/GCS. Use **DuckDB as the query engine** over files to keep one SQL dialect.
- **Tools:** `list_tables`, `describe_table` (columns, types, row counts, example values, missingness), `sample_rows`, `run_query` (read-only, row/time limits), `column_profile`, `search_schema` (fuzzy match "treatment" → `sample_metadata.trt_group`).
- **Resources:** a data dictionary from `harness.yaml` (human descriptions of tables/columns, units, controlled vocabularies, and Vanna-style example question → SQL pairs).
- **Safety:** read-only DB role, query allow-list (SELECT only), row caps, PII/PHI column masking, timeouts.

### 4.2 `bioharness-plot` (must have)
Turns intent into a figure, reproducibly.
- **Tools:** `make_plot(spec | code)`, `list_plot_templates`, `render_script`, `save_figure` (PNG/SVG/PDF at publication DPI).
- Runs generated Python (matplotlib/seaborn/plotnine/plotly; scanpy plots for AnnData) in a **sandbox** (subprocess or container with no network, CPU/mem/time caps, read-only data mount).
- Ships **templates for common bio figures**: boxplot/violin with stats annotation, volcano, MA, heatmap/clustermap, PCA/UMAP, Kaplan-Meier, dose-response, bar with error bars. The LLM fills a template when one fits (more reliable) and writes free code otherwise.
- LIDA-style **self-check**: render → inspect (axis labels, n per group, overplotting) → repair.
- Optional R backend via Posit `mcptools` for ggplot2 users.

### 4.3 `bioharness-provenance` (must have for science)
- Logs every request: prompt, model, SQL, script, package versions, data snapshot hash, output figure hash, timestamp, user.
- Tools: `list_runs`, `get_run`, `export_run` (zip with script + lockfile + README so anyone can rerun without the LLM), `export_notebook`.
- Could write straight into a notebook via **Jupyter MCP Server**.

### 4.4 `bioharness-stats` (should have)
- Wraps scipy/statsmodels/pingouin for tests the user asks for ("is the difference significant?"): t-test/Mann-Whitney, ANOVA/Kruskal + post-hoc, multiple-testing correction, survival (lifelines), with assumptions reported.
- Keeps stats out of free-form generated code, where mistakes are easiest to make.

### 4.5 Reuse, don't build
- Literature/public DBs: **BioMCP**, **BioContextAI**, PubMed/ChEMBL/ClinicalTrials connectors.
- Lab systems: **Benchling** connector, **Galaxy MCP**.
- Notebooks: **Jupyter MCP Server**. Single-cell: **scMCP**.

---

## 5. Infrastructure requirements

**Minimum (single researcher, local):**
- Python 3.11+, `uv` for installs; DuckDB, pandas/polars, matplotlib/seaborn/plotly, scanpy/anndata (optional extra).
- An MCP client (Claude Desktop/Code, Jupyter AI, etc.) and an LLM: Anthropic API, a cloud provider (Bedrock/Vertex) for institutional agreements, or a **local model** (Ollama/vLLM) for fully offline sites (expect lower plotting accuracy).
- Laptop-class hardware is fine; data access goes through DuckDB/DB drivers, not into the model context.

**Shared lab deployment:**
- Docker Compose: web UI (LibreChat/Open WebUI) + bioharness MCP servers (streamable HTTP transport) + sandbox runner + Postgres for provenance + object storage (MinIO/S3) for figures.
- SSO (OIDC/SAML via the institution), per-user DB credentials or row-level security.
- Optional Kubernetes / HPC integration later for heavy jobs (e.g. via Galaxy or Nextflow).

**Configuration:** one `harness.yaml` per project: data sources, credentials reference (env/secret manager, never inline), data dictionary, example queries, allowed packages, model choice.

---

## 6. Web server or desktop app?

**Both, in phases; local-first.**

| | Local / desktop (MCP servers + existing client) | Self-hosted web server |
|---|---|---|
| Setup | `uvx bioharness init` + add to Claude Desktop/Jupyter config | Docker Compose by lab IT |
| Data privacy | Data never leaves the machine except query results sent to the model | Stays on lab network |
| Collaboration | Weak | Shared history, shared datasets, review |
| Our effort | Low (no UI to build) | Medium (reuse LibreChat/Open WebUI; add auth, provenance viewer) |
| Best for | MVP, individual researchers, sensitive data | Labs/cores, onboarding non-technical users |

Phase 1: MCP servers + CLI + docs for Claude Desktop / Claude Code / Jupyter AI. Phase 2: Docker Compose web deployment with a small provenance/figure gallery page. A bespoke Electron app is not needed; existing clients already provide the desktop experience.

---

## 7. Other requirements

**Security**
- Treat the LLM as untrusted: read-only DB roles, SQL allow-listing, sandboxed code (no network, resource limits), no secrets in prompts or logs. See [OWASP MCP Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP%5FSecurity%5FCheat%5FSheet.html), [Supabase on MCP risks](https://supabase.com/blog/mcp), [Google Cloud MCP guidance](https://docs.cloud.google.com/sql/docs/mysql/secure-agent-interactions-mcp), [The New Stack on securing MCP DB access](https://thenewstack.io/securing-mcp-database-access/).
- Prompt injection via data: text stored in the database (e.g. free-text notes) can contain instructions. Keep tool permissions minimal so an injected instruction can't exfiltrate or write.
- Pin and review third-party MCP servers (tool poisoning risk).

**Data privacy and compliance**
- Send the model schema + aggregates + small samples, not whole tables; configurable column masking for PHI/PII.
- Support zero-data-retention API settings, cloud providers with BAAs, or fully local models for HIPAA/GDPR-sensitive data. Document which data leaves the machine.

**Reproducibility**
- Every figure: SQL, script, environment lock (`uv.lock`), data hash, model + prompt, timestamp. One-click export of a rerunnable bundle or notebook.
- Deterministic rendering (fixed seeds, pinned plotting libs, stable styles).

**Correctness and trust**
- Always show the code and the n per group; flag dropped NAs and filtering.
- Ask before guessing ambiguous columns ("treatment" matches two columns).
- Benchmark suite: a demo dataset + ~50 English requests with expected figures/stats to measure accuracy across models.

**Usability**
- 5-minute onboarding: `bioharness init` introspects the DB and drafts `harness.yaml` with an LLM-written data dictionary for the researcher to edit.
- Journal-ready style presets and colorblind-safe palettes.

**Open-source hygiene**
- Permissive license (MIT/Apache-2.0), CI tests against a sample SQLite + h5ad dataset, a demo dataset (e.g. a public GEO expression matrix with metadata).

---

## 8. Proposed MVP scope (first milestone)

1. `bioharness-data` over DuckDB (CSV/Parquet/SQLite/Postgres), read-only.
2. `bioharness-plot` with sandboxed matplotlib/seaborn and 6 templates (box/violin, scatter, bar±err, heatmap, volcano, PCA).
3. `bioharness-provenance` writing a run folder per figure.
4. `harness.yaml` + `bioharness init`.
5. Docs: setup for Claude Desktop, Claude Code and Jupyter AI; demo dataset; 20-prompt eval.

---

## Sources

- Biomni: [GitHub](https://github.com/snap-stanford/Biomni), [PubMed](https://pubmed.ncbi.nlm.nih.gov/40501924/), [preprint](https://cs.stanford.edu/people/jure/pubs/biomni-biorxiv25.pdf), [Stanford HAI](https://hai.stanford.edu/news/stanford-scientists-build-an-ai-lab-partner), [The Batch](https://www.deeplearning.ai/the-batch/biomni-an-ai-agent-for-multidisciplinary-biology-research/)
- BioChatter: [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12216031), [arXiv](https://arxiv.org/abs/2305.06488v4), [EMBL](https://www.embl.org/news/science-technology/biochatter-making-large-language-models-accessible-for-biomedical-research/)
- AutoBA: [PubMed](https://pubmed.ncbi.nlm.nih.gov/39361263/)
- BioMCP: [mcpservers.org](https://mcpservers.org/servers/genomoncology/biomcp); scMCP: [GitHub](https://github.com/scmcphub/scmcp); Galaxy MCP: [PyPI](https://pypi.org/project/galaxy-mcp); BioContextAI KB: [PyPI](https://pypi.org/project/biocontext_kb/)
- Anthropic: [Claude for Life Sciences](https://www.anthropic.com/news/claude-for-life-sciences), [Claude Science](https://www.anthropic.com/news/claude-science-ai-workbench), [Benchling connector](https://claude.com/resources/tutorials/using-the-benchling-connector-in-claude)
- Data tools: [PandasAI](https://github.com/sinaptik-ai/pandas-ai), [LIDA](https://github.com/microsoft/lida), [Vanna](https://github.com/vanna-ai/vanna), [Data Interpreter](https://aclanthology.org/2025.findings-acl.1016/), [Jupyter AI](https://github.com/jupyterlab/jupyter-ai), [Jupyter MCP Server](https://github.com/datalayer/jupyter-mcp-server), [mcptools](https://tidyverse.org/blog/2025/07/mcptools-0-1-0/), [Zaturn](https://github.com/kdqed/zaturn), [MotherDuck MCP](https://motherduck.com/product/mcp-server.md), [LibreChat code interpreter](https://www.librechat.ai/docs/features/code_interpreter)
- Security: [OWASP MCP Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP%5FSecurity%5FCheat%5FSheet.html), [Supabase](https://supabase.com/blog/mcp), [Google Cloud](https://docs.cloud.google.com/sql/docs/mysql/secure-agent-interactions-mcp), [The New Stack](https://thenewstack.io/securing-mcp-database-access/)
