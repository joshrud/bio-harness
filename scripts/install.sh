#!/usr/bin/env sh
# One-command setup for bio-harness on macOS / Linux (Windows: use WSL).
#
#   Try the demo:
#     curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh -s -- --demo
#   Try the multi-domain showcase (clinical, GWAS, proteomics, single-cell, microbiome, flow, assays, PK):
#     curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh -s -- --demo --dataset showcase
#   Set up the folder you're in (uses ./data, or pass --data PATH):
#     curl -LsSf https://raw.githubusercontent.com/joshrud/bio-harness/main/scripts/install.sh | sh
#
# What it does: installs uv (Python package manager) if missing, installs the
# `bioharness` command, installs opencode if missing, then runs
# `bioharness demo` or `bioharness init` with any extra arguments you pass.
# Installs the latest release from PyPI, falling back to GitHub main if it isn't on PyPI.
# Set BIOHARNESS_SOURCE to install from a branch or local checkout instead.
set -eu

SOURCE="${BIOHARNESS_SOURCE:-}"
MODE="init"
if [ "${1:-}" = "--demo" ]; then MODE="demo"; shift; fi

say() { printf '\033[1m==>\033[0m %s\n' "$*"; }

if ! command -v uv >/dev/null 2>&1; then
  say "Installing uv (https://docs.astral.sh/uv/)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  PATH="$HOME/.local/bin:$PATH"; export PATH
fi

if [ -n "$SOURCE" ]; then
  say "Installing bio-harness from $SOURCE"
  uv tool install --force --python ">=3.11" "$SOURCE"
else
  say "Installing bio-harness"
  uv tool install --force --python ">=3.11" bioharness 2>/dev/null \
    || uv tool install --force --python ">=3.11" "git+https://github.com/joshrud/bio-harness"
fi
PATH="$(uv tool dir --bin):$PATH"; export PATH

if ! command -v opencode >/dev/null 2>&1; then
  if [ "${BIOHARNESS_SKIP_OPENCODE:-}" = "1" ]; then
    say "Skipping opencode install (BIOHARNESS_SKIP_OPENCODE=1)"
  else
    say "Installing opencode (https://opencode.ai)"
    curl -fsSL https://opencode.ai/install | bash
  fi
fi

say "Running: bioharness $MODE $*"
bioharness "$MODE" "$@"

say "Done. If 'bioharness' isn't found in a new terminal, run: uv tool update-shell"
