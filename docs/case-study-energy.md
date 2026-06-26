# Measured case study — energy axis

A worked example showing the full rigor on a real, both-measurable refactor (not a toy that
collapses below the measurement floor). Measured on the dev machine (AMD Ryzen 7 8845HS, Windows
11, AMD uProf backend) on 2026-06-19.

## The refactor (taxonomy #2 — interpreter overhead)

A ubiquitous pattern: summing a large sequence with a manual Python accumulation loop, refactored
to the C-level builtin. Same result, O(n) both ways; the builtin eliminates ~150M per-element
bytecode dispatches.

```python
# original                          # green
N = 150_000_000                     N = 150_000_000
total = 0                           print(sum(range(N)))
for i in range(N):
    total += i
print(total)
```

## Procedure (the gate, then the measurement)

1. `verify_equivalence` → **equivalent: true** (identical stdout + exit code).
2. `compare_energy` (3 repeats each, idle bracketed before/after, idle uncertainty folded into the
   test's standard error):

| version | net energy | CV |
|---|---|---|
| original (manual loop) | **89.4 J** | 6.6% |
| green (`sum(range)`) | **34.0 J** | 2.33% |

**Verdict: green is lower, statistically significant** — Welch t-test p = 0.0018 (below the Šidák
2-look boundary α = 0.0253) and effect 62.0% (well above the 5% practical floor). No auto-escalation
needed. Mean difference 55.4 J, standard error 5.96 J (idle uncertainty included).

## Why this is a credible measurement

- **Both versions stayed above the ~0.5 s sampling floor**, so both have real measured numbers — no
  "below floor / bounded" estimate on either side.
- **Functional equivalence was verified first** — the comparison is between programs that produce the
  same output.
- **The verdict is a real statistical test** with the dominant (idle-baseline) uncertainty inside the
  standard error, not a heuristic.
- Energy is **CPU package energy** on one backend — not carbon, not comparable across backends (per
  the project's scope rule).

This is the methodology that three rounds of expert review (Green SE + Control Engineering) converged
on at A−; see DEC-028/029/030.
