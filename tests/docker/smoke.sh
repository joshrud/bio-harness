#!/usr/bin/env bash
# Smoke test for the bio-harness image: opencode, a self-hosted model endpoint and the MCP servers
# working together with no internet. A stand-in model asks for list_tables; the test passes when the
# tool runs and its result comes back.   Usage: tests/docker/smoke.sh [image]
set -euo pipefail
IMAGE="${1:-bio-harness:test}"
HERE="$(cd "$(dirname "$0")" && pwd)"
NET="bioharness-smoke-$$"
WS="$(mktemp -d)"
cleanup() { docker rm -f "$NET-llm" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; rm -rf "$WS" 2>/dev/null || true; }
trap cleanup EXIT

docker network create --internal "$NET" >/dev/null
docker run -d --name "$NET-llm" --network "$NET" --network-alias fakellm -v "$HERE:/t:ro" \
  --entrypoint python "$IMAGE" /t/fake_llm.py 9999 >/dev/null
out=$(docker run --rm --network "$NET" -v "$WS:/workspace" \
  -e BIOHARNESS_DEMO=synthetic -e BIOHARNESS_MODEL=fake-model -e BIOHARNESS_LLM_URL=http://fakellm:9999/v1 \
  -e OPENCODE_DISABLE_MODELS_FETCH=1 "$IMAGE" run --format json "what tables are there?")
echo "$out" | grep -q '"tool":"bioharness-data_list_tables"' || { echo "FAIL: list_tables was not called"; echo "$out"; exit 1; }
echo "$out" | grep -q 'TOOL RESULT: Project: bioharness-demo' || { echo "FAIL: no tool result"; echo "$out"; exit 1; }
[ "$(stat -c %u "$WS/harness.yaml")" = "$(stat -c %u "$WS")" ] || { echo "FAIL: harness.yaml not owned by folder owner"; exit 1; }
echo "smoke test passed"
