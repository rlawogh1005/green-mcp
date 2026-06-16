"""The power-backend interface every hardware implementation satisfies.

A backend does exactly one thing: run a command (or idle for N seconds) while sampling
CPU package power, and return a PowerTrace. Everything else — idle subtraction, repeats,
net energy, equivalence — is the caller's job, so it's written once regardless of hardware.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from green_mcp.parser import PowerTrace


class BackendUnavailable(RuntimeError):
    """Raised by a backend that exists for this platform but can't run right now
    (tool missing, permission denied). Detection should prefer available() to catching this."""


@runtime_checkable
class PowerBackend(Protocol):
    #: short stable id, e.g. "amd-uprof", "linux-rapl"
    name: str

    #: True if this backend can actually measure on the current host right now.
    #: Cheap to call — used by the detector to pick a backend.
    def available(self) -> bool: ...

    #: Sample package power for `seconds` of idle, or while `command` (argv) runs.
    #: Exactly one of (seconds, command) is given. Returns a PowerTrace or raises
    #: BackendUnavailable / MeasurementError.
    def sample(self, *, seconds: int | None = None, command: list[str] | None = None) -> PowerTrace: ...

    #: True once this backend has been validated on real hardware of its target class.
    #: Unverified backends still run, but callers must label their numbers accordingly.
    verified: bool
