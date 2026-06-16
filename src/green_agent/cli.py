"""CLI entry point.

  green-agent                          -> interactive REPL
  green-agent "prompt"                 -> one-shot turn
  green-agent -w DIR "prompt"          -> workspace (writes confined there)
  green-agent --no-tools --no-knowledge ...  -> ablation toggles (DEC-019)
"""

import argparse
import asyncio
import sys


def main() -> None:
    # Korean Windows consoles default to cp949, which can't encode characters the
    # model freely emits (em-dashes etc.). Force UTF-8 with graceful fallback.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(prog="green-agent", description="Code quality, measured.")
    parser.add_argument("prompt", nargs="*", help="one-shot prompt; omit for REPL")
    parser.add_argument("-w", "--workspace", default=None,
                        help="working directory; file writes are confined to it (default: cwd)")
    parser.add_argument("--no-tools", action="store_true",
                        help="ablation: run without the green MCP measurement tools")
    parser.add_argument("--no-knowledge", action="store_true",
                        help="ablation: run without the Green.md knowledge layer")
    args = parser.parse_args()

    # The agent needs the Claude Agent SDK; the MCP server (green-mcp) does not. Fail with a
    # clear instruction if someone runs the agent from an MCP-only install (DEC-031).
    try:
        from green_agent.core.loop import build_options, run_once, run_repl
    except ImportError as exc:
        sys.exit(
            f"green-agent needs the Claude Agent SDK ({exc}). Install it with:\n"
            "    pip install 'green-agent[agent]'\n"
            "(The 'green-mcp' measurement server does not need it — it runs standalone.)"
        )

    options = build_options(
        cwd=args.workspace,
        with_tools=not args.no_tools,
        with_knowledge=not args.no_knowledge,
    )
    if args.prompt:
        asyncio.run(run_once(" ".join(args.prompt), options))
    else:
        asyncio.run(run_repl(options))


if __name__ == "__main__":
    main()
