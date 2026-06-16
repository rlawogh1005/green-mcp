# Publishing green-mcp

Path B = GitHub + PyPI. The repo is git-initialized with a clean first commit; the wheel builds and
installs standalone. What remains needs YOUR credentials — these are the exact steps, not run
automatically.

Distribution name is **green-mcp** (`green-agent` is taken on PyPI; `green-mcp` is free and matches
the command). Change it in `pyproject.toml` `[project].name` before uploading if you prefer another.

## A. GitHub (do this first — registries and trust depend on it)

1. Create an empty repo on GitHub (no README/license — we already have them), e.g. `green-mcp`.
2. From the project root:
   ```sh
   git remote add origin https://github.com/<you>/green-mcp.git
   git push -u origin main
   ```
3. Set the real copyright holder in `LICENSE` (currently "the Green Agent authors") and the author
   in `pyproject.toml` if you want it on PyPI; commit and push.

## B. PyPI

1. Create accounts on **TestPyPI** (test.pypi.org) and **PyPI** (pypi.org); enable 2FA; mint an API
   token on each.
2. Build (already verified here):
   ```sh
   python -m build            # → dist/green_mcp-0.1.0-{whl,tar.gz}
   ```
3. Rehearse on TestPyPI, then publish:
   ```sh
   pipx run twine upload --repository testpypi dist/*
   pipx run twine upload dist/*          # real PyPI
   ```
4. Verify a clean install:
   ```sh
   pipx install green-mcp && green-mcp   # should start a stdio MCP server
   ```

## C. MCP registries (discoverability — needs the GitHub repo)

Once on PyPI + GitHub, submit to where people find MCP servers (each has its own flow, generally
reading the repo + a server manifest):
- the official MCP server registry / `modelcontextprotocol/servers` directory,
- Cursor's MCP directory, Smithery, mcp.so.

## Before you publish — honest checklist

- [ ] Final name confirmed (or changed) in pyproject.
- [ ] Real copyright holder + author set.
- [ ] Consider landing at least one real-provider token measurement (Debt D-5) and one wall-meter
      energy cross-validation, so README's "validated" claims are stronger than "repeatable on one
      machine". Shipping is fine without them as long as the scope note stays honest.
- [ ] `python -m pytest -q` green (58 tests) on the commit you tag.
