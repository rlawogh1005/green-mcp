# Listing green-mcp in the official MCP Registry

`server.json` (repo root) is the registry manifest, already filled in for this project
(namespace `io.github.rlawogh1005/green-mcp`, PyPI package `green-mcp`, stdio transport).

Publishing it makes the server discoverable in MCP clients' directories. Steps (needs your
GitHub login — the `io.github.<user>/*` namespace requires GitHub auth):

> **Ownership marker — the easy step to miss.** The registry proves you own the PyPI package by
> looking for the literal string `mcp-name: io.github.rlawogh1005/green-mcp` in the package README.
> It reads the README **as published on PyPI** (the package description), not the one on GitHub — so
> adding it to the repo is not enough; the marker has to be inside a release you actually uploaded.
> It lives as an HTML comment near the top of `README.md`; keep it there. Without it, `publish`
> fails with "Registry validation failed for package". Per
> https://modelcontextprotocol.io/registry/package-types.

1. Install the publisher CLI. This machine has no `pipx`, Homebrew, or Go, so use the prebuilt
   Windows binary (from the registry quickstart):
   ```powershell
   $arch = if ([System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -eq "Arm64") { "arm64" } else { "amd64" }
   Invoke-WebRequest -Uri "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_windows_$arch.tar.gz" -OutFile "mcp-publisher.tar.gz"
   tar xf mcp-publisher.tar.gz mcp-publisher.exe
   Remove-Item mcp-publisher.tar.gz
   ```
   Leave `mcp-publisher.exe` out of git (it is gitignored) or move it somewhere on PATH.
2. From the repo root:
   ```powershell
   .\mcp-publisher.exe login github    # device-code flow: opens github.com/login/device
   .\mcp-publisher.exe publish         # reads server.json, publishes the listing
   ```
3. Confirm it landed:
   ```powershell
   curl "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.rlawogh1005/green-mcp"
   ```
4. On each new release: bump `version` in both `pyproject.toml` and `server.json`, upload to PyPI,
   then `mcp-publisher publish` again.

Other directories (optional, separate flows): Cursor's MCP directory, Smithery, mcp.so — most read
the GitHub repo + this manifest.

> Note: the registry only points clients at the PyPI package; it doesn't host or run anything.
> Discoverability, not execution.
