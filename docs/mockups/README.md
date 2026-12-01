# Web UI mock-ups

## Chosen direction: chat first, no code (`chat.html`)

Open `chat.html` for twenty screens of one design: a chat interface with
history, pinned chats and sub-agent threads in the sidebar; figures and tables
returned inside the reply as artifacts and saved to the session; an Activity
button that lists what the agent did and which datasets it read; and a Context
panel. Queries, scripts and lineage stay behind "technical details". Screens
live in `chat/`, built from `assets/chat.js` and `assets/chat.css`.

## First round: twenty broad directions (`index.html`)

Twenty static HTML mock-ups for a possible bio-harness web front end. Each is a
different direction (layout, look and workflow), not a variant of one design.
Open `index.html` in a browser to browse them; arrow keys page through.

They cover several domains and roles on purpose: clinical trials (CDISC ADaM,
survival, forest plots), genetics (GWAS, somatic variants from VCF), microbiome
(16S/Kraken2), proteomics, flow cytometry, plate assays (ELISA, qPCR) and
RNA-seq, for lab researchers, computational biologists, clinical statisticians,
translational scientists and directors.

| # | Direction | Idea |
|---|---|---|
| 01 | Lab notebook | Chat as dated notebook entries; provenance in the margin |
| 02 | Three-pane workbench | Data catalog, conversation, figure inspector |
| 03 | Lineage canvas | Tables flow into queries and figures on a canvas |
| 04 | One prompt | Just the figure and a single command line |
| 05 | Plain-English cells | Notebook cells where the code is a sentence |
| 06 | Figure studio | Design-tool canvas: journal presets, colour-blind previews |
| 07 | Figure wall | Every figure in the org, filterable by domain and status |
| 08 | Setup wizard | Connect data, confirm the data dictionary, ask |
| 09 | Sheet first | Select columns in a grid and ask for a plot |
| 10 | Run history | Figure versions as a branching history with diffs |
| 11 | Manuscript composer | Lettered panels on a journal page, legend drafted |
| 12 | Tiled REPL | Plain-text panes for terminal people |
| 13 | Bench phone | Voice questions from the bench |
| 14 | Side by side | Two candidate figures, keep one |
| 15 | Schema map | Explore tables first; columns suggest plots |
| 16 | Lab channel | Team chat with an analyst member and approvals |
| 17 | Review board | Figure QC from request to sign-off |
| 18 | Lab meeting deck | Slides built one finding at a time |
| 19 | Living report | Write-up whose numbers update with new data |
| 20 | Plate map | Select wells on a 96-well plate and ask |

Figures are drawn in the browser by `assets/bh.js` from sample data (the demo
dataset shapes plus invented clinical, genetics and microbiome examples).
`thumbs/` holds screenshots used by the index.
