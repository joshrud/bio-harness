# Electronic lab notebooks and LIMS

bio-harness reads from your notebook so you can ask questions like *"plot IC50 by compound for every
dose-response experiment this quarter"* without exporting anything by hand. Every connector is
**read-only**. It can't create, edit or delete anything in your notebook (the HTTP client refuses
anything but reads, see [Security](#security)).

| System | `type:` | How it connects | What becomes tables |
|---|---|---|---|
| Benchling | `benchling` | Data Warehouse (Postgres SQL), or Benchling's hosted MCP | Every entity, results and registry schema. See [benchling.md](benchling.md) |
| eLabFTW | `elabftw` | REST API v2, API key | Experiments, resources (items), their custom fields |
| RSpace | `rspace` | REST API v1, API key | Documents with form fields, inventory samples |
| SciNote | `scinote` | REST API v1 (JSON:API), API key or OAuth token | Projects, experiments, tasks, inventory items with their columns |
| Labguru | `labguru` | REST API v1, token | Projects, experiments, any collections you name (antibodies, plasmids, cell lines, custom) |
| Revvity Signals Notebook | `signals` | REST API v1.0, API key | Entities by type (experiments, samples, requests, ...) with template fields |
| CDD Vault | `cdd_vault` | REST API v1, API token | Assay protocols, readout definitions, readout data (long and wide) |
| LabArchives | `labarchives` | Signed REST API (akid + access password) | Notebooks, the page tree, and the text of every entry |
| openBIS | `openbis` | JSON-RPC V3 API, personal access token or login | Experiments/collections and samples/objects with their properties |
| Anything with a SQL replica or exports | `postgres`, `mysql`, `sqlite`, `dir` | SQL or files | Whatever is there |

### Not built in, and why

- **Dotmatics (Studies/ELN), IDBS E-WorkBook / Polar, LabVantage, STARLIMS, Sapio, Scispot, Benchling-like
  enterprise systems**: their APIs are documented only for customers, so we can't write and test a
  connector honestly. Most offer a reporting database or scheduled exports. Point a `postgres`, `mysql` or
  `dir` source at those and you get the same experience. If you have API docs and a test account,
  a new connector is about 100 lines (see [Adding a system](#adding-a-system)).
- **Revvity Signals AI** and **Benchling** also run hosted MCP servers. Those work alongside bio-harness
  in any MCP client (Claude, opencode). Use them for the vendor's own search and write tools, and the
  connectors here for SQL and plots over your own copy.

## Try it without an account

Every connector ships with a mock server that answers in that vendor's exact format, so you can see what
the tables look like before you ask IT for a key. The mocks all serve one made-up kinase-inhibitor screen
(three compounds, two cell lines, a dose-response assay, a few stock samples):

```yaml
sources:
  - name: elab
    type: elabftw
    options: {mock: true}
  - name: cdd
    type: cdd_vault
    options: {mock: true, vault_id: 1}
```

Then `bioharness check`, and ask *"Which compound has the lowest IC50?"* or *"Plot % inhibition against
concentration for each compound, log x axis"*.

## Setting one up

`bioharness init --eln TYPE` (repeatable) adds a starter entry to `harness.yaml`. Edit the `url`, put the
key in an environment variable, and run `bioharness check`:

```bash
bioharness init --eln elabftw --eln cdd_vault
export ELABFTW_API_KEY=3-abc...          # never paste keys into harness.yaml
export CDD_VAULT_TOKEN=...
bioharness check
```

Options every connector understands:

| Option | Default | Meaning |
|---|---|---|
| `url` | vendor's cloud where there is one | Your server's address |
| `mock` | `false` | Use the built-in mock server (no account, no network) |
| `refresh_minutes` | `60` | Fetch again when the cached copy is older than this when the data server starts. `0` = every start |
| `max_records` | `5000` | Cap per table, so a huge notebook doesn't stall startup |
| credentials | | Each takes `env:VARNAME` (recommended) or a literal value |

Data is fetched when the data server starts, saved as Parquet under `.bioharness/cache/eln/`, and
queried from there. If the notebook can't be reached on the next start, the last copy is used and the
assistant is told how old it is. Restart your MCP client (or the data server) to pick up new entries.

### eLabFTW

```yaml
- name: elab
  type: elabftw
  options:
    url: https://eln.mylab.org
    api_key: env:ELABFTW_API_KEY     # User panel > API keys > Read only
    tables: [experiments, items]     # default
    scope: 3                         # optional: 1 mine, 2 my team, 3 everything I can see
```

Tables: `elab_experiments`, `elab_items` (one row per entry, with each custom field as `field_<name>`),
and `elab_experiments_fields` / `elab_items_fields` (one row per custom field, with its unit). Numeric
custom fields become numbers.

### RSpace

```yaml
- name: rspace
  type: rspace
  options:
    url: https://rspace.myuni.edu
    api_key: env:RSPACE_API_KEY      # My RSpace > My Profile > API key
    fields: true                     # read each document's form fields (one extra call per document)
```

Tables: `rspace_documents` (form fields as columns), `rspace_document_fields`, `rspace_samples` (from
RSpace Inventory, when your server has it).

### SciNote

```yaml
- name: scinote
  type: scinote
  options:
    url: https://myteam.scinote.net
    api_key: env:SCINOTE_API_KEY     # or token: env:SCINOTE_TOKEN for an OAuth access token
    team: Oncology lab               # optional: one team by name or id
    inventories: true
    tasks: true
```

Tables: `scinote_projects`, `scinote_experiments`, `scinote_tasks`, `scinote_inventory_items` (every
inventory stacked, with an `inventory` column and one `field_<column>` per inventory column).

### Labguru

```yaml
- name: labguru
  type: labguru
  options:
    url: https://my.labguru.com
    token: env:LABGURU_TOKEN
    collections: [antibodies, plasmids, cell_lines, my_custom_collection]
```

Tables: `labguru_projects`, `labguru_experiments`, and one per collection. Unknown collection names are
skipped with a note.

### Revvity Signals Notebook

```yaml
- name: signals
  type: signals
  options:
    url: https://mycompany.signalsnotebook.com   # your tenant's address
    api_key: env:SIGNALS_API_KEY                 # admin: System Configuration > System Settings > API Key
    types: [experiment, sample, request]
```

Tables: `signals_entities_<type>` with template fields as `field_<name>`.

### CDD Vault

```yaml
- name: cdd
  type: cdd_vault
  options:
    api_key: env:CDD_VAULT_TOKEN
    vault_id: 1234
    protocols: [Cell viability CTG 72h]   # optional: names or ids; otherwise the first max_protocols (25)
```

Tables: `cdd_protocols`, `cdd_readout_definitions`, `cdd_protocol_data` (long: one row per readout
value with readout name and unit) and `cdd_protocol_rows` (wide: one row per readout row, one column per
readout). Your vault admin must enable API access.

### LabArchives

```yaml
- name: labarchives
  type: labarchives
  options:
    url: https://api.labarchives.com            # or your region's API host
    akid: env:LABARCHIVES_AKID                   # API access key id from LabArchives
    access_password: env:LABARCHIVES_ACCESS_PASSWORD
    uid: env:LABARCHIVES_UID                     # or email + user_token (the external-app password token)
    notebooks: [Kinase screen]                   # optional
    max_pages: 500
```

Tables: `labarchives_notebooks`, `labarchives_pages` (with folder path) and `labarchives_entries` (text of
each entry, HTML removed). Calls are spaced one second apart as LabArchives asks, so a big notebook takes a
few minutes the first time. Attachments aren't downloaded.

### openBIS

```yaml
- name: openbis
  type: openbis
  options:
    url: https://openbis.myinstitute.ch
    token: env:OPENBIS_TOKEN               # personal access token; or user + password
    sample_types: [EXPERIMENTAL_STEP]      # optional filter
```

Tables: `openbis_experiments` and `openbis_samples`, with properties as `field_<code>`.

## How well tested is each connector?

Each connector's tests run against its mock in CI. The mocks follow the vendors' published API docs
and official clients (eLabFTW's OpenAPI spec, RSpace's Python client, SciNote's API docs and source,
pyBIS for openBIS, the LabArchives signing example). We have not yet run them against live accounts. The
places most likely to need a tweak on first contact with a real server are:

- **Signals Notebook**: the entity listing parameters (`includeTypes`, `page[offset]`) aren't in
  Revvity's public guide. Check your tenant's Swagger page if a type comes back empty.
- **CDD Vault**: the shape of readout values in protocol data (plain value or an object with `value`).
  Both are handled.
- **Labguru**: list responses are read as plain arrays or `{data: [...]}`.

If a connector misreads your data, the fix is usually one line. Please open an issue with the error
from `bioharness check` (it never includes your key).

## Security

- Credentials are read from environment variables, never written to provenance, caches or error messages.
- The HTTP client has no PUT, PATCH or DELETE, and refuses any POST except openBIS's search methods
  (JSON-RPC uses POST for reads). Tests check this.
- The API connectors don't need DuckDB's network access. Queries and plots only ever read the local Parquet
  copy, inside the usual sandbox.
- Use a read-only key where the system offers one (eLabFTW, Signals, CDD all do), so even a bug can't write.

## Adding a system

Subclass `ElnConnector` in `src/bioharness/data/eln/`, register it with `@register("name")`, implement
`fetch()` to return `{table: DataFrame}`, and `mock_handler()` to serve a few records in the vendor's
format. Add it to `tests/test_eln.py`. The base class handles caching, credentials, views and notes.
