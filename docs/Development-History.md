# Green Agent — Development-Process Specification

A single narrative of how this project went from an empty directory to a published, expert-reviewed
MCP server. It complements the atomic records: every "DEC-NNN" here points to the full rationale in
[Decisions.md](Decisions.md); the current state is in [Status.md](Status.md).

## 1. What was built

A pluggable **MCP server** (`green-mcp`, on PyPI) that measures two efficiency axes of a program and
refactors it to be cheaper while preserving behavior:

- **CPU energy** (joules) from real hardware telemetry — AMD uProf / Linux RAPL / macOS
  powermetrics, chosen automatically for the host.
- **LLM tokens** consumed by a target program — provider-neutral, non-blocking.

Defining principle throughout: **measure, never estimate.**

## 2. Working method (applied to every step)

The project ran on a fixed loop, enforced by the session harness:

> scope (Status "Now") → build/verify with tests → honesty check ("measured or estimated?") →
> expert review for anything correctness-critical → sync docs (Decisions/Status/Debt) → commit.

Two standing user directives shaped it: the **four guiding questions** (does the tool fit the
essence? is it essential? too complex? necessary for the goal? — DEC-008) and **no-shared-context
communication** (define terms, no bare labels). A running honesty discipline produced several
recorded *negative* results rather than spin.

## 3. The journey, phase by phase

### Phase 0 — Development harness (M0)
Before any code: a spec system (North Star, AGENTS, Navigator, and `docs/` state files) whose sole
job is session-to-session continuity — a new session can reconstruct what's in progress, what debt
exists, and what's next. DEC-001/002/007.

### Phase 1 — Foundation decisions (M1)
Python + Claude Agent SDK (DEC-009). Power measurement chosen as Windows-native, driver-based, and
**measured not estimated** — WSL2 empirically ruled out (no powercap/MSR), CodeCarbon rejected (it
*estimates* from TDP on Windows/AMD). First analysis target: Python. DEC-010/011/012.

### Phase 2 — Measurement spike (the gate for everything)
Verified on the dev machine (Ryzen 7 8845HS) that AMD uProf reads package power with **CV 0.1%** on
a fixed workload; LibreHardwareMonitor rejected (read 0 W). This anchored the whole product on a
proven sensor. DEC-013.

### Phase 3 — Agent scaffold + conversational loop (M2)
`src/green_mcp` + `src/green_agent` with a hard rule: the Claude Agent SDK is confined to one module
(DEC-014) so it can be swapped later. Read-only tool surface first. DEC-015.

### Phase 4 — Green MCP server (the reframe)
Key insight: since the model and runtime are rented, **building the agent = building the harness**
(MCP server + knowledge). So the server became the product's heart (DEC-016). Shipped
`measure_energy` / `compare_energy` / `verify_equivalence`; debugged four integration bugs
(missing COMPUTERNAME, console-less parent, headless permission hang, cp949 encoding). DEC-017.

### Phase 5 — Knowledge + refactoring
`Green.md`: a diagnosis taxonomy and a measure→diagnose→refactor→verify-equivalence→re-measure
procedure. The agent gained workspace-confined write access and ablation switches. Demonstrated a
73% saving, correctly diagnosed and honestly reported (including "below instrument floor" when a
fix was too fast to measure). DEC-018/019.

### Phase 6 — Ablation v1 (an honest negative result)
Ran a 4-condition experiment to measure the value of tools vs knowledge. The infrastructure worked,
but the experiment **failed to discriminate** — the tasks were too easy, so all conditions saturated
below the measurement floor. Recorded as a negative result and debt, not spun. DEC-020.

### Phase 7 — Token axis (a second Green axis)
Reframed to two efficiency axes: a token in a datacenter is real energy. Built a **non-blocking,
provider-neutral** token measurer — the target routes its LLM calls through a local proxy that
forwards immediately and counts `usage` off the delivery path (a token's count is path-independent,
so latency can't corrupt it — the opposite of energy). Green.md split into a router + per-axis files
so a power task doesn't load token advice. DEC-021/022/026.

### Phase 8 — Pluggable power backends
Generalized power measurement into hardware-specific backends with host detection (DEC-024): AMD
uProf (verified), Linux RAPL and macOS powermetrics (written + unit-tested, `verified=False` until
run on real hardware). Energy now "travels" to any host with a backend. DEC-025.

### Phase 9 — First code review (B−) and fixes
An independent review found real bugs concentrated in the token proxy (a docstring claiming
streaming it didn't do, gzip responses silently counted as 0 tokens, a post-delivery counting race,
a comparison that called noise a saving). All fixed. DEC-027.

### Phase 10 — Two PhD reviews and a methodology overhaul (the core hardening)
Green Software Engineering + Control Engineering reviews (both C+) converged on the same root
flaws. The measurement methodology was rebuilt:
- energy taken from the **authoritative hardware integral** (RAPL counter delta / trapezoidal),
  not `mean_power × duration`;
- the comparison became a **Welch t-test** with the **idle-baseline uncertainty folded into the
  standard error** (a new pure-stdlib `stats.py`, verified against scipy to machine precision);
- net energy **signed** (removed a clamp that biased near-zero readings), idle **bracketed +
  repeated**, DRAM domain added, cache/reasoning tokens captured, `psys` double-count fixed;
- claims corrected: we measure **CPU package energy**, not carbon; tokens are a cost/usage proxy.
Three review rounds took it **C+ → B/B+ → A−, CONVERGED**. DEC-028/029/030.

### Phase 11 — Distribution kit
Made the server installable standalone (core deps = `mcp`; the SDK is an optional extra), verified
by installing the wheel in a clean venv. Mount configs for Claude Code / Cursor / Codex /
Antigravity (formats verified from each IDE's docs). DEC-031.

### Phase 12 — Publishing + Phase-1 hardening
Adopted git (reversing the earlier no-git decision), scanned clean and did a pre-public cleanup
(untracked dev artifacts, anonymized the username), then **published to GitHub + PyPI** (`green-mcp`
0.1.0, install-from-PyPI verified). Hardened the release: MCP registry manifest (`server.json`), and
a **measured real-code case study — 62% energy saving, both versions above the floor,
equivalence-gated, Welch p=0.0018** ([case-study-energy.md](case-study-energy.md)). DEC-032/033/034.

## 4. Current state

| Capability | Status |
|---|---|
| Install from PyPI (`pip install green-mcp`) | ✅ verified |
| Token measurement (any machine) | ✅ (fake-upstream verified; real-provider pending, D-5) |
| Energy measurement, AMD + Windows + uProf | ✅ hardware-verified |
| Energy, Linux RAPL / macOS powermetrics | ⚠️ written + unit-tested, unverified on metal |
| Energy in VM / Docker / CI | ❌ no sensor passthrough (by nature) |
| Statistical rigor of the verdict | ✅ A−, scipy-cross-checked twice |
| Measured real-code case study | ✅ 62% saving |
| MCP registry listing | ⏳ manifest ready; publish needs user GitHub login |
| Wall-meter accuracy cross-validation | ❌ needs a physical power meter |

## 5. Remaining work (prioritized)

1. **Harden the release** (mostly done): real-provider token check (D-5), registry publish.
2. **Broaden hardware validation** (needs equipment): verify Linux/macOS backends, cross-validate
   against a wall power meter.
3. **Deepen the product**: autonomous mode, static/dynamic analysis axes, own runtime (replace the
   SDK — the DEC-014 seam makes this affordable), a discriminating ablation v2 (D-3).

## 6. What this project is really a record of

A measurement tool built to its own standard — "measure, never estimate" — applied recursively:
to the code it analyzes, to its own accuracy claims (three expert reviews, cross-checked against
scipy), and to its own status reporting (negative results and validation gaps recorded, not hidden).
