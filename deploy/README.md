# Green harness — distribution kit

Mount the Green measurement tools into any MCP-capable IDE/agent, and (optionally) drop the Green
knowledge into a project so its generated code is low-resource from the start.

The kit has two parts (see North Star / DEC-016):
1. **Green MCP server** — the measuring hands. Standalone, stdlib + `mcp` only (no Claude Agent SDK).
2. **Green.md + green/** — the knowledge: how to diagnose energy/token waste and refactor with proof.

## 0. Requirements

**No server to host** — your IDE launches `green-mcp` as a local stdio subprocess. No cloud, no
account, no LLM key for the server itself.

- **Always:** Python 3.10+.
- **Energy tools** need a power-sensor backend on the host: Windows+AMD → install **AMD uProf**
  (separate, driver-based, admin to install); Linux → `/sys/class/powercap` (RAPL; root-only on some
  distros); macOS → built-in `powermetrics` (**needs root/sudo**). In a **VM/container (Docker/CI)**
  there's no sensor passthrough → energy is unavailable; the token axis still works.
- **Token tools** need the target program to read its LLM endpoint from an env var
  (`ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` / …) so it routes through the proxy — and they trigger
  the target's **real, billed** API calls.
- **Bundled agent** (optional `[agent]` extra) needs Anthropic credentials; the server does not.

## 1. Install the server

```sh
pipx install green-mcp          # recommended (isolated); provides the `green-mcp` command
# or:  pip install green-mcp
```

This installs **only** the MCP server's deps (`mcp`). The bundled agent (Claude Agent SDK) is the
optional `green-mcp[agent]` extra — you do NOT need it to mount the tools in an IDE.

Verify: `green-mcp` should start a stdio MCP server (Ctrl-C to exit).

## 2. Mount it in your IDE

Copy the matching snippet (each names the server `green`):

| IDE | File | Snippet |
|---|---|---|
| Claude Code | project `.mcp.json` | [`claude-code.mcp.json`](claude-code.mcp.json) |
| Cursor | `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global) | [`cursor.mcp.json`](cursor.mcp.json) |
| OpenAI Codex | `~/.codex/config.toml` (or `codex mcp add green -- green-mcp`) | [`codex.config.toml`](codex.config.toml) |
| Google Antigravity | `~/.gemini/config/mcp_config.json` | [`antigravity.mcp_config.json`](antigravity.mcp_config.json) |

## 3. (Optional) Add the knowledge to a project

Copy `Green.md` and the `green/` folder into the target project and reference them from its agent
instructions (e.g. CLAUDE.md / .cursorrules), so the agent diagnoses and refactors by the Green
procedure, not by guesswork. The knowledge is what turns "it has measurement tools" into "it
measures, diagnoses, and proves."

## Tools you get

- `measure_energy(command)` / `compare_energy(a, b)` — CPU **package energy** (joules), via a
  hardware backend chosen for the host (AMD uProf / Linux RAPL / macOS powermetrics).
- `measure_tokens(command)` / `compare_tokens(a, b)` — the target program's LLM **token usage**
  (input/output/cache/reasoning), provider-neutral, non-blocking.
- `verify_equivalence(a, b)` — the gate before any comparison.
- `energy_backend_info()` — whether energy can be measured on this host, and which backend.

## Graceful degradation (read this)

- **Token tools work on every machine** (no special hardware).
- **Energy tools need a power sensor backend.** On a machine with no reachable sensor (a VM, a
  locked-down box, or an unsupported platform) `energy_backend_info()` reports
  `energy_available: false` and `measure_energy` errors instead of estimating. Use the token axis
  there, or say energy can't be measured — never estimate joules.

## Honest scope (per the project's "measure, never estimate" rule)

- Energy is **CPU package energy** (+DRAM on RAPL), not carbon, not whole-system. Don't generalize
  a package-energy win to system or carbon.
- Numbers from **different backends are not comparable** to each other.
- Only the **AMD/uProf** backend has been validated for repeatability on real hardware; the Linux
  and macOS backends are written and unit-tested but `verified=false` until run on that hardware,
  and no backend has yet been cross-validated against a wall power meter (accuracy anchor pending).
- The token measurer has so far been validated against a local fake upstream, not a live provider.
