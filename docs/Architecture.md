# Architecture

> Component map for Green Agent. Created at M1 close (2026-06-11); everything here is unbuilt until M2 delivers it.
> Keep this a map, not a fantasy spec — components earn detail only when they exist.

## Stack

- **Language:** Python (DEC-009)
- **Agent framework:** Claude Agent SDK (Claude models only, DEC-004)
- **Platform:** Windows 11 native, AMD Ryzen 7 8845HS (Zen 4)
- **First analysis target:** Python code (DEC-011)

## Components

```
user / task
    │
┌───▼──────────────────────────────┐
│ Agent core (Claude Agent SDK)    │  conversational + autonomous modes
│  - receives code + intent        │
│  - orchestrates measurements     │
│  - acts on the quality result    │
└───┬──────────────┬───────────┬───┘
    │              │           │
┌───▼────────┐ ┌───▼───────┐ ┌─▼─────────────┐
│ Static     │ │ Dynamic   │ │ Power         │
│ analyzer   │ │ analyzer  │ │ measurer      │
└────────────┘ └───────────┘ └───────────────┘
```

### Static analyzer
Runs without executing the target. Initial tools: **ruff** (lint/correctness) and **radon** (complexity). Output: structured findings + metrics.

### Dynamic analyzer
Runs the target and observes. Initial tools: **cProfile** (stdlib profiler) and **psutil** (CPU/memory of the target process). Output: hotspots + resource profile.

### Power measurer
**AMD uProf 5.3.518** (`AMDuProfCLI timechart --event power --interval 100 -o <dir> <program>`), spike-verified on this machine 2026-06-12 (DEC-013). Parses `timechart.csv` (column `socket0-package-power`, plus per-core power). Installed at `C:\Program Files\AMD\AMDuProf`.

Rejected with evidence: LibreHardwareMonitor (all power sensors read 0 on this mobile APU), CodeCarbon (TDP estimation on Windows+AMD, not measurement), Scaphandre Windows driver (Intel MSRs only). See DEC-012/DEC-013.

Measurement methodology (spike-derived):
- Fixed-WORK workloads (never fixed-time): spike showed CV 0.1% on mean power, ~0.6% on energy across runs.
- Energy = mean power × duration from the 100 ms samples.
- Idle baseline is the noisy part (CV ~29%): use longer windows, discard the first (warm-up) run, prefer median.
- Run measured workloads from a **space-free staging directory** (e.g. `C:\ga_spike`) — the project path's space broke child-process argument passing in two different tools during the spike.
- Spike scripts and raw data: `spike/` (kept as reference until the real runner exists).

### Quality assessment
Combines the three axes into one grounded assessment the agent acts on. Shape intentionally undefined until real measurement data exists (M2).

## What this architecture refuses (per the guiding questions)

- No multi-provider LLM abstraction (DEC-004).
- No estimation-based energy numbers (DEC-010).
- No plugin system, no config framework, no abstraction for analyzers until a third analyzer of a kind exists.
