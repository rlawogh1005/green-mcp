"""Token / LLM-efficiency measurement (DEC-021).

Measures the TARGET program's LLM token consumption — provider-neutral, as a NON-BLOCKING
observer. A token's count is independent of path speed, so unlike power this can be observed
out-of-band: the proxy forwards each call immediately and aggregates `usage` off the response
path; the agent reads totals after the run. Works on any machine (no special hardware).

Independent of green_agent and claude_agent_sdk by rule (same as the rest of green_mcp).
"""
