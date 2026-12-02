# Audit log

bio-harness keeps two records, for two different questions.

| | Provenance (`bioharness_runs/`) | Audit log (`bioharness_audit/audit.jsonl`) |
|---|---|---|
| Answers | *How was this figure or result made, and can I rerun it?* | *Who did what, when, on which data, and did it work?* |
| Covers | Figures and analyses | **Every** operation: queries, table browsing, data lookups, figures, analyses, exports, re-verifications, refused and failed attempts, ELN/LIMS fetches, and the CLI commands that touch data |
| Holds | SQL, data snapshot, script, package versions, hashes | Date and time, user, server and tool, arguments (SQL, request), tables read, outcome or error, duration, link to the run folder |
| Shape | One folder per run | One line per operation, append-only, hash-chained |

Results themselves (rows, figures) are never copied into the audit log, only their size.

## Looking at it without code

Ask the assistant:

- *What did we do with the samples table this week?*
- *Show me everything that failed yesterday*
- *Who made figure 20261202-145700-a1b2c3, and what queries came before it?*
- *Export this month's audit log as a spreadsheet*
- *Has anyone edited the audit log?*

These use three tools on the `bioharness-provenance` server: `audit_log` (search by date, user, tool,
outcome, table or any text), `export_audit_log` (CSV for Excel, JSONL or JSON, written to
`bioharness_audit/exports/`) and `verify_audit_log`.

From a terminal:

```bash
bioharness audit                                   # last 50 operations, in your local time
bioharness audit --since yesterday --outcome error # what went wrong yesterday
bioharness audit --user dana --dataset samples     # one person's work on one table
bioharness audit --since 2026-12-01 --export december.csv
bioharness audit --verify                          # check nothing was edited or removed
```

`--since` and `--until` take a date (`2026-12-01`), a date and time (`2026-12-01T14:00`, your local
time), `today`, `yesterday`, or a span back from now (`7d`, `12h`).

## One entry

```json
{"seq": 41, "ts": "2026-12-02T23:10:04.512Z", "user": "dana@lab.org", "user_source": "header",
 "server": "bioharness-plot", "tool": "make_plot",
 "args": {"sql": "SELECT ... FROM expression e JOIN samples s ...", "template": "boxplot", "request": "IL6 by treatment"},
 "datasets": ["expression", "samples"], "run_ids": ["20261202-231000-a1b2c3"],
 "outcome": "ok", "error": null, "duration_ms": 4499, "result_chars": 1210,
 "client": "LibreChat 0.8.9", "host": "bioharness-plot", "prev": "9f2c...", "hash": "a71b..."}
```

| Field | Meaning |
|---|---|
| `seq` | Position in the log, starting at 1 with no gaps |
| `ts` | When the operation finished, UTC (the CLI shows your local time) |
| `user`, `user_source` | Who: from the signed-in session (`header`), `BIOHARNESS_USER` (`env`), or the computer account (`os`) |
| `server`, `tool` | What: e.g. `bioharness-data` / `run_query`, `cli` / `rerun`, or `eln` / `eln_sync` (an ELN or LIMS fetch, logged right after the operation that triggered it, with the tables and row counts it brought in) |
| `args` | The arguments as sent; long SQL or code is cut at 4,000 characters per argument |
| `datasets` | Tables the operation read, parsed from its SQL or `table` argument |
| `run_ids` | Provenance folders the operation created or used |
| `outcome`, `error` | `ok`, `refused` (blocked by a safety rule, e.g. a write query) or `error`, with the message |
| `prev`, `hash` | The hash chain (below) |

Each provenance folder's `meta.json` also records `user`, so a figure shows who made it.

## Who is "the user"?

- **Your own bio-harness** (opencode, Claude Desktop, Cursor ...): your computer login, or set
  `BIOHARNESS_USER=you@lab.org` in the environment the MCP servers run in.
- **bio-harness-serve** (LibreChat): LibreChat sends the signed-in person's email to every bio-harness
  server in an `X-Bioharness-User` header, and the servers run with `BIOHARNESS_TRUST_USER_HEADER=1`.
  The header is trusted only when that variable is set, because any HTTP client can put anything in a
  header. Only set it when the MCP servers are reachable by the front end alone, as in the serve compose
  file, where they publish no ports. Without it, a supplied header is recorded as `claimed user ...` in
  `client` and the operation is attributed to the server account.

## Tamper evidence

Every entry stores the hash of the one before it, so editing, deleting or reordering any line breaks the
chain from that point, and `bioharness audit --verify` names the first broken entry.

Plain SHA-256 stops accidental edits and casual tampering, but someone who can write the file could
recompute the chain. Set `BIOHARNESS_AUDIT_KEY` to a secret in the servers' environment (for
bio-harness-serve, in `.env`) and the chain becomes an HMAC: without the key it can't be rebuilt.
Verifying then needs the same key.

What the file alone can't show is the newest entries being cut off the end. If you need that, or
regulated record-keeping (21 CFR Part 11, GxP), also forward the log to write-once storage or your
SIEM, for example by tailing `audit.jsonl` with your log shipper.

## Settings

```yaml
# harness.yaml
audit: true                    # default; false turns the log off
audit_dir: bioharness_audit    # where audit.jsonl and exports go
```

Several servers write to the same file at once; appends take an exclusive file lock, so the chain stays
in order. If the log can't be written (full disk, read-only folder), the operation still runs and the
server prints a warning to its error output.
