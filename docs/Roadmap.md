# Roadmap

> Milestones for Green Agent. Update when plans change; keep history (mark milestones done, don't delete them).

## M0 — Development harness ✅ (2026-06-11)

Spec system installed: North Star, AGENTS, Navigator, and state documents (Status, Roadmap, Debt, Decisions). Session protocol in force.

## M1 — Foundation decisions ✅ (2026-06-11)

- Implementation language: **Python** + Claude Agent SDK (DEC-009).
- Power measurement: **Windows-native, driver-based MSR reading** (LibreHardwareMonitor first candidate). WSL2 empirically confirmed to expose no powercap/MSR; estimation models rejected (DEC-010).
- First analysis target: **Python code**; initial tools ruff/radon (static), cProfile/psutil (dynamic) (DEC-011).
- `docs/Architecture.md` written and registered in Navigator.md.

## M2 — Runtime harness

- ✅ **Measurement spike (2026-06-12):** uProf verified on the 8845HS — load power CV 0.1% across runs; LHM rejected (all sensors 0 W). Tool locked: AMD uProf (DEC-013). Raw data in `spike/results/`.
- ✅ **Scaffold + conversational loop (2026-06-12):** `src/green_agent/{core,analyzers,quality}`, Claude Agent SDK loop with REPL + one-shot CLI (`green-agent`), read-only tool surface, 4 passing tests incl. DEC-014 seam enforcement, end-to-end smoke verified (DEC-015).
- ✅ **Green MCP Server (2026-06-13)**: `measure_energy` / `compare_energy` over MCP, uProf + spike methodology inside, mounted in our agent and verified end-to-end (12.2 J @ CV 3.81% reported by the agent). Operational hardening documented in DEC-017.
- ✅ **Green.md knowledge layer (2026-06-13)**: taxonomy + procedure + harness-mode rules; embedded in the agent prompt; `verify_equivalence` tool added as the executable equivalence gate. Demonstrated: 72.7% measured saving correctly diagnosed and verdicted (DEC-018).
- ✅ **Refactoring capability + ablation switches (2026-06-13)**: workspace-confined writes, original-preservation rule, `--no-tools`/`--no-knowledge` toggles. Demo: 74.3% measured saving + honest below-floor reporting (DEC-019).
- **Ablation experiment**: 4 conditions x small task suite, externally scored — the core research evidence.
- **Harness kit**: distribution recipe (MCP config + Green.md) for granting other projects low-power code generation.
- Static/dynamic analysis tools join the MCP server later as supporting evidence for diagnosis (existing tools + our interpretation, per user decision).

## The two core remaining axes (DEC-023) — current focus

### Core 1 — Token measurer ✅ (2026-06-16, DEC-026)
- ✅ North Star + Green.md restructured for two axes (power, token); router + green/energy.md + green/tokens.md.
- ✅ Token measurer built: `green_mcp/tokens/` (pure usage extractor, non-blocking proxy, observer), `measure_tokens` / `compare_tokens` MCP tools. Provider-neutral, hardware-free, non-blocking.
- ✅ Verified end-to-end against a local fake upstream (no API cost): 3 calls → 300/75 tokens exact. 34 tests.
- Later: validate against a real provider call; broaden SSE shape coverage; optional OpenTelemetry-signal path for already-instrumented targets.

### Core 2 — Cross-IDE distribution ✅ (2026-06-16, DEC-031)
- ✅ Generalized power backend + host detection (DEC-024); AMD verified, Linux/macOS written + unit-tested (DEC-025).
- ✅ **Standalone packaging**: core deps = `mcp` only, Claude Agent SDK moved to optional `agent` extra; wheel built and verified in a clean venv (`green-mcp` advertises all 6 tools with no SDK present).
- ✅ **Mount configs** for Claude Code / Cursor / Codex / Antigravity (formats verified from each IDE's docs), plus `deploy/README.md` and `deploy/PUBLISHING.md`.
- Remaining (not blocking the kit): publish to PyPI + MCP registries (needs credentials, a final name check, and git — Debt D-1); validate Linux/macOS backends and a real-provider token call on real hardware to harden the "validated" claims.

## M3 — Evaluation harness

- Define what "the agent did well" means, measurably. Write `docs/Evals.md`; register it in Navigator.md.
- Regression set of code samples with known quality characteristics.

## M4 — Operations

- Adopt git (repays Debt D-1).
- Anything needed to run the agent beyond the dev machine.

## M5 — Own agent runtime

- Replace the Claude Agent SDK with our own agent loop / tool execution / context management (DEC-014). The M2 seam (SDK confined to the agent-core module) is what makes this affordable. Scope and timing decided when M2-M3 experience shows what we actually need from a runtime.
