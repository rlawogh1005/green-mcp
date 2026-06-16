# Publishing green-agent

The wheel builds cleanly (`python -m build`) and installs standalone. Actually shipping it to the
world needs credentials and git, which this project doesn't have yet (Debt D-1: no git; no PyPI
account configured) — so these are the steps, not done automatically.

## PyPI (so `pipx install green-agent` works for everyone)

1. Pick a final distribution name and confirm it's free on PyPI (`green-agent` may be taken —
   check, and rename in pyproject.toml if needed, e.g. `green-harness` / `green-mcp`).
2. `python -m build` → `dist/*.whl` + `dist/*.tar.gz`.
3. `pipx run twine upload dist/*` with a PyPI API token. Test first on TestPyPI.

## MCP registries (discoverability)

Once on PyPI, list it where users find MCP servers:
- The official MCP server registry / `modelcontextprotocol/servers` directory.
- Cursor's MCP directory, Smithery, mcp.so, etc. (each has its own submission flow; most read a
  repo + a server manifest).

## Before publishing — open items (honest)

- Adopt git (Debt D-1) — a published package without version control is reckless.
- Decide the final name (above).
- Ideally land at least one real-provider token measurement and one wall-meter energy
  cross-validation first, so the README's "validated" claims are stronger than "repeatable on one
  machine" (Debt D-5 and the accuracy-anchor gap).
