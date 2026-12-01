# Using bio-harness from other MCP clients

The three servers are plain MCP servers (stdio by default), so any MCP client can use them. Print the
config for your project with `bioharness mcp-config <client>`.

## opencode (default)

`bioharness init` writes `opencode.json` and `.opencode/agents/bio-analyst.md` into the project. If an
`opencode.json` already exists, the bio-harness servers are merged into it.

## Claude Code

```bash
bioharness init --client claude-code      # writes .mcp.json
claude
```

You can paste the "How to work" and "Rules" sections of
`src/bioharness/integrations/opencode/bio-analyst.md` into your `CLAUDE.md` for the same behaviour.

## Claude Desktop, Cursor and others

```bash
bioharness mcp-config claude-desktop
```

Paste the `mcpServers` block into the client's config (Claude Desktop: Settings > Developer > Edit Config).

## Shared web deployment

Each server can also run over streamable HTTP:

```bash
bioharness serve data --transport http --port 8765
```

There's no authentication on this endpoint yet, so bind it to localhost or put it behind your lab's
reverse proxy and SSO. A Docker Compose bundle with LibreChat/Open WebUI is on the roadmap
([landscape.md](landscape.md), section 6).
