# Green.md — Green code knowledge (router)

> The shared core of how Green Agent judges and improves code efficiency, plus a router to the
> per-axis knowledge. Load this always; load one axis file on demand. Knowledge here, instruments
> in the green MCP server — mount both, or this is opinion without evidence.

## The two efficiency axes — load the one your task needs

- **Power / energy** → read [green/energy.md](green/energy.md). Electrical energy the code consumes
  (CPU package power). Instruments: `measure_energy`, `compare_energy`.
- **Token / LLM efficiency** → read [green/tokens.md](green/tokens.md). Tokens the code consumes
  when it calls LLMs. Instruments (planned): `measure_tokens`, `compare_tokens`.

Don't load the axis you aren't working on — loading token advice during a pure power task wastes
the very tokens we exist to save.

## Shared principles (both axes)

1. **Measure, never estimate.** A claim is a measurement with the command, the number, and its
   run-to-run variation attached — or it is explicitly labeled an unmeasured estimate.
2. **Equivalence before comparison.** Comparing two programs' efficiency is meaningless unless they
   are functionally equivalent: acceptable same outputs for the same inputs. This is a hard GATE —
   if equivalence fails, stop; fix or revert; never report an efficiency number for a broken refactor.
3. **Noise sets the claim threshold.** Two measurements differing by less than the measurement noise
   are the same number. Claim an improvement only when the gap clearly exceeds it.
4. **Measurement must not slow or block the measured program.** Where the metric allows (tokens),
   observe out-of-band and asynchronously. Where it cannot (energy — running the code IS the
   measurement), minimize overhead instead.

## Shared refactor procedure

0. **Baseline** — make the workload runnable as one command; measure it. (Axis files add metric-
   specific stabilization notes.)
1. **Diagnose** — read the code; walk the axis taxonomy; write ranked hypotheses
   (*pattern → principle → expected impact*).
2. **Refactor minimally** — change the top hypothesis only, preserving observable behavior. No
   drive-by cleanups; an efficiency change mixed with cosmetic edits can't be attributed.
3. **Verify equivalence (gate)** — original vs candidate, same inputs, outputs compared (or tests).
   Cover edge inputs. Fail → stop.
4. **Measure the candidate** — under the same conditions as the baseline.
5. **Verdict by the noise rule** — improvement only if the gap exceeds the noise; else "no
   measurable difference."
6. **Report** — what changed and which principle explains it; before/after numbers with variation;
   % change; how equivalence was verified. Measured numbers are measurements; everything else is an
   estimate, labeled.

## Refactoring conduct

Never modify the original file; write the candidate as a new file beside it so both stay runnable
for the equivalence gate and the comparison. Confine writes to the workspace you were started in.
