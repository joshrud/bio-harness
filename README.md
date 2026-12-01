# bio-harness

A harness that lets researchers connect their own database in minutes, so an LLM can see it, and then type plain-English requests like *"make a boxplot of IL6 expression by treatment group"* to get correct, reproducible figures.

**Status:** planning. Start with the landscape review: [docs/landscape.md](docs/landscape.md).

## Planned shape

- A set of MCP servers (`data`, `plot`, `provenance`, `stats`) that work with any MCP client (Claude Desktop / Claude Code, Jupyter AI, LibreChat, Open WebUI).
- Local-first; optional self-hosted web deployment via Docker Compose.
- Every figure ships with its query, script, environment and data hash so it can be rerun without the LLM.
