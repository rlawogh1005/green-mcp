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
2. Build. **Delete `dist/` AND `build/` first** — setuptools reuses `build\lib`, so a stale one can
   ship pre-fix code in an otherwise correctly-versioned wheel:
   ```powershell
   Remove-Item -Recurse -Force dist, build -ErrorAction SilentlyContinue
   .venv\Scripts\python -m build            # → dist/green_mcp-<version>-{whl,tar.gz}
   .venv\Scripts\python -m twine check dist/*
   ```
3. Rehearse on TestPyPI, then publish (`pip install twine` into the venv first — this machine has no
   `pipx`, so the `pipx run twine` form in older notes fails with CommandNotFoundException):
   ```powershell
   .venv\Scripts\python -m twine upload --repository testpypi dist/*
   .venv\Scripts\python -m twine upload dist/*          # real PyPI
   ```
   Credentials: username `__token__`, password = the `pypi-…` API token (TestPyPI and PyPI issue
   separate tokens — a PyPI token will not authenticate against TestPyPI).
4. Verify a clean install (venv, since there's no pipx):
   ```powershell
   python -m venv $env:TEMP\gmcp; & $env:TEMP\gmcp\Scripts\pip install green-mcp
   & $env:TEMP\gmcp\Scripts\green-mcp    # stdio MCP server: silence = working; Ctrl+C to stop
   ```

## C. MCP registries (discoverability — needs the GitHub repo)

Once on PyPI + GitHub, submit to where people find MCP servers (each has its own flow, generally
reading the repo + a server manifest):
- the official MCP server registry / `modelcontextprotocol/servers` directory,
- Cursor's MCP directory, Smithery, mcp.so.

## Before you publish — honest checklist

- [ ] Final name confirmed (or changed) in pyproject.
- [ ] Real copyright holder + author set.
- [x] Real-provider token measurement landed 2026-07-27 (NVIDIA NIM, DEC-035). A wall-meter energy
      cross-validation is still outstanding — the README scope note says so.
- [ ] `python -m pytest -q` green (60 tests) on the commit you tag.
- [ ] **Re-publish 0.1.1.** Published 0.1.0 over-reports tokens against every OpenAI-compatible
      provider (cached-token double-count, DEC-035). Rebuild `dist/` before uploading — stale
      `0.1.0` artifacts there will be rejected by PyPI as already-existing files.
