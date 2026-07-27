"""Non-blocking token-counting reverse proxy (DEC-021).

The target program points its LLM base_url at this proxy. For each call the proxy forwards the
request to the real upstream and **relays the response back chunk by chunk as it arrives** — the
target is never blocked waiting for us. Only AFTER the full body has been delivered does the
handler parse `usage` from the buffered copy and add it to the totals. So measurement sits beside
the call path, never inside it.

Correctness details that earned their keep (third-party review, 2026-06-16):
- Real streaming relay (not a full pre-buffer), so SSE/long generations reach the target live.
- `Connection: close` framing — the client reads to EOF, so we don't need a Content-Length we
  can't know while streaming, and we avoid keep-alive/length desync.
- Decompress (gzip/deflate) the buffered copy before counting — a real provider may compress the
  body, and counting compressed bytes would silently read 0 tokens.
- Error path only emits a 502 if no headers were sent yet (otherwise the wire is already committed).
- In-flight drain: counting happens after delivery, so totals() must wait for outstanding handlers
  or it can miss the target's final call.
- The upstream's path prefix is preserved (verified against NVIDIA NIM, 2026-07-27) — an upstream
  of `https://host/v1` must not turn the target's `/chat/completions` into a 404.

Stdlib only (http.server + http.client) — the same path is exercised by the local end-to-end test
(fake upstream), so the proxy is verifiable without spending API money.
"""

from __future__ import annotations

import gzip
import http.client
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from green_mcp.tokens.usage import Usage, usage_from_response

_HOP_BY_HOP = {"transfer-encoding", "connection", "content-length", "keep-alive",
               "proxy-connection", "te", "trailer", "upgrade"}
READ_TIMEOUT_S = 300


def _maybe_decompress(body: bytes, encoding: str) -> bytes:
    enc = (encoding or "").lower()
    try:
        if "gzip" in enc:
            return gzip.decompress(body)
        if "deflate" in enc:
            return zlib.decompress(body)
    except (OSError, zlib.error):
        return body  # counting will read 0 tokens; better than crashing the proxy
    return body


class _Aggregator:
    """Thread-safe token totals plus in-flight tracking so totals() never races a late record."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self.calls = 0
        self.usage = Usage()
        self._inflight = 0

    def begin(self) -> None:
        with self._cond:
            self._inflight += 1

    def record(self, body: bytes, content_type: str, encoding: str) -> None:
        u = usage_from_response(_maybe_decompress(body, encoding), content_type)
        with self._cond:
            self.calls += 1
            if u is not None:
                self.usage = self.usage + u
            self._inflight -= 1
            self._cond.notify_all()

    def abort(self) -> None:
        """Forward failed before a countable response — release the in-flight slot, count nothing."""
        with self._cond:
            self._inflight -= 1
            self._cond.notify_all()

    def drain(self, timeout: float = 30) -> bool:
        with self._cond:
            return self._cond.wait_for(lambda: self._inflight == 0, timeout=timeout)

    def totals(self) -> dict:
        with self._cond:
            u = self.usage
            return {
                "llm_calls": self.calls,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "cache_creation_tokens": u.cache_creation_tokens,
                "cache_read_tokens": u.cache_read_tokens,
                "reasoning_tokens": u.reasoning_tokens,
                "total_tokens": u.total,
            }


def _make_handler(upstream: str, agg: _Aggregator):
    parts = urlsplit(upstream)
    up_host = parts.hostname
    up_port = parts.port or (443 if parts.scheme == "https" else 80)
    up_https = parts.scheme != "http"
    # Many real endpoints live under a path prefix (NVIDIA NIM and most OpenAI-compatible
    # gateways end in /v1). The target only ever sees our bare http://127.0.0.1:PORT base, so the
    # prefix has to be re-attached here — dropping it would 404 every call.
    up_prefix = parts.path.rstrip("/")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # silence default stderr logging
            pass

        def _forward(self) -> None:
            agg.begin()
            self.close_connection = True  # Connection: close framing — read-to-EOF
            headers_sent = False
            counted: tuple[bytes, str, str] | None = None
            conn = None
            try:
                length = int(self.headers.get("Content-Length", 0) or 0)
                req_body = self.rfile.read(length) if length else b""
                fwd_headers = {k: v for k, v in self.headers.items() if k.lower() != "host"}

                conn_cls = http.client.HTTPSConnection if up_https else http.client.HTTPConnection
                conn = conn_cls(up_host, up_port, timeout=READ_TIMEOUT_S)
                conn.request(self.command, up_prefix + self.path, body=req_body,
                             headers=fwd_headers)
                resp = conn.getresponse()

                self.send_response(resp.status)
                ctype = encoding = ""
                for k, v in resp.getheaders():
                    kl = k.lower()
                    if kl in _HOP_BY_HOP:
                        continue
                    if kl == "content-type":
                        ctype = v
                    elif kl == "content-encoding":
                        encoding = v
                    self.send_header(k, v)
                self.send_header("Connection", "close")
                self.end_headers()
                headers_sent = True

                buf = bytearray()
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    buf.extend(chunk)
                counted = (bytes(buf), ctype, encoding)
            except Exception as exc:
                if not headers_sent:  # wire not yet committed — a clean 502 is possible
                    try:
                        self.send_response(502)
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.wfile.write(f"green token proxy upstream error: {exc}".encode())
                    except OSError:
                        pass
                # else: headers already on the wire; just let the connection close
            finally:
                if conn is not None:
                    conn.close()
                if counted is not None:
                    agg.record(*counted)  # off the delivery path; drain() waits for this
                else:
                    agg.abort()

        do_GET = _forward
        do_POST = _forward
        do_PUT = _forward
        do_DELETE = _forward
        do_PATCH = _forward

    return Handler


class TokenProxy:
    """Start/stop a local token-counting proxy in front of `upstream`."""

    def __init__(self, upstream: str) -> None:
        self.upstream = upstream
        self._agg = _Aggregator()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(upstream, self._agg))
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return self._server.server_address[1]

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def drain(self, timeout: float = 30) -> bool:
        """Wait until every handler has finished counting. Call before totals() so the target's
        final call (counted after its response was delivered) is not missed."""
        return self._agg.drain(timeout)

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        if self._thread:
            self._thread.join(timeout=5)

    def totals(self) -> dict:
        return self._agg.totals()

    def __enter__(self) -> "TokenProxy":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()
