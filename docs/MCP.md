# MCP server

`agentic-gtm-mcp` exposes five read-only tools: `route_objection`, `get_card`,
`list_categories`, `explain_score`, and `check_claims`. Each description tells
the client to return cards verbatim, never paraphrase legal claims, and ask
the user when the result says clarify. There is no send tool and no write tool.

Install the extra, then the script:

```bash
pip install -e ".[mcp]"
```

The dev extra includes the same `mcp` pin, so the test suite can import the
server. SSE is not a transport. Streamable HTTP refuses any host other than
`127.0.0.1`, `localhost`, or `::1`.

## stdio

Claude Code:

```bash
claude mcp add agentic-gtm -- agentic-gtm-mcp
```

Claude Desktop, in the MCP config:

```json
{
  "mcpServers": {
    "agentic-gtm": {
      "command": "agentic-gtm-mcp"
    }
  }
}
```

## Streamable HTTP

Start the server on loopback, then register the URL. The default path is
`/mcp`.

```bash
agentic-gtm-mcp --transport streamable-http --host 127.0.0.1 --port 8765
claude mcp add --transport http agentic-gtm http://127.0.0.1:8765/mcp
```

`route_objection` returns the same JSON as `ObjectionCopilot.respond` for the
same objection, including an empty `sources` list when the copilot asks for
clarification. `get_card` copies `spoken`, `written`, and `claims` from the
approved card. `check_claims` runs the Claim Firewall and does not send the
draft anywhere.
