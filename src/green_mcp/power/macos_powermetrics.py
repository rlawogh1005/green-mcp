"""macOS powermetrics power backend (DEC-024).

UNVERIFIED: written against powermetrics' documented output but not run on a Mac (the dev
machine is Windows). Parsing is unit-tested with synthetic output; only the live invocation
is unverified.

powermetrics is Apple's built-in power sampler (Intel and Apple Silicon). It reports CPU
package power as a "CPU Power: N mW" line per sample. It REQUIRES root — the MCP server must
run as root or with passwordless sudo for this domain; available() reflects that.

    sudo powermetrics --samplers cpu_power -i <interval_ms> -n <count>
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time

from green_mcp.parser import PowerTrace, make_sampled_trace
from green_mcp.power.base import BackendUnavailable

INTERVAL_MS = 100
# "CPU Power: 1234 mW"  (also matches "Combined Power", "Package Power" variants seen across versions)
_POWER_RE = re.compile(r"(?:CPU|Combined|Package)\s+Power:\s*([\d.]+)\s*mW", re.IGNORECASE)


def parse_powermetrics(text: str) -> list[float]:
    """Extract per-sample CPU package power (watts) from powermetrics text output (pure — unit-tested)."""
    return [float(m) / 1000.0 for m in _POWER_RE.findall(text)]


def _can_sudo_noninteractive() -> bool:
    if os.geteuid() == 0:  # type: ignore[attr-defined]  # macOS/Linux only
        return True
    try:
        r = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class MacPowermetricsBackend:
    name = "macos-powermetrics"
    verified = False  # flip to True only after validation on a real Mac

    def available(self) -> bool:
        import platform

        if platform.system() != "Darwin":
            return False
        if shutil.which("powermetrics") is None:
            return False
        return _can_sudo_noninteractive()

    def _powermetrics_cmd(self, count: int) -> list[str]:
        cmd = ["powermetrics", "--samplers", "cpu_power", "-i", str(INTERVAL_MS), "-n", str(count)]
        if os.geteuid() != 0:  # type: ignore[attr-defined]
            cmd = ["sudo", "-n", *cmd]
        return cmd

    def _fixed_window(self, count: int) -> list[float]:
        """Idle path: sample N times, no concurrent workload."""
        proc = subprocess.run(self._powermetrics_cmd(count), capture_output=True, text=True, timeout=600)
        watts = parse_powermetrics(proc.stdout)
        if not watts:
            raise BackendUnavailable(
                f"powermetrics produced no power samples (exit {proc.returncode}): {proc.stderr[-300:]!r}"
            )
        return watts

    def _trace(self, watts: list[float], duration_s: float) -> PowerTrace:
        # powermetrics gives no per-sample timestamps, so spacing is ASSUMED uniform and rescaled
        # to the measured wall duration. Honest only if the sampler emits at its nominal interval;
        # if it stalls/bunches under load the integral is mis-attributed (documented limitation).
        n = len(watts)
        times = [duration_s * i / (n - 1) for i in range(n)] if n > 1 else [0.0, duration_s]
        if n < 2:
            watts = watts * 2 if watts else [0.0, 0.0]
        return make_sampled_trace(watts, times)

    def sample(self, *, seconds: int | None = None, command: list[str] | None = None) -> PowerTrace:
        if seconds is not None:
            count = max(int(seconds * 1000 / INTERVAL_MS), 2)
            watts = self._fixed_window(count)
            return self._trace(watts, count * INTERVAL_MS / 1000)

        # Command path: powermetrics must sample CONCURRENTLY with the workload, not before
        # or after. Start it in the background with a large count, run the workload, then stop
        # powermetrics and keep the samples collected during the run.
        large_count = int(600 * 1000 / INTERVAL_MS)
        meter = subprocess.Popen(
            self._powermetrics_cmd(large_count), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        started = time.perf_counter()
        try:
            work = subprocess.Popen(command, stdin=subprocess.DEVNULL)
            work.wait(timeout=600)
        finally:
            duration = time.perf_counter() - started
            meter.terminate()
            try:
                out, _ = meter.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                meter.kill()
                out, _ = meter.communicate()
        watts = parse_powermetrics(out or "")
        if not watts:
            raise BackendUnavailable("powermetrics collected no samples during the workload")
        return self._trace(watts, duration)
