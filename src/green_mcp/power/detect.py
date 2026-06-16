"""Pick the right power backend for this host (DEC-024).

Registry order matters only for ties; in practice at most one backend is available per host.
Add a backend by importing its class and appending it to _REGISTRY. The detector never
constructs an unavailable backend's measurement — it only calls the cheap available() probe.
"""

from __future__ import annotations

from green_mcp.power.amd_uprof import AmdUprofBackend
from green_mcp.power.base import PowerBackend
from green_mcp.power.linux_rapl import LinuxRaplBackend
from green_mcp.power.macos_powermetrics import MacPowermetricsBackend

# Each backend's available() gates by platform, so at most one matches a given host.
# AMD/uProf is verified; the others are written but verified=False until validated on
# real hardware of their class (their numbers are labeled provisional until then).
_REGISTRY: list[PowerBackend] = [
    AmdUprofBackend(),
    LinuxRaplBackend(),
    MacPowermetricsBackend(),
]


def detect_backend() -> PowerBackend | None:
    """Return the first backend that can measure on this host, or None.

    None means no power sensor is reachable here (VM, locked-down machine, unsupported
    platform) — the energy axis is simply unavailable, and callers should say so rather
    than estimate."""
    for backend in _REGISTRY:
        try:
            if backend.available():
                return backend
        except Exception:
            continue
    return None


def describe_host() -> dict:
    """What the detector sees — useful for diagnostics and for telling the user why the
    energy axis is or isn't available on their machine."""
    import platform

    backend = detect_backend()
    return {
        "os": platform.system(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "backend": backend.name if backend else None,
        "backend_verified": backend.verified if backend else None,
        "energy_available": backend is not None,
    }
