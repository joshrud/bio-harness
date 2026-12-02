# harness.yaml reference

One `harness.yaml` per project. Relative paths are resolved from the file's folder. `bioharness init`
writes a starting version.

```yaml
project: il6-screen

sources:
  # a folder: every CSV/TSV/Parquet/JSON file becomes a table named after the file
  - name: data
    path: data
    options: {prefix: false}        # true (default) names tables data_<file>
  # one file
  - name: qpcr
    path: ~/lab/qpcr_2026.csv
    options: {delim: ";"}           # passed to DuckDB's reader
  # databases are attached READ_ONLY; tables appear as <name>.<table> or <name>.<schema>.<table>
  - name: lims
    path: lims.sqlite               # type inferred from .sqlite/.db/.duckdb
  - name: core
    type: postgres
    dsn: env:CORE_DB_DSN            # never put passwords in this file
    options: {schema: public}
  - name: benchling
    type: benchling                 # Benchling data warehouse, see benchling.md
    dsn: env:BENCHLING_WAREHOUSE_DSN

dictionary:                         # read by the assistant before it writes SQL
  tables:
    samples:
      description: One row per sample. Simulated data.
      columns:
        treatment: "vehicle (control), drug_a, drug_b"
        dose_um: Dose in micromolar
    benchling.public.luciferase_reporter_assay:
      description: Reporter assay results; archived rows excluded.

examples:                           # question -> SQL pairs: the best way to teach your conventions
  - question: IL6 expression by treatment at 24 h
    sql: >
      SELECT s.treatment, e.log2_cpm FROM expression e JOIN samples s USING (sample_id)
      WHERE e.gene = 'IL6' AND s.timepoint_h = 24

mask_columns: [donor_name, mrn]     # values shown to the model as ***; plots still use real values locally

limits:
  max_rows_returned: 200            # rows the model can see per query
  max_rows_plot: 2000000            # rows a figure can load
  query_timeout_s: 30
  plot_timeout_s: 120
  plot_memory_mb: 4096

style:                              # figure defaults for this project (every key: docs/plot-styling.md)
  context: paper                    # paper | notebook | talk | poster
  font_scale: 1.2
  dpi: 300
  palette: okabe_ito                # a name, a list of colours, or {group: colour}; default Okabe-Ito
  # journal: nature                 # preset palette, fonts, column width and dpi
  # theme: lab                      # a saved theme (below or in bioharness_themes/)
  # group_colors: {vehicle: grey}

themes:                             # optional named styles; also saved as files by the assistant
  lab:
    description: Our default look
    style: {journal: cell, palette: tol_bright, group_colors: {WT: black, KO: "#D55E00"}}
themes_dir: bioharness_themes       # where save_theme writes project themes (commit it to share)

runs_dir: bioharness_runs           # where figure folders go
audit: true                         # log every operation (who, what, when, which data); see audit.md
audit_dir: bioharness_audit         # where audit.jsonl and its exports go
```

## Source types

| type | needs | notes |
|---|---|---|
| `file` | `path` | csv, tsv, txt, parquet, json, jsonl, ndjson, .csv.gz |
| `dir` | `path` | all supported files below the folder |
| `duckdb` | `path` | attached read-only |
| `sqlite` | `path` | needs DuckDB's `sqlite` extension (downloaded once on first use) |
| `postgres` | `dsn` | libpq string or URI; `options.schema` limits to one schema; needs the `postgres` extension |
| `mysql` | `dsn` | needs the `mysql` extension |
| `benchling` | `dsn` or `path` | Postgres warehouse with `sslmode=require` and schema `public`; `path` = an offline mock (DuckDB file) |
| `elabftw`, `rspace`, `scinote`, `labguru`, `signals`, `cdd_vault`, `labarchives`, `openbis` | `options.url` + credentials | Lab notebooks over their APIs, read-only, cached as Parquet; `options.mock: true` = built-in mock. See [eln.md](eln.md) |

`dsn: env:VAR` reads the connection string from an environment variable. Use a read-only database role.
New source types are a small class: databases in `src/bioharness/data/sources.py`, APIs in `src/bioharness/data/eln/`.
