# green/tokens.md — Token/LLM-efficiency axis

> Load this for tasks about how many LLM tokens a program consumes. A token burned in a datacenter
> is real energy and real money, so this is the Green mission applied to LLM-using software.
> Shared principles and the refactor procedure live in the router ([Green.md](../Green.md));
> this file is the token-specific taxonomy and notes.
>
> **Status:** the token MCP tools are BUILT — `measure_tokens` and `compare_tokens` measure the
> target's real LLM `usage` via a non-blocking proxy. They work on any machine (no special
> hardware). The target must read its provider's base-url env var (default ANTHROPIC_BASE_URL) so
> its calls route through the proxy.

## Token first principles

1. **A token's count is path-independent.** Unlike energy, latency does not change how many tokens
   a call uses. So measurement can — and must — be a non-blocking observer (see router principle):
   forward the call immediately, count from the response `usage` off the critical path, read totals
   after the run. Never gate the program's LLM calls behind the meter.
2. **Provider-neutral.** The target may call OpenAI, Anthropic, a local model, anything. Measure
   from the universal signal — the `usage` (input/output tokens) every provider returns — not from
   any one SDK's specifics.
3. **Measured vs estimated.** Real `usage` from an executed call is a measurement. A tokenizer
   pre-count (tokencost/tiktoken) of a prompt without running it is an estimate — useful for "how
   big is this prompt", but label it estimate, never measurement.
4. **Tokens are a cost/usage proxy, not joules.** Token count is a sound billing/usage measure and
   a *directional* energy proxy, but inference energy per token depends on model size, serving
   hardware, batch size, quantization, context length (attention is super-linear), and provider PUE.
   Input (prefill) and output (autoregressive) tokens have different energy-per-token. Report tokens
   as measured usage; if you ever convert to energy/carbon, use a named model's published per-token
   figure and label it an estimate. The measurer also reports **cache** (creation/read) and
   **reasoning** tokens as separate line items — these dominate real agent cost and were easy to miss.
   Read them as a **breakdown, not an addition**: `total = input + output`, and the cache/reasoning
   figures tell you *what kind* of input/output those were. Providers disagree here — Anthropic
   reports cache tokens beside `input_tokens`, OpenAI-compatible providers report them inside
   `prompt_tokens` — so the measurer normalizes both to the breakdown meaning (DEC-035). Summing the
   line items yourself will over-count.

## Diagnosis taxonomy — where tokens are wasted, and why

Several map directly onto energy taxonomy classes (same principle, LLM layer).

### 1. Unnecessary calls (≈ energy #1/#3: do less work)
**Look for:** an LLM call inside a loop where one batched call would do; re-asking the model
something already answered earlier in the run (no caching of results); calling the model for work
deterministic code can do (parsing, arithmetic, formatting); multi-step chains where one
well-formed prompt suffices.

### 2. Bloated context (the biggest lever)
**Principle:** input tokens are billed every call; resending unchanged context each turn multiplies
it. **Look for:** stuffing whole files/histories into every prompt when a slice would do, no use of
prompt caching for stable prefixes, re-embedding the full system prompt per request, retrieved
chunks far larger than needed, verbose few-shot examples that could be trimmed.

### 3. Over-generation (output tokens cost more than input)
**Look for:** no `max_tokens` cap on bounded tasks, asking for prose when a label/JSON field
suffices, requesting explanations the program discards, high-effort/long-reasoning settings on
tasks that don't need them.

### 4. Wrong model / wrong tier
**Principle:** a smaller model that meets the bar uses fewer resources per token AND often needs
fewer tokens. **Look for:** a frontier model doing classification/extraction a small model handles,
no routing of easy vs hard requests to cheap vs capable models.

### 5. Retry / loop amplification
**Look for:** retry loops that resend the full context on every attempt, agentic loops with no
step budget, tool-call cycles that re-feed growing transcripts unbounded.

## Token-specific procedure notes

Refines the generic procedure for this axis:

- **Equivalence gate means output-equivalence, not token-equivalence.** Verify the refactored
  program still produces acceptable *results* (same answers / passing tests) — cheaper tokens with
  worse answers is not a win. For non-deterministic LLM output, agree the acceptance criterion up
  front (exact match where possible, else a rubric/threshold).
- **Measure out-of-band.** Run the target with the token observer attached (forward-immediately,
  async count); read totals after. The observer must not add a blocking hop.
- **Report input and output tokens separately** (they're priced differently), plus call count.
  Quote measured `usage`; mark any tokenizer pre-count as an estimate.

## Harness mode (writing new code)

Default to token frugality: batch model calls, cache stable context and reuse it, cap output,
route easy work to small models, bound retries/loops. As with energy, don't trade clarity for
micro-savings on cold paths — optimize the calls that run often or large.
