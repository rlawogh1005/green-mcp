"""Extract token usage from LLM API responses — provider-neutral, pure, fully unit-tested.

Captures not just input/output but also the modern fields that dominate real agent cost
(Control Engineering review, 2026-06-16): cache-creation, cache-read (Anthropic prompt caching),
and reasoning tokens (OpenAI reasoning models). Counting only input/output silently undercounts.

Shapes handled:
  - Anthropic: usage = {input_tokens, output_tokens, cache_creation_input_tokens,
                        cache_read_input_tokens}
  - OpenAI:    usage = {prompt_tokens, completion_tokens,
                        prompt_tokens_details.cached_tokens,
                        completion_tokens_details.reasoning_tokens}
Both transports: a single JSON body, and an SSE (streaming) body where usage spans events.

The two providers mean OPPOSITE things by their cache fields, and getting this wrong
over-counts (verified against NVIDIA NIM, 2026-07-27 — it reported 139 real tokens as 203):
  - Anthropic's `input_tokens` EXCLUDES the cache buckets — total input is the sum of all three.
  - OpenAI's `prompt_tokens` INCLUDES `cached_tokens` — adding it again double-counts.
So we normalize to one meaning: `input_tokens` is the FULL input, and every other field
(cache_creation, cache_read, reasoning) is a BREAKDOWN of it, never an addition.
Hence `total = input + output` — the same number the provider itself calls the total.
"""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total(self) -> int:
        # input_tokens is the full input (cache buckets are a breakdown of it, not an addition),
        # and reasoning is a breakdown of output — so the billable surface is just the two.
        return self.input_tokens + self.output_tokens

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_creation_tokens + other.cache_creation_tokens,
            self.cache_read_tokens + other.cache_read_tokens,
            self.reasoning_tokens + other.reasoning_tokens,
        )


_ANTHROPIC_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _norm(u: dict) -> Usage | None:
    """Normalize one provider `usage` object. None if it carries no token fields."""
    if not isinstance(u, dict):
        return None
    inp = u.get("input_tokens", u.get("prompt_tokens"))
    out = u.get("output_tokens", u.get("completion_tokens"))
    reported_input = inp is not None  # before folding, which makes inp an int either way

    if any(k in u for k in _ANTHROPIC_KEYS):
        # Anthropic: the cache buckets sit BESIDE input_tokens — fold them in to get full input.
        cache_create = int(u.get("cache_creation_input_tokens") or 0)
        cache_read = int(u.get("cache_read_input_tokens") or 0)
        inp = int(inp or 0) + cache_create + cache_read
    else:
        # OpenAI: prompt_tokens already contains the cached ones — take it as-is.
        cache_create = 0
        details = u.get("prompt_tokens_details")
        cache_read = int((details or {}).get("cached_tokens") or 0) if isinstance(details, dict) else 0
        inp = None if inp is None else int(inp)

    reasoning = 0
    out_details = u.get("completion_tokens_details")
    if isinstance(out_details, dict):
        reasoning = out_details.get("reasoning_tokens", 0) or 0
    if not reported_input and out is None and not cache_create and not cache_read:
        return None
    return Usage(int(inp or 0), int(out or 0), cache_create, cache_read, int(reasoning or 0))


def usage_from_json(body: bytes | str) -> Usage | None:
    """Token usage from a single (non-streaming) JSON response body."""
    try:
        obj = json.loads(body)
    except (ValueError, TypeError):
        return None
    if isinstance(obj, dict) and isinstance(obj.get("usage"), dict):
        return _norm(obj["usage"])
    return None


def usage_from_sse(body: bytes | str) -> Usage | None:
    """Token usage from a streaming SSE body. Merges usage across events: take each field from
    the last event that reports it (Anthropic splits usage across message_start/message_delta;
    OpenAI reports it in the final chunk)."""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    merged = Usage()
    seen = False
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            obj = json.loads(payload)
        except ValueError:
            continue
        candidates = []
        if isinstance(obj, dict):
            if isinstance(obj.get("usage"), dict):
                candidates.append(obj["usage"])
            msg = obj.get("message")
            if isinstance(msg, dict) and isinstance(msg.get("usage"), dict):
                candidates.append(msg["usage"])
        for u in candidates:
            norm = _norm(u)
            if norm is None:
                continue
            seen = True
            # take each non-zero field from the latest event reporting it
            for field in ("input_tokens", "output_tokens", "cache_creation_tokens",
                          "cache_read_tokens", "reasoning_tokens"):
                v = getattr(norm, field)
                if v:
                    setattr(merged, field, v)
    return merged if seen else None


def usage_from_response(body: bytes | str, content_type: str) -> Usage | None:
    """Dispatch on content type: SSE stream vs plain JSON."""
    if "event-stream" in (content_type or "").lower():
        return usage_from_sse(body)
    return usage_from_json(body)
