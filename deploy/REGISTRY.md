# Listing green-mcp in the official MCP Registry

`server.json` (repo root) is the registry manifest, already filled in for this project
(namespace `io.github.rlawogh1005/green-mcp`, PyPI package `green-mcp`, stdio transport).

Publishing it makes the server discoverable in MCP clients' directories. Steps (needs your
GitHub login — the `io.github.<user>/*` namespace requires GitHub auth):

1. Install the publisher CLI (`mcp-publisher`) — see the registry quickstart:
   https://modelcontextprotocol.io/registry/quickstart
2. From the repo root:
   ```sh
   mcp-publisher login github       # opens GitHub OAuth as rlawogh1005
   mcp-publisher publish            # reads server.json, publishes the listing
   ```
3. On each new release: bump `version` in both `pyproject.toml` and `server.json`, upload to PyPI,
   then `mcp-publisher publish` again.

Other directories (optional, separate flows): Cursor's MCP directory, Smithery, mcp.so — most read
the GitHub repo + this manifest.

> Note: the registry only points clients at the PyPI package; it doesn't host or run anything.
> Discoverability, not execution.
