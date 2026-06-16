"""Small shared helpers for green_mcp (kept here so they can't drift across modules)."""

from __future__ import annotations

import shlex

# Subprocess wall-clock ceilings. Energy runs are short (idle + repeats x workload);
# token runs may include slow LLM round-trips, so they get a longer ceiling.
ENERGY_TIMEOUT_S = 600
TOKEN_TIMEOUT_S = 1200


def split_command(command: str) -> list[str]:
    """Split a command string into argv, Windows-path-safe (posix=False keeps backslashes),
    stripping the quotes shlex leaves on quoted tokens."""
    parts = shlex.split(command, posix=False)
    if not parts:
        raise ValueError("empty command")
    return [p.strip('"') for p in parts]
