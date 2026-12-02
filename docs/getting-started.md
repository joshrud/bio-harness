# Getting started

## 1. Install

```bash
curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh -s -- --demo
```

The script installs [uv](https://docs.astral.sh/uv/) if needed, then installs `bioharness` as a uv tool
(Python 3.11+ is fetched automatically), installs [opencode](https://opencode.ai) if needed, and runs
`bioharness demo`. Leave off `-s -- --demo` to run `bioharness init` in the current folder instead. Any
extra arguments are passed through, e.g. `sh -s -- --data ~/lab/qpcr.csv`.

Manual install, if you prefer:

```bash
uv tool install git+https://github.com/joshrud/bio-harness
npm i -g opencode-ai      # or see https://opencode.ai for other installers
```

## 2. Connect a model

```bash
export ANTHROPIC_API_KEY=...                         # or OPENAI_API_KEY, GEMINI_API_KEY, Bedrock/Vertex/Azure...
bioharness model anthropic/claude-sonnet-5-5
# or a model on your own machine (Ollama, vLLM, LM Studio...):
bioharness model qwen3:14b --url http://localhost:11434/v1
```

`opencode auth login` also works and stores the key for you. Bedrock, Vertex or Azure are the usual route
for institutional agreements; a local model keeps data offline, but smaller local models are noticeably
worse at writing SQL and choosing plot parameters. Details: [models.md](models.md).

## 3. Point it at your data

```bash
cd my-project
bioharness init              # uses ./data and any data files in this folder
bioharness check             # shows every table the assistant will see, with row counts
```

Open `harness.yaml` and fill in the drafted `dictionary` (what each table is, units, what group codes mean)
and a couple of `examples`. See [harness-yaml.md](harness-yaml.md).

## 4. Ask

```bash
opencode
```

The `bio-analyst` agent is the default (switch agents with Tab). Ask in plain English. The agent looks at
your schema, writes the SQL, picks a figure template, checks the figure and the n per group, and tells you
where the files are.

## 5. Find, share and rerun figures

```bash
bioharness runs                       # recent figures
bioharness rerun <run id>             # re-render from the stored data; compares hashes
bioharness rerun <run id> --requery   # also re-run the SQL to see if the source data changed
bioharness audit --since 7d           # every operation this week: who, what, which tables, outcome
```

Each `bioharness_runs/<run id>/` folder holds `figure.png/.svg`, `data.parquet` (+ `data.csv`),
`query.sql`, `script.py`, `requirements.txt`, `meta.json` and a `README.md`. Send the folder (or ask the
assistant to export a zip) to a collaborator: `python script.py` regenerates the figure without bio-harness
or an AI.
