#!/usr/bin/env bash
# Container entrypoint: set up the project in /workspace, choose the model, then start opencode.
#
#   web (default)   opencode's browser UI on port 4096
#   tui             opencode in the terminal (docker run -it ... tui)
#   serve           opencode's headless HTTP API on port 4096
#   run "question"  answer one question non-interactively and exit
#   bioharness ...  any bio-harness command (check, runs, rerun, model --list ...)
# bio-harness-serve (multi-user, see serve/compose.yaml):
#   setup           prepare /workspace and write LibreChat's config to /config/librechat.yaml
#   mcp NAME        run one MCP server (data, plot, stats, provenance) over HTTP on port 8000
#   anything else   run it as a command (e.g. bash)
#
# Environment (all optional):
#   BIOHARNESS_DEMO=synthetic|showcase|pasilla  build a demo project when /workspace has no harness.yaml
#   BIOHARNESS_INIT_ARGS="--data db.sqlite --benchling-tenant acme --add gget"  extra `bioharness init` flags
#   BIOHARNESS_MODEL=anthropic/claude-sonnet-5-5   cloud model (provider/model), needs that provider's key
#   BIOHARNESS_MODEL=qwen3:14b + BIOHARNESS_LLM_URL=http://ollama:11434/v1   self-hosted model
#   BIOHARNESS_LLM_KEY_ENV=VAR, BIOHARNESS_LLM_CONTEXT=32768   self-hosted server's key variable and context size
#   OPENCODE_SERVER_PASSWORD   password for the web UI (user name: opencode)
#   BIOHARNESS_PORT            port for web/serve (default 4096)
set -euo pipefail

W="${BIOHARNESS_WORKSPACE:-/workspace}"
PORT="${BIOHARNESS_PORT:-4096}"
say() { printf '\033[1m[bio-harness]\033[0m %s\n' "$*" >&2; }

# Started as root (the default): run as the owner of the project folder, so files the assistant writes
# belong to you on the host. A folder Docker just created (empty, owned by root) is given to the image's
# `bio` user (uid 1000). `docker run --user UID:GID` skips this.
if [ "$(id -u)" = 0 ] && [ -z "${BIOHARNESS_RUN_AS_ROOT:-}" ]; then
  mkdir -p "$W"
  uid=$(stat -c %u "$W"); gid=$(stat -c %g "$W")
  if [ "$uid" = 0 ] && [ -z "$(ls -A "$W")" ]; then
    chown 1000:1000 "$W"; uid=1000; gid=1000
  fi
  if [ "$uid" != 0 ]; then
    for d in /home/bio /home/bio/.local/share/opencode /home/bio/.cache/opencode /config; do
      [ -d "$d" ] || continue
      [ "$(stat -c %u "$d")" = "$uid" ] || chown -R "$uid:$gid" "$d"
    done
    exec setpriv --reuid="$uid" --regid="$gid" --clear-groups env HOME=/home/bio USER=bio "$0" "$@"
  fi
  export HOME=/home/bio
  say "$W belongs to root and isn't empty, so running as root. Set BIOHARNESS_RUN_AS_ROOT=1 to silence this."
fi

cmd="${1:-web}"
[ $# -gt 0 ] && shift

# Plain commands, and the serve containers' MCP servers (`setup` prepared the project), skip setup.
case "$cmd" in
  bash|sh|opencode|python|python3|uv|uvx) exec "$cmd" "$@" ;;
  mcp)
    [ -f "$W/harness.yaml" ] || { say "no $W/harness.yaml yet: run the setup service first"; exit 1; }
    cd "$W"
    exec bioharness serve "${1:?usage: mcp data|plot|stats|provenance}" --transport http \
      --host 0.0.0.0 --port "${BIOHARNESS_MCP_PORT:-8000}" --config "$W/harness.yaml"
    ;;
esac

mkdir -p "$W"
cd "$W"

# shellcheck disable=SC2206  # word-splitting of BIOHARNESS_INIT_ARGS is intended
init_args=(${BIOHARNESS_INIT_ARGS:-})
model_args=()
if [ "$cmd" = setup ]; then
  init_args+=(--client none)  # LibreChat is the client; its config is written below
elif [ -n "${BIOHARNESS_MODEL:-}" ]; then
  model_args+=(--model "$BIOHARNESS_MODEL")
  [ -n "${BIOHARNESS_LLM_URL:-}" ] && model_args+=(--llm-url "$BIOHARNESS_LLM_URL")
  [ -n "${BIOHARNESS_LLM_KEY_ENV:-}" ] && model_args+=(--llm-key-env "$BIOHARNESS_LLM_KEY_ENV")
  [ -n "${BIOHARNESS_LLM_CONTEXT:-}" ] && model_args+=(--llm-context "$BIOHARNESS_LLM_CONTEXT")
fi

if [ ! -f harness.yaml ] && [ -n "${BIOHARNESS_DEMO:-}" ]; then
  say "Creating the '${BIOHARNESS_DEMO}' demo project in $W"
  bioharness demo "$W" --dataset "$BIOHARNESS_DEMO" "${init_args[@]}" "${model_args[@]}" 2>&1 | sed '/^Next:/,$d' >&2
else
  # First run: detect data in ./data and write harness.yaml. Later runs keep harness.yaml and only
  # refresh opencode.json, so paths and the model always match this container.
  if [ ! -f harness.yaml ]; then
    mkdir -p data
    say "Setting up $W. Put your files in data/ inside your project folder and restart the container;"
    say "databases and ELNs go in harness.yaml or BIOHARNESS_INIT_ARGS (see docs/docker.md)."
  fi
  bioharness init "$W" "${init_args[@]}" "${model_args[@]}" 2>&1 | sed -e '/^Next:/,$d' -e '/^  = keeping/d' >&2
fi

if [ "$cmd" = "bioharness" ]; then
  exec bioharness "$@"
fi

if [ "$cmd" = setup ]; then
  bioharness check --config "$W/harness.yaml" >&2 || say "bioharness check reported a problem (see above)"
  exec bioharness librechat-config --out "${BIOHARNESS_LIBRECHAT_CONFIG:-/config/librechat.yaml}" "$@"
fi

bioharness model --dir "$W" >&2 || true
bioharness check --config "$W/harness.yaml" >/dev/null 2>&1 \
  || say "bioharness check reported a problem; run: docker compose run --rm harness bioharness check"

case "$cmd" in
  web|serve)
    if [ -z "${OPENCODE_SERVER_PASSWORD:-}" ]; then
      say "No OPENCODE_SERVER_PASSWORD set: anyone who can reach port $PORT can use this assistant and your data."
      say "Keep the port bound to 127.0.0.1 (the compose file does) or set a password."
    fi
    say "Open http://localhost:${PORT} in your browser"
    exec opencode "$cmd" --hostname 0.0.0.0 --port "$PORT" "$@"
    ;;
  tui)
    exec opencode "$W" "$@"
    ;;
  run)
    exec opencode run "$@"
    ;;
  *)
    exec "$cmd" "$@"
    ;;
esac
