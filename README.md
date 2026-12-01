# bio-harness

Point an AI assistant at your own lab data and ask for figures in plain English:
*"make a boxplot of IL6 expression by treatment at 24 hours"*. You get a correct,
publication-ready figure, and every figure comes with the exact query, data
snapshot and script needed to rerun it without the AI.

bio-harness is an **add-on pack, not a new chat app**. It runs inside
[opencode](https://opencode.ai) (an open-source terminal AI assistant) and works
with any other MCP client too (Claude Code, Claude Desktop, Cursor, LibreChat...).
It ships:

| Piece | What it does |
|---|---|
| `bioharness-data` MCP server | Read-only SQL over your files and databases via DuckDB: CSV/TSV/Parquet/JSON folders, DuckDB, SQLite, Postgres, MySQL and the **Benchling data warehouse**. Schema browsing, profiling, fuzzy column search, your data dictionary. |
| `bioharness-plot` MCP server | Figures from a query plus a template (box/violin, bar, line, scatter, heatmap, volcano, PCA) or sandboxed custom code. Shows n per group, missing data dropped and stats, and returns the image so the assistant can check its own work. Full styling: journal presets (Nature, Science, Cell, PNAS, PLOS, NEJM, Lancet ...), colour-blind-safe palettes with an automatic colour-vision check, exact group colours, sizes in mm, fonts, axes, legends, panel letters, raw matplotlib settings, saved lab themes, and restyling an existing figure without re-querying. See [plot styling](docs/plot-styling.md). |
| `bioharness-provenance` MCP server | One folder per figure: SQL, data snapshot, script, package versions and hashes. List, export as a zip, re-verify, and detect when the underlying data has changed. |
| `bio-analyst` opencode agent | A system prompt and permissions tuned for careful analysis: orient on the schema, ask when a request is ambiguous, prefer templates, check n and tests before answering. |
| `bioharness` CLI | `demo`, `init`, `check`, `runs`, `rerun`, `mcp-config`. |

## Quick start

macOS or Linux (on Windows, use WSL). This installs [uv](https://docs.astral.sh/uv/), bio-harness and opencode if
they're missing, then creates a demo project with example data and a mock Benchling warehouse:

```bash
curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh -s -- --demo
cd bioharness-demo
opencode auth login   # once: connect a model provider (Anthropic, OpenAI, a local model...)
opencode
```

Then try:

- *Make a boxplot of IL6 expression by treatment at 24 hours*
- *Volcano plot of the drug A results, label the top 10 genes*
- *PCA of all samples coloured by treatment, shaped by batch*
- *Compare reporter signal across plasmids with and without LPS* (this one uses the Benchling mock)
- *Make that boxplot Nature style, double column, vehicle in grey, and save it as my lab theme*
- *Is this figure readable for colour-blind reviewers?*

Figures land in `bioharness_runs/<run id>/`.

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

Other clients: `bioharness init --client claude-code` writes `.mcp.json`;
`bioharness mcp-config claude-desktop` prints the block for Claude Desktop. See
[docs/clients.md](docs/clients.md).

## Benchling and other ELNs

- **Benchling data warehouse** (SQL, read-only): `bioharness init --benchling-dsn-env BENCHLING_WAREHOUSE_DSN`.
- **Benchling's hosted MCP server** (notebook entries, registry, inventory): `bioharness init --benchling-tenant <tenant>`.
- **No Benchling account?** `bioharness demo` includes a mock warehouse with the same table layout.

Details and the ELN roadmap: [docs/benchling.md](docs/benchling.md).

## Safety and reproducibility

The assistant is treated as untrusted. Queries are SELECT-only and can't read files outside your data folders.
Databases are attached read-only. Masked columns never reach the model. Plot code runs in a separate process with
no network and resource limits. See [docs/security.md](docs/security.md) for what is and isn't guaranteed.

Every figure folder reruns with `python script.py` and no bio-harness installed. `bioharness rerun <id>` checks
that it still reproduces byte-for-byte, and `--requery` checks whether the source data has changed.

## Docs

- [Getting started](docs/getting-started.md)
- [Real-data example and test report (pasilla RNA-seq)](docs/examples/pasilla.md)
- [harness.yaml reference](docs/harness-yaml.md)
- [Benchling and ELNs](docs/benchling.md)
- [Other MCP clients](docs/clients.md)
- [Security model](docs/security.md)
- [Landscape review and design rationale](docs/landscape.md)

## Develop

```bash
uv venv && uv pip install -e ".[dev]" && .venv/bin/pytest
python scripts/make_demo_data.py   # regenerate the demo dataset
uv run --with pydeseq2 python scripts/make_pasilla_example.py   # rebuild the pasilla example
```

Add a data source type by subclassing `Connector` in `src/bioharness/data/sources.py`. Add a figure type by
dropping a module into `src/bioharness/plot/templates/` (see `boxplot.py`).

MIT licensed.
