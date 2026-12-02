# Choosing the language model

bio-harness works with a model in the cloud or one you host yourself. The choice is made once per project
(one scientist) or once per server (bio-harness-serve), and can be changed any time.

## Cloud models

opencode ships a catalog of about 300 providers and activates one as soon as its key is in the environment.
Pick a model as `provider/model`:

```bash
export ANTHROPIC_API_KEY=...
bioharness model anthropic/claude-sonnet-5-5      # writes "model" into opencode.json
bioharness model                                   # shows the model and which providers have keys
bioharness model --list                            # the common providers and the variable each needs
opencode models anthropic                          # model ids a provider offers
```

| Provider | id | Key |
|---|---|---|
| Anthropic (Claude) | `anthropic` | `ANTHROPIC_API_KEY` |
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Google Gemini API | `google` | `GEMINI_API_KEY` |
| Google Vertex AI | `google-vertex` | `GOOGLE_APPLICATION_CREDENTIALS` + `GOOGLE_CLOUD_PROJECT` |
| Amazon Bedrock | `amazon-bedrock` | `AWS_BEARER_TOKEN_BEDROCK` or AWS credentials, + `AWS_REGION` |
| Azure OpenAI / AI Foundry | `azure` | `AZURE_API_KEY` + `AZURE_RESOURCE_NAME` |
| OpenRouter (many vendors, one key) | `openrouter` | `OPENROUTER_API_KEY` |
| Mistral, Groq, Together, Fireworks, DeepSeek, xAI | `mistral`, `groq`, `togetherai`, `fireworks-ai`, `deepseek`, `xai` | `<NAME>_API_KEY` |
| Hugging Face Inference Providers | `huggingface` | `HF_TOKEN` |
| NVIDIA NIM, Databricks, GitHub Copilot, Ollama Cloud | `nvidia`, `databricks`, `github-copilot`, `ollama-cloud` | see `bioharness model --list` |

Bedrock, Vertex and Azure are usually the route for institutions with an existing cloud agreement, since
data stays under that agreement. `opencode auth login` (interactive) works too and stores the key in
opencode's own credential file instead of the environment.

## Self-hosted models

Anything with an OpenAI-compatible API works: Ollama, vLLM, LM Studio, llama.cpp's server, TGI, SGLang,
or a gateway such as LiteLLM. Give the model name the server knows and its base URL:

```bash
bioharness model qwen3:14b --url http://localhost:11434/v1          # Ollama
bioharness model Qwen/Qwen3-14B --url http://gpu-box:8000/v1 --key-env VLLM_KEY --context 32768
```

This registers a provider called `local` in `opencode.json`. `bioharness init` and `bioharness demo` take
the same settings as `--model NAME --llm-url URL [--llm-key-env VAR] [--llm-context TOKENS]`.

What to know about local models:

- **Tool calling is required.** Pick a model trained for it, for example Qwen3 (8B and up), gpt-oss, Llama 3.1+
  70B or Mistral Small 3+. Small models get noticeably worse at writing SQL and choosing plot parameters.
- **Context window.** The bio-harness tools and instructions fill a large part of a small context window
  before the first question. Ollama's default context is too small; the compose files set `OLLAMA_CONTEXT_LENGTH=32768`. For a server
  you run yourself, set it to at least 32k.
- **vLLM** needs `--enable-auto-tool-choice` and the `--tool-call-parser` for the model family (`hermes` for
  Qwen, `llama3_json` for Llama 3.x, `openai` for gpt-oss).
- **Macs:** Docker can't use the Apple GPU. Run the Ollama app natively and point at
  `http://host.docker.internal:11434/v1` from a container, or `http://localhost:11434/v1` without one.

## In Docker and on the shared server

- One scientist's container: `BIOHARNESS_MODEL` (plus `BIOHARNESS_LLM_URL` for self-hosted), see [docker.md](docker.md).
- bio-harness-serve: `BIOHARNESS_MODELS`, a comma-separated list everyone can pick from, see [serve.md](serve.md).
