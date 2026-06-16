# North Star

> This document defines why Green Agent exists and what "done" looks like.
> It changes rarely. If reality and this document disagree, raise it before editing.

## What we are building

**A pluggable Green harness** — and a default agent that carries it (DEC-016).

Since the model and the agent runtime are rented, the real product is the domain harness:

1. **Green MCP Server** — measurement tools (energy first) any MCP-capable agent can mount.
2. **Green.md** — the knowledge: how to diagnose energy waste from software-engineering principles, and the procedure for refactoring code to be functionally equivalent but energy-cheaper, proven by measurement.
3. **green-agent** — the default vessel: an agent with 1+2 pre-installed.

Plugged into any project, the harness also steers that project's code generation toward low-power code — that distribution mode is a first-class use, not an afterthought.

The agent takes code as input, measures its **quality**, and acts on the result.

"Quality" is measured along these axes:

1. **Static analysis** — structure, correctness risks, maintainability, without running the code.
2. **Dynamic analysis** — behavior observed while the code runs (profiling, runtime checks).
3. **Power / energy** — electrical energy the code consumes, measured from real CPU telemetry (per-backend: AMD uProf, Linux RAPL, macOS powermetrics). Boundary is **CPU package energy** (+DRAM on RAPL); it excludes GPU, the rest of the system, and grid/embodied carbon. We measure *energy* (joules), not carbon — carbon would be energy × grid carbon intensity + embodied carbon (the SCI model), which we do not compute. Energy efficiency is a first-class quality dimension; "Green" here means measured energy, honestly scoped, not a carbon claim.
4. **Token / LLM efficiency** — tokens the code consumes when it calls LLMs, measured provider-neutrally from the target's own usage records (input/output/cache/reasoning). Token count is a sound **cost/usage** proxy and a *directional* energy proxy — actual inference energy also depends on model size, serving hardware, batching, and provider PUE — so we report tokens as measured usage, not as joules or carbon.

**Both efficiency axes (power, token) follow one measurement principle:** measurement must not slow or block the thing being measured. Tokens can be observed out-of-band (a token's count is independent of how fast the path is), so the token measurer is a non-blocking async observer. Power cannot be made async (running the code IS the measurement), so it minimizes overhead instead.

Given those measurements, the agent **acts**: it reports, recommends, or transforms the code depending on what the user asked for.

## How it operates

The agent supports two modes, and both must work:

- **Conversational mode** — a user works with the agent through dialogue; the agent performs analysis and acts within the conversation.
- **Autonomous mode** — the agent is handed a task and carries it through to completion without step-by-step supervision.

The agent is built on **Claude** (Anthropic models).

## Success criteria

The agent is succeeding when:

- Given a piece of code, it produces a quality assessment grounded in actual measurements (not just LLM opinion) across the three axes above.
- Its actions (reports, fixes, optimizations) demonstrably follow from those measurements.
- Both conversational and autonomous modes complete real tasks end to end.

## Non-goals (for now)

- Supporting LLM providers other than Claude.
- Being a general-purpose coding assistant — quality measurement and quality-driven action is the focus.

## Project meta-goal

Development itself must never lose state. At any point, a fresh session must be able to reconstruct: what is in progress, what debt has accumulated, and what comes next. The harness ([AGENTS.md](AGENTS.md), [Navigator.md](Navigator.md), `docs/`) exists to guarantee this.
