# Navigator

> The routing index for this repository. One line per document: what it is, when to read it.
> **Rule:** every document in this repository must be listed here. Added, removed, or repurposed a document? Update this file in the same change ([AGENTS.md](AGENTS.md)).

## Core

- [README.md](README.md) — Public repo readme (what the project is, quick start, honest scope). *Read when: orienting a newcomer or before publishing.*
- [LICENSE](LICENSE) — MIT. *Set the real copyright holder before publishing.*
- [CLAUDE.md](CLAUDE.md) — Auto-loaded entry point; forwards to the session protocol. *Read when: never manually — Claude Code loads it for you.*
- [Green.md](Green.md) — **Product deliverable #2 (router):** shared principles + refactor procedure + routes to the per-axis knowledge. *Read when: changing shared judging rules; always loaded into the agent prompt.*
- [green/energy.md](green/energy.md) — Power/energy axis: taxonomy + energy-specific notes. *Read when: a power/energy task or changing energy knowledge.*
- [green/tokens.md](green/tokens.md) — Token/LLM-efficiency axis: taxonomy + token notes. *Read when: a token task or changing token knowledge. (token MCP tools not built yet.)*
- [North Star.md](North%20Star.md) — What Green Agent is and why it exists. *Read when: starting any work, or when scope feels unclear.*
- [AGENTS.md](AGENTS.md) — Working rules and the mandatory session protocol. *Read when: every session start.*
- [Navigator.md](Navigator.md) — This file. *Read when: every session start; you are here.*

## State (docs/)

- [docs/Status.md](docs/Status.md) — What is in progress now, what was last done, what comes next. *Read when: every session start, right after this file.*
- [docs/Roadmap.md](docs/Roadmap.md) — Milestones and future plans. *Read when: planning what to do next, or deciding whether something is in scope yet.*
- [docs/Debt.md](docs/Debt.md) — Ledger of shortcuts and deferred work, with repayment conditions. *Read when: before claiming anything is "done", or when picking up slack time.*
- [docs/Decisions.md](docs/Decisions.md) — Record of decisions and their reasons. *Read when: about to question or revisit why something is the way it is.*
- [docs/Architecture.md](docs/Architecture.md) — Stack and component map (agent core + static/dynamic/power analyzers). *Read when: starting implementation work, or adding/changing a component.*
- [docs/case-study-energy.md](docs/case-study-energy.md) — A worked, MEASURED energy case study (62% saving, both sides above the floor, equivalence-gated, Welch verdict). *Read when: showing the methodology works on real code, or for README/marketing evidence.*
- [docs/Development-History.md](docs/Development-History.md) — The full development-process spec: the phase-by-phase journey (empty dir → published, expert-reviewed package) with decisions and outcomes. *Read when: onboarding to the whole project or reviewing how it evolved.*

## Code

- [pyproject.toml](pyproject.toml) — Package definition, dependencies, entry point (`green-agent`). *Read when: adding dependencies or tooling config.*
- [src/green_agent/core/](src/green_agent/core/) — Agent loop + system prompt. **The only SDK-allowed zone (DEC-014).** *Work here when: changing agent behavior, conversation flow, tool surface.*
- [src/green_agent/analyzers/](src/green_agent/analyzers/) — Static/dynamic/power measurement. **SDK-free zone.** *Work here when: building or changing measurements.*
- [src/green_agent/quality/](src/green_agent/quality/) — Combines measurements into a quality verdict. **SDK-free zone.** *Work here when: defining what "quality" means.*
- [src/green_mcp/](src/green_mcp/) — **Green MCP Server (the product's heart, DEC-016):** energy + token measurement over MCP — parser (authoritative energy integral), engine (methodology: bracketed idle, signed net, Welch verdict), stats (t-test), server (`green-mcp`). Independent of the agent by rule. *Work here when: anything measurement.*
- [src/green_mcp/tokens/](src/green_mcp/tokens/) — **Token axis (DEC-026):** `usage.py` (pure provider-neutral extractor), `proxy.py` (non-blocking counting proxy), `observer.py` (`measure_tokens`/`compare_tokens`). Hardware-free; works anywhere. *Work here when: anything token-measurement.*
- [src/green_mcp/power/](src/green_mcp/power/) — **Pluggable power backends (DEC-024/025):** `base.py` (interface), `detect.py` (host → backend), `amd_uprof.py` (verified), `linux_rapl.py` + `macos_powermetrics.py` (written, unverified), `VERIFICATION.md` (on-metal checklist). *Work here when: adding/verifying hardware support — write the backend, unit-test its pure logic, register it, verify on real hardware before flipping `verified`.*
- [deploy/](deploy/) — **Distribution kit (DEC-031):** per-IDE MCP mount configs (Claude Code/Cursor/Codex/Antigravity), README (install→mount→knowledge), PUBLISHING (PyPI/registry steps). *Read when: mounting the harness in an IDE or publishing.*
- [tests/](tests/) — Pytest suite, including the DEC-014 seam-enforcement test. *Run `.venv\Scripts\python -m pytest -q` before claiming anything works.*
- `spike/`, `experiments/` — **local-only** (gitignored, not in the public repo, DEC-033): measurement-spike and ablation scripts + raw data with machine-specific paths. Findings live in [docs/Decisions.md](docs/Decisions.md); reproducible, not shipped.

## Planned (do not create yet — see Roadmap)

- `docs/Evals.md` — How agent quality is measured. Created in M3, with the evaluation harness.
