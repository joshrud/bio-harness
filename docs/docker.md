# bio-harness in Docker (one scientist)

The `bio-harness` image bundles opencode and the four MCP servers, so nothing else needs installing. It's
for one person working on their own data with their own model. For a shared server with sign-on, see
[serve.md](serve.md).

## Quick start

```bash
mkdir my-project && cd my-project && mkdir data      # put your files in data/
docker run --rm -it --init -p 127.0.0.1:4096:4096 \
  -e ANTHROPIC_API_KEY -e BIOHARNESS_MODEL=anthropic/claude-sonnet-5-5 \
  -v "$PWD":/workspace ghcr.io/joshrud/bio-harness
```

Open <http://localhost:4096> and ask a question. Figures and their provenance land in
`my-project/bioharness_runs/`, owned by you. To try it with example data first, add `-e BIOHARNESS_DEMO=showcase`
(or `synthetic`, `pasilla`) and run it in an empty folder.

Other ways to run the same image:

| Command at the end | What you get |
|---|---|
| *(nothing)* or `web` | opencode's browser UI on port 4096 |
| `tui` (with `-it`) | opencode in the terminal |
| `run "make a volcano plot of drug A"` | one answer, then exit (scripts, CI) |
| `bioharness check`, `bioharness runs`, `bioharness model --list` | bio-harness commands |

## With compose

From a clone of the repository:

```bash
cp .env.example .env            # add a key, pick BIOHARNESS_MODEL, point BIOHARNESS_PROJECT at your folder
docker compose up -d            # http://localhost:4096
docker compose logs -f          # what it set up, and any problems
```

Self-hosted model instead of a cloud one:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml up -d   # Ollama, CPU or NVIDIA GPU, pulls OLLAMA_MODEL
docker compose -f compose.yaml -f compose.vllm.yaml up -d     # vLLM on NVIDIA GPUs
```

or put `COMPOSE_FILE=compose.yaml:compose.ollama.yaml` in `.env` so plain `docker compose up -d` includes it.
On a Mac, run the Ollama app natively instead (Docker can't use the Apple GPU) and set
`BIOHARNESS_MODEL=qwen3:14b` and `BIOHARNESS_LLM_URL=http://host.docker.internal:11434/v1`. More on model
choice in [models.md](models.md).

## Your data, databases and ELNs

- **Files**: put them in `data/` in the project folder and restart the container.
- **Databases and ELNs**: put credentials in `.env` (they reach the container as environment variables) and
  name them in `harness.yaml` as `env:NAME`, so secrets never sit in the project folder. A database on your own
  machine is `host.docker.internal`. First-start flags for `bioharness init` go in `BIOHARNESS_INIT_ARGS`, e.g.
  `--benchling-dsn-env BENCHLING_WAREHOUSE_DSN --add gget`.
- `harness.yaml` is written on the first start and kept afterwards. Edit it to describe your columns; the
  assistant reads it before writing SQL.

## Security

- The compose file binds the port to `127.0.0.1`. Before exposing it, set `OPENCODE_SERVER_PASSWORD`
  (user name `opencode`); without one, anyone who reaches the port can use the assistant and your data.
  For several people, use [bio-harness-serve](serve.md) instead.
- The container runs as the owner of your project folder (an empty folder Docker created is given to uid
  1000). Run as a specific user with `docker run --user UID:GID`.
- Corporate TLS proxy: put its root certificate in `docker/certs/` and rebuild (`docker compose build`).
- Offline or air-gapped: set `OPENCODE_DISABLE_MODELS_FETCH=1` and use a self-hosted model. The image needs
  no internet at runtime; it is smoke-tested on a network with no outside access.

## Building

```bash
docker build -t bio-harness .                    # this image
docker build --target serve -t bio-harness-serve .
tests/docker/smoke.sh bio-harness                # offline end-to-end check with a stand-in model
```

Images for `linux/amd64` and `linux/arm64` are published to `ghcr.io/joshrud/bio-harness` from `main`
(tag `edge`) and from releases (`latest`, `X.Y.Z`).
