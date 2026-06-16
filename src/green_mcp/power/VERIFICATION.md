# Power backend verification checklist

A backend ships `verified=False` until someone runs this on real hardware of its class and
flips the flag. Until then its energy numbers are labeled provisional. "Measure, never estimate"
applies to our own measurement code too — we don't claim a backend works until it's proven on metal.

## What's already verified

- **amd-uprof** (`verified=True`) — validated on Ryzen 7 8845HS / Windows 11, 2026-06-13:
  load 14.97 W mean @ CV 0.1%, ~440 J @ CV 0.6% across 3 runs. See DEC-013.

## To verify a backend (linux-rapl, macos-powermetrics, future)

On a real machine of that class, with the repo installed:

1. **Detection**: `python -c "from green_mcp.power.detect import describe_host, json; print(describe_host())"`
   — confirm `backend` is the expected name and `energy_available` is true.
2. **Idle sanity**: measure idle for 10 s; mean watts should be a plausible idle figure for the
   chip (single-digit to low-tens of watts), not zero, not absurd.
3. **Load sanity + stability**: run a known fixed-work CPU burn (e.g. `sum(range(N))` sized to
   ~5-10 s) three times via `measure_energy`. Net joules should be clearly above idle and the
   run-to-run CV should be ≲10%. Cross-check the order of magnitude against the chip's TDP × time.
4. **Equivalence-neutral check**: a no-op vs a busy loop should differ in net energy in the
   expected direction.
5. If all pass, set `verified = True` on that backend class and record a dated decision (like
   DEC-013) with the actual numbers. If anything is off (units, wraparound, wrong domain), fix
   the pure helper first — it has unit tests — then re-run.

## Backend-specific notes

- **linux-rapl**: reads `/sys/class/powercap/intel-rapl:N/energy_uj` (covers AMD Zen too on
  kernel ≥5.11). `energy_uj` may be root-only on some distros — if `available()` returns false on
  a RAPL-capable box, check read permission. Watch the counter wraparound correction.
- **macos-powermetrics**: needs root / passwordless sudo. Confirm the power line label matches
  (`CPU Power:` vs `Combined Power:` vs `Package Power:` varies by macOS version / chip) — the
  parser handles the known variants; add others to `_POWER_RE` if a new one appears.
