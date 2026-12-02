# bio-harness-serve (a shared server for a lab or institution)

bio-harness-serve puts the bio-harness tools behind [LibreChat](https://www.librechat.ai), an open-source
multi-user chat app. People sign in with your institution's accounts, pick from the models you configure,
and ask questions of the shared data. Figures appear inline in the chat, and every figure and analysis is
saved with its SQL, data snapshot and script in the shared project folder.

![A figure made through bio-harness-serve, shown inline in LibreChat](img/serve-librechat.png)

| | bio-harness | bio-harness-serve |
|---|---|---|
| For | one scientist | a lab, core facility or institution |
| Interface | opencode (browser or terminal) | LibreChat in the browser |
| Sign-in | none, or one password | email, OpenID Connect, SAML or LDAP, with roles |
| Models | the scientist's own key or local model | one list set by the admin; keys never reach users |
| Data | their project folder | one shared project folder and databases |
| Install | installer script, or the `bio-harness` image | `serve/compose.yaml` |

Both use the same `bioharness` package and MCP servers.

## How it fits together

```
browser ──> LibreChat (sign-on, chats, model list) ──> cloud model API or Ollama/vLLM
                 │  MCP over HTTP (internal network only)
                 ├── bioharness-data         read-only SQL over the shared data
                 ├── bioharness-plot         figures
                 ├── bioharness-stats        analyses
                 └── bioharness-provenance   run history
             all four mount the shared project folder (data/, harness.yaml, bioharness_runs/)
```

A one-shot `setup` container prepares the project folder and writes LibreChat's `librechat.yaml` from your
settings: one "Bio analyst" entry per model, each carrying the analyst instructions and the four servers.
Users can only pick those entries (`modelSpecs.enforce`), so everyone gets the same tools and instructions.
MongoDB stores accounts and chats.

## Quick start

```bash
git clone https://github.com/joshrud/bio-harness && cd bio-harness/serve
cp .env.example .env      # set BIOHARNESS_MODELS and the key(s) it needs; BIOHARNESS_DEMO=showcase to try it
docker compose up -d
```

Open <http://localhost:3080> and create an account: **the first account becomes the admin**. Then set up
sign-on (below) and turn off email registration.

Put data in `serve/project/data/` (or set `BIOHARNESS_PROJECT`) and restart with `docker compose restart`.

## Models

`BIOHARNESS_MODELS` is a comma-separated list; the first is the default. Change it and run
`docker compose up -d` again to regenerate the list.

- Cloud: `provider/model` with the key in `.env`. Built in: `anthropic`, `openai`, `google` (`GOOGLE_KEY`),
  `amazon-bedrock` (`BEDROCK_AWS_*`), and the OpenAI-compatible `openrouter`, `groq`, `mistral`,
  `togetherai`, `fireworks-ai`, `deepseek`, `xai`, `huggingface`, `nvidia`.
- Self-hosted, shared by everyone:
  `docker compose -f compose.yaml -f compose.ollama.yaml up -d` (Ollama; set `OLLAMA_MODEL`, and uncomment
  the GPU block on a GPU host), or `-f compose.vllm.yaml` (vLLM on NVIDIA GPUs; set `VLLM_MODEL`).
- A model server you already run (a GPU box, a vLLM cluster, a LiteLLM gateway in front of Azure):
  `BIOHARNESS_LLM_URL=http://host:8000/v1`, its model names in `BIOHARNESS_MODELS`, and
  `BIOHARNESS_LLM_KEY_ENV` naming the variable that holds its key.
- Mixing is fine: `BIOHARNESS_MODELS=anthropic/claude-sonnet-5-5,qwen3:14b` with the Ollama overlay offers both.

See [models.md](models.md) for what to know about local models (tool calling, context size).

## Sign-on

All settings are in `serve/.env.example`:

- **OpenID Connect** (Microsoft Entra ID, Okta, Google Workspace, Keycloak, Auth0, Ping): register the
  redirect URI `<DOMAIN_SERVER>/oauth/openid/callback`, set `OPENID_ISSUER`, `OPENID_CLIENT_ID`,
  `OPENID_CLIENT_SECRET`, `OPENID_SESSION_SECRET`, and `ALLOW_SOCIAL_LOGIN=true`,
  `ALLOW_SOCIAL_REGISTRATION=true`. `OPENID_REQUIRED_ROLE` limits access to a group;
  `OPENID_ADMIN_ROLE` makes a group admins.
- **SAML 2.0** (Shibboleth/InCommon, ADFS): `SAML_ENTRY_POINT`, `SAML_ISSUER`, `SAML_CERT`.
- **LDAP / Active Directory**: `LDAP_URL`, `LDAP_USER_SEARCH_BASE`, `LDAP_BIND_DN`, `LDAP_BIND_CREDENTIALS`.

Then set `ALLOW_REGISTRATION=false` so accounts only come from your identity provider. LibreChat's own
documentation covers each provider in detail.

## Going to production

- **TLS**: keep `BIOHARNESS_BIND=127.0.0.1` and put a reverse proxy (Caddy, nginx, your load balancer) in
  front with HTTPS; set `DOMAIN_CLIENT` and `DOMAIN_SERVER` to the public address.
- **Secrets**: LibreChat generates its encryption and session secrets on first start and keeps them in the
  `librechat-data` volume. Back that volume up, or set `CREDS_KEY`, `CREDS_IV`, `JWT_SECRET`,
  `JWT_REFRESH_SECRET` yourself.
- **Backups**: `mongodb-data` (accounts and chats) and the project folder (`bioharness_runs/` holds every
  figure's provenance).
- **Data access is shared**: everyone who can sign in sees the same tables, so connect only data all of
  them may see, use `mask_columns` in `harness.yaml` for identifiers, and use read-only database accounts.
  Per-user data permissions are not built yet.
- **Customising LibreChat**: the generated config is regenerated on each start. To own it, copy it out
  (`docker compose run --rm setup bioharness librechat-config > librechat.yaml`), edit, and mount your file
  at `/config/librechat.yaml` on the `librechat` service in a `compose.override.yaml`.
- Pin `BIOHARNESS_VERSION` and `LIBRECHAT_VERSION` in `.env` so upgrades happen when you choose.

## What was tested

The stack was run with a stand-in model on a machine without internet access: the setup container wrote
the config, LibreChat connected to all four servers (23 tools), an account signed in, the "Bio analyst"
model ran `make_plot`, and the figure appeared inline (screenshot above). Sign-on against a real identity
provider and real cloud or GPU models have not been tested yet.
