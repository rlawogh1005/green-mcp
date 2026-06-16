"""Linux RAPL power backend — reads the powercap energy counters in /sys (DEC-024).

UNVERIFIED on real hardware (dev machine is Windows; WSL2 exposes no powercap). The
parsing/integration math IS unit-tested with synthetic data; only the sysfs I/O is unverified.

Energy is taken DIRECTLY from the hardware counter, not reconstructed (two PhD reviews,
2026-06-16): RAPL `energy_uj` is a cumulative energy integral computed in silicon. We accumulate
per-interval corrected deltas (which equals last-first when no wrap, and stays correct across
multiple wraps and multiple sockets), and that sum IS the energy. The per-interval watts series is
kept only for diagnostics/variation. Despite the "intel-rapl" name, the kernel (>=5.11) exposes
AMD Zen package energy through the same interface, so one backend covers most Intel AND AMD Linux.

Boundary: package domain(s) + the DRAM domain where present (the memory hierarchy is a real energy
sink — Green SE review). Still excludes GPU and rest-of-system; reported in the scope.
"""

from __future__ import annotations

import glob
import subprocess
import time
from pathlib import Path

from green_mcp.parser import PowerTrace
from green_mcp.power.base import BackendUnavailable

POWERCAP_GLOB = "/sys/class/powercap/intel-rapl:*"
INTERVAL_S = 0.1


def _domain_name(path: Path) -> str:
    try:
        return (path / "name").read_text().strip().lower()
    except OSError:
        return path.name


def is_measured_domain(name: str) -> bool:
    """Which RAPL domains to sum, decided by the domain's `name` (pure — unit-tested).

    Accept package domains and DRAM only. CRUCIALLY reject `psys` (the platform domain): it is a
    SUPERSET already containing package + DRAM + iGPU, so summing it alongside `package-0` roughly
    DOUBLES the energy (Green SE re-review finding). Also reject core/uncore sub-domains, whose
    energy is already inside the package total."""
    name = name.lower()
    return name.startswith("package") or name == "dram"


def _measured_domains() -> list[Path]:
    """All RAPL domains whose `name` says package or dram, anywhere in the powercap tree."""
    found: set[Path] = set()
    for p in glob.glob(POWERCAP_GLOB):
        path = Path(p)
        if is_measured_domain(_domain_name(path)):
            found.add(path)
        # DRAM (and other named domains) can be nested one level under a package dir
        for sub in path.glob("intel-rapl:*"):
            if is_measured_domain(_domain_name(sub)):
                found.add(sub)
    return sorted(found)


def _read_energy_uj(domains: list[Path]) -> list[int]:
    """Per-domain energy readings — kept separate so each counter's wraparound is corrected
    against its OWN range (summing first then correcting is wrong on multi-socket boxes)."""
    return [int((d / "energy_uj").read_text()) for d in domains]


def _max_range_uj(domains: list[Path]) -> list[int]:
    return [int((d / "max_energy_range_uj").read_text()) for d in domains]


def energy_series_to_trace(
    energies_per_domain: list[list[int]], times_s: list[float], max_ranges_uj: list[int]
) -> PowerTrace:
    """Build a PowerTrace from per-domain cumulative energy series (pure — unit-tested).

    Authoritative energy = sum over intervals and domains of each interval's wrap-corrected delta.
    This is the exact counter integral (multi-wrap and multi-socket safe), NOT a re-integration of
    averaged power. The per-interval watts are derived only for the diagnostic series."""
    if not energies_per_domain or len(times_s) < 2:
        raise BackendUnavailable("RAPL produced too few samples")
    n_samples = len(times_s)
    watts: list[float] = []
    total_energy_uj = 0
    for i in range(1, n_samples):
        dt = times_s[i] - times_s[i - 1]
        interval_uj = 0
        for d, series in enumerate(energies_per_domain):
            d_uj = series[i] - series[i - 1]
            if d_uj < 0:  # this domain's counter wrapped
                d_uj += max_ranges_uj[d]
            interval_uj += d_uj
        total_energy_uj += interval_uj
        if dt > 0:
            watts.append(interval_uj / 1e6 / dt)
    if len(watts) < 1:
        raise BackendUnavailable("RAPL produced no usable intervals")
    # Keep the FULL sample timestamps so duration/mean_watts span the whole window; energy is the
    # exact counter delta and is independent of the (diagnostic, N-1) watts series.
    return PowerTrace(watts=watts, times_s=list(times_s), energy_joules=total_energy_uj / 1e6)


class LinuxRaplBackend:
    name = "linux-rapl"
    verified = False  # flip to True only after on-metal validation (power/VERIFICATION.md)

    def available(self) -> bool:
        domains = _measured_domains()
        if not domains:
            return False
        try:  # energy_uj is root-only on some distros — confirm we can actually read it
            _read_energy_uj(domains)
            return True
        except (PermissionError, OSError):
            return False

    def sample(self, *, seconds: int | None = None, command: list[str] | None = None) -> PowerTrace:
        domains = _measured_domains()
        if not domains:
            raise BackendUnavailable("no /sys/class/powercap RAPL domains")
        max_ranges = _max_range_uj(domains)

        per_domain: list[list[int]] = [[] for _ in domains]
        times: list[float] = []

        def tick() -> None:
            for d, reading in enumerate(_read_energy_uj(domains)):
                per_domain[d].append(reading)
            times.append(time.perf_counter())

        proc = None
        if command is not None:
            proc = subprocess.Popen(command, stdin=subprocess.DEVNULL)

        tick()
        if command is not None:
            while proc.poll() is None:
                time.sleep(INTERVAL_S)
                tick()
            tick()
        else:
            end = time.perf_counter() + (seconds or 0)
            while time.perf_counter() < end:
                time.sleep(INTERVAL_S)
                tick()

        return energy_series_to_trace(per_domain, times, max_ranges)
