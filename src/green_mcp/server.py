"""Green MCP Server — exposes energy measurement over the Model Context Protocol.

Run standalone: `green-mcp` (stdio transport). Mount from any MCP client, e.g.
Claude Code .mcp.json:
    {"mcpServers": {"green": {"command": "green-mcp"}}}
"""

from mcp.server.fastmcp import FastMCP

from green_mcp import engine
from green_mcp.power.detect import describe_host
from green_mcp.tokens import observer

mcp = FastMCP(
    "green",
    instructions=(
        "Energy measurement tools backed by real CPU telemetry (AMD uProf package power). "
        "Numbers are measurements, not estimates. Energy comparisons are only meaningful "
        "between functionally equivalent programs — verify equivalence before comparing."
    ),
)


@mcp.tool()
def measure_energy(command: str, repeats: int = 3, idle_seconds: int = 10) -> dict:
    """Measure the electrical energy (joules) a shell command consumes while running.

    Methodology: samples CPU package power at 100 ms during the run, subtracts a separately
    measured idle baseline, repeats the run (default 3x) and reports mean/stdev/CV.
    Use absolute paths; wrap any path containing spaces in double quotes. Expect
    ~(idle_seconds + repeats x runtime) of wall time.
    """
    return engine.measure_energy(command, repeats=repeats, idle_seconds=idle_seconds)


@mcp.tool()
def compare_energy(command_a: str, command_b: str, repeats: int = 3, idle_seconds: int = 10) -> dict:
    """Measure two commands and report which consumes less energy and by what margin.

    Only meaningful if both commands are functionally equivalent (same outputs for the
    same inputs) — verify that separately before drawing conclusions.
    """
    return engine.compare_energy(command_a, command_b, repeats=repeats, idle_seconds=idle_seconds)


@mcp.tool()
def energy_backend_info() -> dict:
    """Report whether energy measurement is available on this host and which backend would
    be used. Call this before measure_energy to know if the energy axis works here — on a
    machine with no reachable CPU power sensor it returns energy_available: false, and you
    should rely on the token axis (or say energy can't be measured) rather than estimate."""
    return describe_host()


@mcp.tool()
def verify_equivalence(command_a: str, command_b: str, stdin_inputs: list[str] | None = None) -> dict:
    """Run two commands and compare stdout + exit code. The gate before any energy/token comparison.

    With no stdin_inputs it's a single-input smoke test. Pass stdin_inputs (a list of strings fed to
    each program's stdin) to run an input BATTERY — all inputs must match. Stronger evidence still
    comes from running the project's own test suite.
    """
    return engine.verify_equivalence(command_a, command_b, stdin_inputs=stdin_inputs)


@mcp.tool()
def measure_tokens(
    command: str,
    upstream: str = "https://api.anthropic.com",
    base_url_env: str = "ANTHROPIC_BASE_URL",
) -> dict:
    """Measure how many LLM tokens a program consumes when it runs (works on any machine — no
    special hardware). The program must read `base_url_env` for its LLM endpoint (most SDKs do);
    we point that at a non-blocking counting proxy forwarding to `upstream`, run the program, and
    report real provider `usage` (input/output/total tokens, call count). For a non-Anthropic
    target, pass its provider's base-url env var and upstream (e.g. OPENAI_BASE_URL,
    https://api.openai.com). If llm_calls is 0, the target didn't route through base_url_env.
    """
    return observer.measure_tokens(command, upstream=upstream, base_url_env=base_url_env)


@mcp.tool()
def compare_tokens(
    command_a: str,
    command_b: str,
    upstream: str = "https://api.anthropic.com",
    base_url_env: str = "ANTHROPIC_BASE_URL",
) -> dict:
    """Measure two programs' token use and report which uses fewer, by how much. Only meaningful
    if both produce acceptable equivalent results — verify that separately (fewer tokens with worse
    answers is not a win)."""
    return observer.compare_tokens(command_a, command_b, upstream=upstream, base_url_env=base_url_env)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
