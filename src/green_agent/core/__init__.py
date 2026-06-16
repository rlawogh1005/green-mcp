"""Agent core — the ONLY package that may depend on the Claude Agent SDK (DEC-014).

When the SDK is replaced by our own runtime (Roadmap M5), this package is the
entire blast radius. Nothing in green_agent.analyzers or green_agent.quality
may import from claude_agent_sdk or from this package's SDK-touching modules.
"""
