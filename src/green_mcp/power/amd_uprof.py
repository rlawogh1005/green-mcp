"""AMD uProf power backend — Windows + AMD Ryzen (package power via uProf timechart).

This is the one VERIFIED backend (validated on Ryzen 7 8845HS, 2026-06-13). The operational
quirks (COMPUTERNAME, hidden console, stdin) were debugged in DEC-017 and live here.
"""

from __future__ import annotations

import os
import platform
import subprocess
import tempfile
from pathlib import Path

from green_mcp._util import ENERGY_TIMEOUT_S
from green_mcp.parser import PowerTrace, find_timechart, parse_timechart
from green_mcp.power.base import BackendUnavailable

UPROF_CLI = Path(r"C:\Program Files\AMD\AMDuProf\bin\AMDuProfCLI.exe")
INTERVAL_MS = 100
WORKLOAD_TIMEOUT_S = ENERGY_TIMEOUT_S


def _subprocess_env() -> dict[str, str]:
    """uProf hard-crashes (0xC0000409, no output) if COMPUTERNAME is missing, and MCP
    clients strip it from spawned servers' env (bisected 2026-06-12). Restore it plus the
    Windows basics."""
    env = os.environ.copy()
    env.setdefault("COMPUTERNAME", platform.node() or "LOCALHOST")
    home = env.get("USERPROFILE", "")
    if home:
        env.setdefault("APPDATA", rf"{home}\AppData\Roaming")
        env.setdefault("LOCALAPPDATA", rf"{home}\AppData\Local")
        env.setdefault("TEMP", rf"{home}\AppData\Local\Temp")
        env.setdefault("TMP", env["TEMP"])
    env.setdefault("SYSTEMROOT", r"C:\Windows")
    env.setdefault("SYSTEMDRIVE", "C:")
    return env


class AmdUprofBackend:
    name = "amd-uprof"
    verified = True

    def available(self) -> bool:
        return UPROF_CLI.exists() and platform.system() == "Windows"

    def sample(self, *, seconds: int | None = None, command: list[str] | None = None) -> PowerTrace:
        if not self.available():
            raise BackendUnavailable(
                f"AMD uProf CLI not found at {UPROF_CLI} (or not on Windows)."
            )
        out_dir = Path(tempfile.mkdtemp(prefix="green_uprof_"))
        extra = ["--duration", str(seconds)] if seconds is not None else list(command or [])
        cmd = [
            str(UPROF_CLI), "timechart", "--event", "power",
            "--interval", str(INTERVAL_MS), "-o", str(out_dir), *extra,
        ]
        # Hidden console (CREATE_NO_WINDOW) so a console app behaves under a console-less
        # MCP parent; stdin=DEVNULL so it never blocks on the MCP protocol pipe.
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=WORKLOAD_TIMEOUT_S,
            env=_subprocess_env(), stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode != 0:
            raise BackendUnavailable(
                f"uProf failed (exit {proc.returncode}): "
                f"stderr={proc.stderr[-400:]!r} stdout={proc.stdout[-400:]!r}"
            )
        return parse_timechart(find_timechart(out_dir))
