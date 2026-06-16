"""Parse AMD uProf timechart.csv into a power trace.

PowerTrace carries an AUTHORITATIVE energy value, not a reconstruction. Two PhD reviews
(2026-06-16) flagged the old `mean_watts x duration` form as a lossy estimator: for a backend
exposing a cumulative energy counter (RAPL) it threw away the exact hardware integral, and even
for sampled backends a flat mean ignores unequal sample spacing. Now:
- uProf integrates its samples TRAPEZOIDALLY against the CSV's real timestamps
- powermetrics has no per-sample timestamps, so it integrates against ASSUMED-uniform spacing
  (rescaled to the measured wall duration) — honest only if the sampler emits at its nominal rate
- counter backends (RAPL) set energy_joules directly from the counter delta (see linux_rapl.py)
The watts series is kept for diagnostics and run-to-run variation only — never to derive energy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class PowerTrace:
    watts: list[float]          # per-sample package power (diagnostic / variation only)
    times_s: list[float]        # sample timestamps, monotonic, len == len(watts)
    energy_joules: float        # AUTHORITATIVE energy over the trace

    @property
    def duration_s(self) -> float:
        return self.times_s[-1] - self.times_s[0]

    @property
    def mean_watts(self) -> float:
        """Derived FROM the authoritative energy (energy / duration), not the other way around."""
        d = self.duration_s
        return self.energy_joules / d if d > 0 else 0.0


def trapezoid_energy(watts: list[float], times_s: list[float]) -> float:
    """Integrate a sampled power signal to energy (J) using the actual sample spacing.
    Trapezoidal rule with real timestamps — honest under the jittered spacing that
    time.sleep() / sampler scheduling produce.

    Raises on a non-monotonic timestamp (dt < 0): a backwards step (NTP correction, midnight
    wrap, corrupted log) would silently corrupt the integral, so we refuse to estimate through it.
    A duplicate timestamp (dt == 0) is a zero-width interval and contributes nothing — skipped."""
    if len(watts) < 2:
        raise ValueError("need >= 2 samples to integrate")
    e = 0.0
    for i in range(1, len(watts)):
        dt = times_s[i] - times_s[i - 1]
        if dt < 0:
            raise ValueError(f"non-monotonic timestamps at sample {i} (dt={dt}); cannot integrate")
        if dt == 0:
            continue
        e += (watts[i] + watts[i - 1]) / 2.0 * dt
    return e


def make_sampled_trace(watts: list[float], times_s: list[float]) -> PowerTrace:
    """Build a PowerTrace for a sampled backend (energy = trapezoidal integral)."""
    return PowerTrace(watts=watts, times_s=times_s, energy_joules=trapezoid_energy(watts, times_s))


def _timestamp_to_seconds(stamp: str) -> float:
    h, m, s, ms = (int(p) for p in stamp.strip().split(":"))
    return h * 3600 + m * 60 + s + ms / 1000


def parse_timechart(path: str | Path) -> PowerTrace:
    """Parse uProf timechart.csv into a trapezoidally-integrated PowerTrace."""
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()

    header_idx = next(
        (i for i, line in enumerate(lines) if line.startswith("RecordId")), None
    )
    if header_idx is None:
        raise ValueError(f"no RecordId table in {path}")

    header = [h.strip() for h in lines[header_idx].split(",")]
    try:
        power_col = next(i for i, h in enumerate(header) if "package-power" in h)
    except StopIteration:
        raise ValueError(f"no package-power column in {path}") from None
    ts_col = next((i for i, h in enumerate(header) if "timestamp" in h.lower()), 1)

    watts: list[float] = []
    times: list[float] = []
    for line in lines[header_idx + 1:]:
        parts = line.split(",")
        if len(parts) <= power_col or not parts[0].strip().isdigit():
            continue
        try:
            watts.append(float(parts[power_col]))
            times.append(_timestamp_to_seconds(parts[ts_col]))
        except (ValueError, IndexError):
            continue

    if len(watts) < 5:
        raise ValueError(
            f"too few power samples ({len(watts)}) in {path} — the workload likely ran "
            "under ~0.5 s, below the sampling floor. Scale its fixed work up and measure again."
        )
    duration = times[-1] - times[0]
    if duration <= 0:
        # Honest failure rather than fabricating a duration from the sample count (which would
        # turn a measurement into an estimate). uProf timestamps are wall-clock; a run crossing
        # midnight or with broken timestamps lands here.
        raise ValueError(
            f"non-monotonic/zero duration in {path} (first={times[0]}, last={times[-1]}); "
            "cannot integrate energy. Re-measure (avoid a run crossing midnight)."
        )
    return make_sampled_trace(watts, times)


def find_timechart(output_dir: str | Path) -> Path:
    """uProf writes timechart.csv directly, or into a timestamped subdir on reruns."""
    candidates = list(Path(output_dir).rglob("timechart.csv"))
    if not candidates:
        raise FileNotFoundError(f"no timechart.csv under {output_dir}")
    return max(candidates, key=lambda p: p.stat().st_mtime)
