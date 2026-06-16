# green/energy.md — Power/Energy axis

> Load this for tasks about a program's electrical energy use. Instruments: the green MCP server
> (`measure_energy`, `compare_energy`, `verify_equivalence`), backed by real CPU telemetry
> (AMD uProf package power). Shared principles and the refactor procedure live in the router
> ([Green.md](../Green.md)); this file is the energy-specific taxonomy and notes.

## Energy first principle

**Energy = average power × time.** On CPU-bound code, energy is roughly proportional to the work
the CPU performs: fewer instructions executed → less energy. Most energy refactoring is therefore
work elimination, and most performance wins are also energy wins.

## What we measure, and what we do NOT (scope honesty)

- Measured: **CPU package energy** (the integral the hardware reports), + DRAM on the RAPL backend.
- NOT measured: GPU/iGPU, VRM/PSU/cooling losses, the rest of the system. A package-energy win is
  not automatically a system-energy or carbon win — e.g. offloading work to a discrete GPU can
  *lower* package joules while raising total energy. Don't generalize beyond the package boundary.
- We report **energy (joules)**, not carbon. Carbon = energy × grid carbon intensity + embodied
  carbon (the SCI model); we don't have grid data, so any carbon figure would be an estimate — say
  so if you ever give one.
- Numbers from different backends (uProf vs RAPL vs powermetrics) measure slightly different domains
  and are **not comparable** to each other. Compare only within one backend on one machine.

## Diagnosis taxonomy — where energy hides, and why

Ordered by typical impact. For each: the principle that explains it, and what to look for.

### 1. Algorithmic complexity (largest wins live here)
**Principle:** energy scales with operations executed; a complexity-class change beats any
constant-factor tuning. **Look for:** nested loops over the same data (O(n²) where sorting or
hashing gives O(n log n)/O(n)), membership tests on a `list` inside a loop (O(n) each — a `set`
is O(1)), repeated linear scans that one index/dict would eliminate.

### 2. Interpreter overhead (dominant in CPython hot loops)
**Principle:** each Python bytecode dispatch costs ~100× a native instruction. Work delegated to
C-implemented code (builtins, comprehensions' inner machinery, `sum`/`max`/`map`, numpy, stdlib
algorithms) eliminates that dispatch. **Look for:** hot pure-Python `for` loops doing arithmetic
or string ops element-by-element; hand-rolled versions of `sum()`, `any()`, `sorted()`,
`str.join()`; row-at-a-time processing of numeric arrays.

### 3. Redundant computation
**Principle:** the cheapest instruction is the one never executed. **Look for:** loop-invariant
expressions computed inside the loop, repeated identical calls (missing memoization/caching),
recomputing what could be carried incrementally, eager computation of values used only in rare
branches (compute lazily).

### 4. Data-structure and memory behavior
**Principle:** the memory hierarchy is an energy hierarchy — a DRAM access costs orders of
magnitude more energy than a register op; copies are work. **Look for:** quadratic string/list
building (`s += piece` in a loop → collect + `"".join`), unnecessary intermediate lists/copies
(slices where views/iterators suffice, `list(...)` wrapping for a single pass), wrong container
for the access pattern, data layouts that defeat locality.

### 5. I/O and waiting patterns
**Principle:** I/O round-trips have fixed costs — batching amortizes them; and waiting should be
idle, not busy (an idle CPU drops to a low-power state; a polling loop keeps it burning).
**Look for:** per-item reads/writes/queries inside loops (N+1 patterns), unbuffered small I/O,
busy-wait/polling loops with tiny or zero sleeps, serialization (JSON/pickle) of large objects in
hot paths, chatty logging inside inner loops.

### 6. Concurrency misuse
**Principle:** parallelism that doesn't reduce total work doesn't reduce energy — it can add
coordination overhead; in Python, threads do not parallelize CPU-bound bytecode (GIL).
**Look for:** thread pools wrapping CPU-bound pure-Python work, lock contention causing spinning,
speculative work that is usually discarded.

## Energy-specific procedure notes

These refine the generic procedure in the router for the power axis:

- **Baseline (step 0):** make the workload fixed-work and runnable as one command. `measure_energy`
  measures the idle baseline with repeats that *bracket* the load (before and after) to average out
  thermal drift, discards a warm-up run, and propagates the idle uncertainty (the dominant noise
  term) into the reported CV. Net energy is **signed** — a refactor that idles the CPU below
  baseline (e.g. busy-wait → sleep) can read negative; that's real, not a bug.
- **Sampling floor:** runs under ~0.5 s yield too few samples to integrate. If a refactor finishes
  under the floor, that's a (great) result you can't put an exact number on — say "below instrument
  floor", and create a measurable intermediate or symmetric scaled copies of BOTH versions if a
  quoted figure is needed.
- **Verdict (real test):** `compare_energy` runs a Welch two-sample t-test on the per-run net
  energies and declares a winner only if it's statistically significant (p<0.05) AND the effect
  exceeds a practical floor (5%). If borderline, it auto-escalates (more repeats) to shrink the
  standard error before ruling. A result within noise is reported as "no measurable difference" —
  never dress noise up as a saving.
- **Stopping rule (the loop):** stop refactoring when no candidate beats the incumbent both
  significantly and practically; re-confirm a declared winner in a fresh measurement before
  accepting it, so the loop can't ratchet on noise.

## Harness mode (writing new code)

Apply the taxonomy proactively: right complexity class first, builtins/vectorized paths for hot
loops, batch I/O, no busy-waiting, no redundant work. Don't micro-optimize cold paths at the cost
of readability — the taxonomy is for paths that run hot or often. When two designs compete on
energy, measure with `compare_energy` instead of arguing.
