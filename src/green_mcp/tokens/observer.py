"""measure_tokens / compare_tokens — run a target program behind the token proxy (DEC-021).

The target opts in by reading an LLM base-url env var; we point that var at the proxy and run the
target. Provider-neutral: name the env var and the real upstream for whatever provider the target
uses (defaults target Anthropic, since that's our ecosystem). Tokens are MEASURED from the
provider's own `usage` records — not estimated.
"""

from __future__ import annotations

import os
import subprocess
from typing import Any

from green_mcp._util import TOKEN_TIMEOUT_S, split_command
from green_mcp.tokens.proxy import TokenProxy

# Common base-url env vars by provider — the proxy is pointed at the named one.
DEFAULT_BASE_URL_ENV = "ANTHROPIC_BASE_URL"
DEFAULT_UPSTREAM = "https://api.anthropic.com"


class TokenMeasurementError(RuntimeError):
    pass


def measure_tokens(
    command: str,
    upstream: str = DEFAULT_UPSTREAM,
    base_url_env: str = DEFAULT_BASE_URL_ENV,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run `command` with its LLM base_url pointed at a counting proxy; return token totals.

    The target must read `base_url_env` for its LLM endpoint (most SDKs do — e.g. ANTHROPIC_BASE_URL,
    OPENAI_BASE_URL). Counts are real provider `usage`, observed non-blockingly. Returns llm_calls,
    input/output/total tokens, plus the target's exit code.

    `upstream` may carry a path prefix — give the endpoint exactly as the provider documents it
    (`https://integrate.api.nvidia.com/v1` for NVIDIA NIM, `https://api.anthropic.com` for
    Anthropic); the proxy re-attaches the prefix to every forwarded request.
    """
    argv = split_command(command)
    with TokenProxy(upstream) as proxy:
        env = os.environ.copy()
        env[base_url_env] = proxy.base_url
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            argv, env=env, capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=TOKEN_TIMEOUT_S,
        )
        # The target has exited, but the proxy counts each call AFTER delivering its response —
        # wait for those to finish so the final call isn't missed.
        proxy.drain()
        totals = proxy.totals()

    return {
        "command": command,
        "upstream": upstream,
        "base_url_env": base_url_env,
        "exit_code": proc.returncode,
        **totals,
        "measured": True,
        "note": "tokens measured from provider usage records via a non-blocking proxy "
                "(includes cache + reasoning tokens); retried HTTP attempts count as separate "
                "calls (real tokens spent). If llm_calls is 0 the target did not route through "
                f"base_url_env ({base_url_env}) — check it reads that variable.",
    }


def compare_tokens(
    command_a: str,
    command_b: str,
    upstream: str = DEFAULT_UPSTREAM,
    base_url_env: str = DEFAULT_BASE_URL_ENV,
) -> dict[str, Any]:
    """Measure two programs' token use and report which is cheaper. Only meaningful if both
    produce acceptable, equivalent RESULTS — verify that separately (cheaper-but-worse is not a win)."""
    a = measure_tokens(command_a, upstream=upstream, base_url_env=base_url_env)
    b = measure_tokens(command_b, upstream=upstream, base_url_env=base_url_env)
    ta, tb = a["total_tokens"], b["total_tokens"]
    winner = "a" if ta < tb else "b" if tb < ta else "tie"
    saving = abs(ta - tb) / max(ta, tb) * 100 if max(ta, tb) > 0 else 0.0
    return {
        "a": a,
        "b": b,
        "verdict": {
            "fewer_tokens": winner,
            "saving_percent": round(saving, 1),
            "note": "verify the two produce acceptable equivalent results before concluding — "
                    "fewer tokens with worse answers is not a win",
        },
    }
