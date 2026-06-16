"""Bisect which environment difference crashes uProf (exit 0xC0000409) under MCP.

Runs uProf --duration 3 with: (1) full env, (2) the exact default env the MCP
python client gives spawned servers, (3) default env + suspects added back.
"""

import os
import subprocess
import tempfile

from mcp.client.stdio import get_default_environment

UPROF = r"C:\Program Files\AMD\AMDuProf\bin\AMDuProfCLI.exe"


def try_env(label: str, env: dict[str, str]) -> None:
    out = tempfile.mkdtemp(prefix="bisect_")
    proc = subprocess.run(
        [UPROF, "timechart", "--event", "power", "--interval", "100",
         "--duration", "3", "-o", out],
        capture_output=True, text=True, env=env, timeout=60,
    )
    status = "OK" if proc.returncode == 0 else f"CRASH {proc.returncode}"
    print(f"{label:30s} -> {status}")


full = os.environ.copy()
mcp_default = get_default_environment()
print("mcp default env keys:", sorted(mcp_default.keys()))

try_env("full environment", full)
try_env("mcp default environment", dict(mcp_default))

missing = sorted(set(full) - set(mcp_default))
print("missing vs full:", len(missing), "vars")

# add suspects back in groups
suspects = {
    "+TEMP/TMP": ["TEMP", "TMP"],
    "+APPDATA/LOCALAPPDATA": ["APPDATA", "LOCALAPPDATA"],
    "+USERPROFILE/HOME": ["USERPROFILE", "HOMEDRIVE", "HOMEPATH"],
    "+COMPUTERNAME/USERNAME": ["COMPUTERNAME", "USERNAME", "USERDOMAIN"],
    "+PROCESSOR/NUMBER": ["PROCESSOR_ARCHITECTURE", "PROCESSOR_IDENTIFIER",
                          "PROCESSOR_LEVEL", "PROCESSOR_REVISION", "NUMBER_OF_PROCESSORS"],
}
env_acc = dict(mcp_default)
for label, keys in suspects.items():
    for k in keys:
        if k in full:
            env_acc[k] = full[k]
    try_env(f"default {label}", dict(env_acc))
