"""Which language model opencode uses: a cloud provider, or a model you host yourself.

opencode ships a catalog of ~300 providers (from models.dev) and picks one up as soon as its credential
is in the environment, so a cloud model needs nothing here beyond choosing ``provider/model``. A
self-hosted model (Ollama, vLLM, LM Studio, llama.cpp, TGI, LiteLLM...) is registered as an
OpenAI-compatible provider called ``local``.
"""

from __future__ import annotations

import os
from typing import Any

LOCAL_PROVIDER = "local"

# The providers most labs ask about, with the environment variables opencode reads for each (from the
# catalog bundled with opencode 1.19). Any other catalog provider works the same way: set its key and
# pick `provider/model`. `opencode models <provider>` lists the model ids.
CLOUD_PROVIDERS: list[dict[str, Any]] = [
    {"id": "anthropic", "name": "Anthropic (Claude)", "env": ["ANTHROPIC_API_KEY"]},
    {"id": "openai", "name": "OpenAI", "env": ["OPENAI_API_KEY"]},
    {"id": "google", "name": "Google Gemini API", "env": ["GEMINI_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY", "GOOGLE_API_KEY"]},
    {"id": "amazon-bedrock", "name": "Amazon Bedrock", "env": ["AWS_BEARER_TOKEN_BEDROCK", "AWS_ACCESS_KEY_ID", "AWS_PROFILE"],
     "note": "also set AWS_REGION"},
    {"id": "google-vertex", "name": "Google Vertex AI", "env": ["GOOGLE_APPLICATION_CREDENTIALS"],
     "note": "also set GOOGLE_CLOUD_PROJECT and GOOGLE_VERTEX_LOCATION"},
    {"id": "azure", "name": "Azure OpenAI / AI Foundry", "env": ["AZURE_API_KEY"], "note": "also set AZURE_RESOURCE_NAME"},
    {"id": "openrouter", "name": "OpenRouter (many vendors, one key)", "env": ["OPENROUTER_API_KEY"]},
    {"id": "mistral", "name": "Mistral", "env": ["MISTRAL_API_KEY"]},
    {"id": "groq", "name": "Groq", "env": ["GROQ_API_KEY"]},
    {"id": "togetherai", "name": "Together AI", "env": ["TOGETHER_API_KEY"]},
    {"id": "fireworks-ai", "name": "Fireworks AI", "env": ["FIREWORKS_API_KEY"]},
    {"id": "deepseek", "name": "DeepSeek", "env": ["DEEPSEEK_API_KEY"]},
    {"id": "xai", "name": "xAI (Grok)", "env": ["XAI_API_KEY"]},
    {"id": "huggingface", "name": "Hugging Face Inference Providers", "env": ["HF_TOKEN"]},
    {"id": "nvidia", "name": "NVIDIA NIM", "env": ["NVIDIA_API_KEY"]},
    {"id": "databricks", "name": "Databricks", "env": ["DATABRICKS_TOKEN"], "note": "also set DATABRICKS_HOST"},
    {"id": "github-copilot", "name": "GitHub Copilot", "env": ["GITHUB_TOKEN"]},
    {"id": "ollama-cloud", "name": "Ollama Cloud", "env": ["OLLAMA_API_KEY"]},
]


def opencode_model_config(model: str, url: str | None = None, key_env: str | None = None,
                          context: int | None = None) -> dict[str, Any]:
    """The opencode.json fragment that selects a model.

    Cloud: ``model`` is ``provider/model`` from opencode's catalog. Self-hosted: ``model`` is the name the
    server knows (e.g. ``qwen3:14b`` for Ollama) and ``url`` its OpenAI-compatible base URL ending in /v1.
    """
    if not url:
        if "/" not in model:
            raise ValueError(f"cloud models are written provider/model (e.g. anthropic/claude-sonnet-5-5), got {model!r}")
        return {"model": model}
    entry: dict[str, Any] = {"name": model, "tool_call": True}
    if context:
        entry["limit"] = {"context": int(context), "output": min(8192, int(context) // 4)}
    return {
        "model": f"{LOCAL_PROVIDER}/{model}",
        "small_model": f"{LOCAL_PROVIDER}/{model}",
        "provider": {
            LOCAL_PROVIDER: {
                "name": "Self-hosted model",
                "npm": "@ai-sdk/openai-compatible",
                "options": {
                    "baseURL": url.rstrip("/"),
                    # Most local servers ignore the key, but the client library wants one.
                    "apiKey": f"{{env:{key_env}}}" if key_env else "not-needed",
                },
                "models": {model: entry},
            }
        },
    }


def providers_with_keys(environ: dict[str, str] | None = None) -> list[str]:
    env = os.environ if environ is None else environ
    return [p["name"] for p in CLOUD_PROVIDERS if any(env.get(v) for v in p["env"])]


def describe(current: str | None, environ: dict[str, str] | None = None) -> str:
    lines = [f"Model: {current or 'not set (opencode will ask you to pick one with /models)'}"]
    found = providers_with_keys(environ)
    lines.append("Cloud credentials found for: " + (", ".join(found) if found else "none"))
    if not found and not (current or "").startswith(LOCAL_PROVIDER + "/"):
        lines.append("  Set one provider's key (e.g. ANTHROPIC_API_KEY) or point at a self-hosted model with --url.")
    return "\n".join(lines)


def provider_table() -> str:
    rows = ["provider id      | name | credential env vars"]
    for p in CLOUD_PROVIDERS:
        rows.append(f"{p['id']:<16} | {p['name']} | {' or '.join(p['env'])}" + (f" ({p['note']})" if p.get("note") else ""))
    rows.append("local            | your own server (Ollama, vLLM, LM Studio, llama.cpp...) | bioharness model NAME --url http://HOST:PORT/v1")
    return "\n".join(rows)
