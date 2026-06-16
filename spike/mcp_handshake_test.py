"""Direct MCP handshake test: spawn green_mcp over stdio, list tools, call measure_energy
with a tiny workload. Bypasses the agent entirely to isolate where the hang lives."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "green_mcp"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("TOOLS:", [t.name for t in tools.tools])

            result = await session.call_tool(
                "measure_energy",
                {
                    "command": r"C:\Users\jaehokim\AppData\Local\Programs\Python\Python310\python.exe C:\ga_spike\workload.py 30000000",
                    "repeats": 1,
                    "idle_seconds": 5,
                },
            )
            print("RESULT:", result.content[0].text[:600])


asyncio.run(main())
