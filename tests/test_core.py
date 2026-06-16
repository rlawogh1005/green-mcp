"""Core scaffold tests: prompt content, option wiring, and the DEC-014 seam rule."""

import pathlib

from green_agent.core.prompt import SYSTEM_PROMPT

SRC = pathlib.Path(__file__).parent.parent / "src" / "green_agent"


def test_system_prompt_covers_efficiency_axes():
    # Current axes: power (uProf-backed) and tokens. Static/dynamic remain unbuilt.
    for term in ("power", "uProf", "token", "measurement"):
        assert term.lower() in SYSTEM_PROMPT.lower(), f"missing axis/term: {term}"


def test_system_prompt_embeds_green_knowledge_both_axes():
    """Router + both axis files must ride along in the system prompt."""
    for marker in (
        "Diagnosis taxonomy",          # axis taxonomies present
        "Algorithmic complexity",      # energy axis
        "Interpreter overhead",        # energy axis
        "Bloated context",             # token axis
        "Provider-neutral",            # token axis
        "refactor procedure",          # router
        "Equivalence before comparison",  # shared gate
        "no measurable difference",    # noise rule
    ):
        assert marker.lower() in SYSTEM_PROMPT.lower(), f"missing Green knowledge marker: {marker}"


def test_system_prompt_forbids_fake_measurements():
    assert "never present an estimate as a measurement" in SYSTEM_PROMPT.lower()


def test_build_options_wires_green_mcp():
    from green_agent.core.loop import build_options

    opts = build_options()
    assert {"Read", "Glob", "Grep", "Write", "Edit"}.issubset(set(opts.allowed_tools))
    for tool in ("measure_energy", "compare_energy", "verify_equivalence"):
        assert f"mcp__green__{tool}" in opts.allowed_tools
    assert "green" in opts.mcp_servers
    assert opts.model  # explicit model, never empty
    assert opts.system_prompt == SYSTEM_PROMPT
    assert "Bash" not in opts.allowed_tools  # never general shell


def test_ablation_toggles():
    """DEC-019: the four experimental conditions are reachable via two switches."""
    from green_agent.core.loop import build_options

    bare = build_options(with_tools=False, with_knowledge=False)
    assert bare.mcp_servers == {}
    assert not any(t.startswith("mcp__green") for t in bare.allowed_tools)
    assert "Diagnosis taxonomy" not in bare.system_prompt
    # ablation cleanliness: tool-less conditions never hear about the instruments
    assert "measure_energy" not in bare.system_prompt

    tools_only = build_options(with_tools=True, with_knowledge=False)
    assert "green" in tools_only.mcp_servers
    assert "Diagnosis taxonomy" not in tools_only.system_prompt

    knowledge_only = build_options(with_tools=False, with_knowledge=True)
    assert knowledge_only.mcp_servers == {}
    assert "Diagnosis taxonomy" in knowledge_only.system_prompt


def test_write_policy_confined_to_workspace(tmp_path):
    # Security-critical: kept SYNC (asyncio.run) so it always executes, even without
    # pytest-asyncio installed. The policy is async, so we drive the coroutine directly.
    import asyncio

    from claude_agent_sdk import PermissionResultAllow

    from green_agent.core.loop import make_permission_policy

    policy = make_permission_policy(tmp_path, with_tools=True)

    def decide(tool, inp):
        return asyncio.run(policy(tool, inp, None))

    assert isinstance(decide("Write", {"file_path": str(tmp_path / "x_green.py")}), PermissionResultAllow)
    assert not isinstance(decide("Write", {"file_path": r"C:\Windows\evil.py"}), PermissionResultAllow)
    assert not isinstance(decide("Write", {"file_path": ""}), PermissionResultAllow)  # missing path → deny
    assert not isinstance(decide("Bash", {"command": "rm -rf /"}), PermissionResultAllow)


def test_analyzers_and_quality_are_sdk_free():
    """DEC-014: the SDK seam is green_agent.core only. Checks real imports, not prose."""
    import ast

    for zone in ("analyzers", "quality"):
        for py in (SRC / zone).rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for name in names:
                    assert not name.startswith("claude_agent_sdk"), f"{py} imports the SDK"
                    assert not name.startswith("green_agent.core"), f"{py} depends on core"
