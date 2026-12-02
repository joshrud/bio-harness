# Security model

bio-harness assumes the language model can be wrong or manipulated, for example by instructions hidden in
free-text fields of your data. The design keeps what it can do small.

## Data server

- **SELECT only.** Each query is parsed by DuckDB, and anything other than one SELECT/EXPLAIN statement
  (DROP, COPY, ATTACH, SET, INSTALL ...) is rejected.
- **No arbitrary file or network reads.** Table functions such as `read_csv`, `glob` and `read_text` and
  functions such as `getenv` are rejected, so queries can only reach the configured sources. When all
  sources are local, DuckDB's own external access is also switched off and limited to your data folders,
  and its configuration is locked.
- **Read-only attachments.** Databases are attached `READ_ONLY`. Also use a read-only database role.
  Credentials come from environment variables, never from `harness.yaml`.
- **Least exposure.** The model sees schema, summaries and capped result sets (default 200 rows), not
  whole tables. `mask_columns` replaces values with `***` in everything shown to the model.
- **Remote sources** (Postgres/MySQL/Benchling DSNs): DuckDB's external-access lock is left off so the
  database connection works. The SQL checks above still apply.

## Plot server

- Custom code is checked against an import allow-list (pandas, numpy, scipy, matplotlib, seaborn,
  statsmodels and standard maths modules) and a deny-list (`open`, `eval`, `exec`, dunder attributes,
  `read_*`, `to_csv`/`to_*` writers, `savefig`, `os`/`subprocess`).
- Every figure script runs in a separate Python process: isolated mode, minimal environment, the run folder
  as working directory, CPU-time, memory and wall-clock limits, and no network. On Linux this uses a
  network namespace when the OS allows it, otherwise an in-process socket block. `bioharness check` says
  which one is active.
- The data a script sees is the frozen query result (`data.parquet`), not a database connection.

These are guard rails, not a hardened sandbox: a determined attacker with control of the model's output
could find a way past static checks in a Python process. For a shared multi-user server, also run the plot
server in a container with no network and a read-only data mount.

## Audit log

Every tool call on every server, including refused and failed ones, is appended to
`bioharness_audit/audit.jsonl` with its time, user, arguments, tables read and outcome. Entries are
hash-chained (HMAC-keyed when `BIOHARNESS_AUDIT_KEY` is set), so edits, deletions and reordering are
detectable with `bioharness audit --verify`. Cutting entries off the end is not; forward the log to
write-once storage when you need that. The user comes from an `X-Bioharness-User` header only when the
server runs with `BIOHARNESS_TRUST_USER_HEADER=1` behind a front end that sets it. See [audit.md](audit.md).

## What leaves your machine

Your data stays where it is. The model provider receives what the assistant reads through the tools: table
and column names, data-dictionary text, summaries, up to `max_rows_returned` rows per query, and figure
images. For sensitive data, use a provider with zero data retention or a BAA, mask identifying columns, or
use a local model.
