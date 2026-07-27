"""Token measurer tests (DEC-021).

Unlike the energy backends, this is fully verifiable on the dev machine: the pure usage extractor
is unit-tested both shapes/transports, and the proxy + observer are tested END-TO-END against a
LOCAL fake upstream (a tiny http server returning canned `usage`) — real measurement path, zero
API cost.
"""

import gzip
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from green_mcp.tokens.usage import Usage, usage_from_json, usage_from_sse, usage_from_response
from green_mcp.tokens.observer import measure_tokens


# ---- pure extractor: both provider shapes, both transports ----

def test_usage_anthropic_json():
    body = json.dumps({"id": "msg_1", "usage": {"input_tokens": 120, "output_tokens": 45}})
    assert usage_from_json(body) == Usage(120, 45)


def test_usage_openai_json():
    body = json.dumps({"usage": {"prompt_tokens": 200, "completion_tokens": 80, "total_tokens": 280}})
    assert usage_from_json(body) == Usage(200, 80)


def test_usage_json_without_usage_is_none():
    assert usage_from_json(json.dumps({"id": "x"})) is None
    assert usage_from_json(b"not json") is None


def test_usage_anthropic_cache_tokens():
    """Anthropic reports the cache buckets BESIDE input_tokens, so full input is the sum."""
    body = json.dumps({"usage": {"input_tokens": 10, "output_tokens": 5,
                                 "cache_creation_input_tokens": 200,
                                 "cache_read_input_tokens": 800}})
    u = usage_from_json(body)
    assert (u.cache_creation_tokens, u.cache_read_tokens) == (200, 800)
    assert u.input_tokens == 10 + 200 + 800  # folded in — cache tokens are billed input
    assert u.total == 1010 + 5


def test_usage_openai_reasoning_and_cached_tokens():
    """OpenAI's cached/reasoning counts are SUBSETS of prompt/completion — adding them
    would double-count. Real evidence: NVIDIA NIM reports prompt 42 + completion 2 with
    cached 16, and calls the total 44 (2026-07-27). We must report 44, not 60."""
    body = json.dumps({"usage": {
        "prompt_tokens": 100, "completion_tokens": 60,
        "prompt_tokens_details": {"cached_tokens": 40},
        "completion_tokens_details": {"reasoning_tokens": 50},
    }})
    u = usage_from_json(body)
    assert u.cache_read_tokens == 40   # visible as a line item...
    assert u.reasoning_tokens == 50
    assert u.input_tokens == 100       # ...but NOT added on top of prompt_tokens
    assert u.total == 160              # not 160 + 40


def test_usage_matches_provider_reported_total():
    """The provider's own `total_tokens` is the ground truth our total must reproduce.
    This exact body was returned by NVIDIA NIM on 2026-07-27."""
    usage = {"prompt_tokens": 42, "completion_tokens": 2, "total_tokens": 44,
             "prompt_tokens_details": {"audio_tokens": None, "cached_tokens": 16}}
    u = usage_from_json(json.dumps({"usage": usage}))
    assert u.total == usage["total_tokens"]


def test_usage_anthropic_sse_merges_events():
    sse = (
        'data: {"type":"message_start","message":{"usage":{"input_tokens":50,"output_tokens":1}}}\n\n'
        'data: {"type":"content_block_delta","delta":{"text":"hi"}}\n\n'
        'data: {"type":"message_delta","usage":{"output_tokens":33}}\n\n'
        "data: [DONE]\n\n"
    )
    # input from message_start, final output from message_delta
    assert usage_from_sse(sse) == Usage(50, 33)


def test_usage_openai_sse_final_chunk():
    sse = (
        'data: {"choices":[{"delta":{"content":"a"}}],"usage":null}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":7}}\n\n'
        "data: [DONE]\n\n"
    )
    assert usage_from_sse(sse) == Usage(12, 7)


def test_usage_from_response_dispatches_on_content_type():
    j = json.dumps({"usage": {"input_tokens": 5, "output_tokens": 6}})
    assert usage_from_response(j, "application/json") == Usage(5, 6)
    sse = 'data: {"usage":{"input_tokens":5,"output_tokens":6}}\n\n'
    assert usage_from_response(sse, "text/event-stream") == Usage(5, 6)


# ---- end-to-end: proxy + observer against a LOCAL fake upstream (no API cost) ----

def _make_upstream(mode: str):
    class _FakeUpstream(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0) or 0)
            self.rfile.read(length)
            usage = {"input_tokens": 100, "output_tokens": 25}

            if mode == "prefixed" and self.path != "/v1/chat/completions":
                # stands in for a real gateway: the endpoint only exists under its /v1 prefix
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            if mode in ("json", "prefixed"):
                payload = json.dumps({"id": "msg_fake", "usage": usage}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif mode == "gzip":
                payload = gzip.compress(json.dumps({"usage": usage}).encode())
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif mode == "sse":
                events = (
                    'data: {"type":"message_start","message":{"usage":{"input_tokens":100,"output_tokens":1}}}\n\n'
                    'data: {"type":"message_delta","usage":{"output_tokens":25}}\n\n'
                    "data: [DONE]\n\n"
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(events)))
                self.end_headers()
                self.wfile.write(events)

    return _FakeUpstream


def _start_upstream(mode: str):
    server = HTTPServer(("127.0.0.1", 0), _make_upstream(mode))
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture
def fake_upstream():
    server, url = _start_upstream("json")
    yield url
    server.shutdown()
    server.server_close()


def _caller_script(tmp_path, n=1, path="/v1/messages"):
    target = tmp_path / "caller.py"
    target.write_text(
        "import os, urllib.request\n"
        "base = os.environ['ANTHROPIC_BASE_URL']\n"
        f"for _ in range({n}):\n"
        f"    req = urllib.request.Request(base + '{path}', data=b'{{}}',\n"
        "        headers={'Content-Type':'application/json'}, method='POST')\n"
        "    urllib.request.urlopen(req).read()\n"
        "print('done')\n"
    )
    return target


def test_measure_tokens_end_to_end(tmp_path, fake_upstream):
    """A target makes 3 'LLM calls' through the proxy; we must capture 3 calls x (100,25)."""
    target = _caller_script(tmp_path, n=3)
    report = measure_tokens(f'"{sys.executable}" {target}', upstream=fake_upstream)
    assert report["exit_code"] == 0
    assert report["llm_calls"] == 3
    assert report["input_tokens"] == 300
    assert report["output_tokens"] == 75
    assert report["total_tokens"] == 375
    assert report["measured"] is True


def test_measure_tokens_zero_when_target_makes_no_calls(tmp_path, fake_upstream):
    target = tmp_path / "noop.py"
    target.write_text("print('no llm here')\n")
    report = measure_tokens(f'"{sys.executable}" {target}', upstream=fake_upstream)
    assert report["llm_calls"] == 0
    assert report["total_tokens"] == 0


def test_measure_tokens_gzip_response(tmp_path):
    """Real providers may gzip the body — the proxy must decompress before counting, else it
    silently reads 0 tokens (a 'measurement' that's actually a miss). This is the review's §4 bug."""
    server, url = _start_upstream("gzip")
    try:
        target = _caller_script(tmp_path, n=2)
        report = measure_tokens(f'"{sys.executable}" {target}', upstream=url)
        assert report["llm_calls"] == 2
        assert report["input_tokens"] == 200
        assert report["output_tokens"] == 50
    finally:
        server.shutdown()
        server.server_close()


def test_measure_tokens_sse_stream(tmp_path):
    """Streaming (SSE) usage arrives across events — exercise the full proxy → content-type
    dispatch → SSE merge chain end-to-end (previously untested)."""
    server, url = _start_upstream("sse")
    try:
        target = _caller_script(tmp_path, n=1)
        report = measure_tokens(f'"{sys.executable}" {target}', upstream=url)
        assert report["llm_calls"] == 1
        assert report["input_tokens"] == 100
        assert report["output_tokens"] == 25
    finally:
        server.shutdown()
        server.server_close()


def test_measure_tokens_preserves_upstream_path_prefix(tmp_path):
    """Real OpenAI-compatible endpoints (NVIDIA NIM, most gateways) live under /v1. The target only
    sees our bare proxy base, so the proxy must re-attach the prefix — otherwise every call 404s and
    the run reports a confident, wrong 0 tokens."""
    server, url = _start_upstream("prefixed")
    try:
        target = _caller_script(tmp_path, n=1, path="/chat/completions")
        report = measure_tokens(f'"{sys.executable}" {target}', upstream=url + "/v1")
        assert report["exit_code"] == 0, "target got a 404 — prefix was dropped"
        assert report["llm_calls"] == 1
        assert report["input_tokens"] == 100
        assert report["output_tokens"] == 25
    finally:
        server.shutdown()
        server.server_close()


def test_measure_tokens_upstream_down_does_not_crash(tmp_path):
    """If the upstream is unreachable the proxy must 502 the target, not crash — and count 0."""
    # point at a port nothing is listening on
    report = measure_tokens(f'"{sys.executable}" {_caller_script(tmp_path, n=1)}',
                            upstream="http://127.0.0.1:9")
    # the target's urlopen raises on 502; what matters is the proxy survived and counted no usage
    assert report["input_tokens"] == 0
    assert report["output_tokens"] == 0


def test_tokens_module_is_independent():
    """DEC-016: green_mcp stays mountable anywhere — no agent/SDK coupling."""
    import ast
    import pathlib

    src = pathlib.Path(__file__).parent.parent / "src" / "green_mcp" / "tokens"
    for py in src.rglob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods = [node.module]
            for m in mods:
                assert not m.startswith(("green_agent", "claude_agent_sdk")), f"{py} couples to the agent"
