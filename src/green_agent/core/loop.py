"""Conversational agent loop on the Claude Agent SDK.

This module (plus cli wiring) is the SDK seam (DEC-014). Keep all
claude_agent_sdk imports confined to green_agent.core.

build_options toggles (for the DEC-019 ablation conditions):
  with_tools      — mount the green MCP server (measurement instruments)
  with_knowledge  — embed Green.md (diagnosis taxonomy + procedure)
"""

import asyncio
import os
import sys
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    TextBlock,
)

from green_agent.core.prompt import build_system_prompt

DEFAULT_MODEL = "claude-opus-4-8"

READ_ONLY_TOOLS = ["Read", "Glob", "Grep"]
WRITE_TOOLS = ["Write", "Edit"]
GREEN_TOOLS = [
    "mcp__green__measure_energy",
    "mcp__green__compare_energy",
    "mcp__green__verify_equivalence",
    "mcp__green__energy_backend_info",
    "mcp__green__measure_tokens",
    "mcp__green__compare_tokens",
]


def path_within(root: Path, target: str) -> bool:
    """True if target resolves inside root. Pure function for testability."""
    try:
        return Path(target).resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return False


def make_permission_policy(workspace: Path, with_tools: bool):
    """Headless permission policy: declared surface auto-allowed, writes confined
    to the workspace, everything else denied with a reason."""
    allowed = set(READ_ONLY_TOOLS) | (set(GREEN_TOOLS) if with_tools else set())

    async def policy(tool_name: str, tool_input: dict, _context: object):
        if tool_name in allowed:
            return PermissionResultAllow()
        if tool_name in WRITE_TOOLS:
            target = str(tool_input.get("file_path", ""))
            if target and path_within(workspace, target):
                return PermissionResultAllow()
            return PermissionResultDeny(
                message=f"File writes are confined to the workspace: {workspace}"
            )
        return PermissionResultDeny(
            message=f"{tool_name} is outside green-agent's tool surface."
        )

    return policy


def build_options(
    cwd: str | None = None,
    with_tools: bool = True,
    with_knowledge: bool = True,
) -> ClaudeAgentOptions:
    workspace = Path(cwd or os.getcwd())
    mcp_servers = {}
    allowed = [*READ_ONLY_TOOLS, *WRITE_TOOLS]
    if with_tools:
        # The Green MCP Server runs as a separate stdio process — the same way
        # any other project would mount it (DEC-016).
        mcp_servers["green"] = {
            "type": "stdio",
            "command": sys.executable,
            "args": ["-m", "green_mcp"],
        }
        allowed.extend(GREEN_TOOLS)
    return ClaudeAgentOptions(
        system_prompt=build_system_prompt(with_knowledge, with_tools),
        model=os.environ.get("GREEN_AGENT_MODEL", DEFAULT_MODEL),
        mcp_servers=mcp_servers,
        allowed_tools=allowed,
        can_use_tool=make_permission_policy(workspace, with_tools),
        cwd=str(workspace),
    )


async def _drain_response(client: ClaudeSDKClient) -> None:
    """Print one full agent turn; report cost when the turn ends."""
    async for message in client.receive_response():
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print(block.text, end="", flush=True)
        elif isinstance(message, ResultMessage):
            cost = getattr(message, "total_cost_usd", None)
            if cost is not None:
                print(f"\n[turn cost: ${cost:.4f}]")
    print()


async def run_once(prompt: str, options: ClaudeAgentOptions | None = None) -> None:
    """Single prompt in, single completed turn out (seed of autonomous mode)."""
    async with ClaudeSDKClient(options=options or build_options()) as client:
        await client.query(prompt)
        await _drain_response(client)


async def run_repl(options: ClaudeAgentOptions | None = None) -> None:
    """Interactive conversation. Exit with 'exit', 'quit', or Ctrl-C."""
    print("Green Agent — code quality, measured. (exit to quit)")
    async with ClaudeSDKClient(options=options or build_options()) as client:
        while True:
            try:
                user_input = await asyncio.to_thread(input, "\nyou> ")
            except (EOFError, KeyboardInterrupt):
                break
            if user_input.strip().lower() in ("exit", "quit"):
                break
            if not user_input.strip():
                continue
            await client.query(user_input)
            await _drain_response(client)
    print("bye.")
