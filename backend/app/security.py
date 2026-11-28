"""Pure ASGI security middleware for Dawai Layer 2 Gateway.

Middleware order (outermost -> innermost):
  1. SecurityHeadersMiddleware (H11)
  2. RequestIdMiddleware       (H1)
  3. AccessLogMiddleware       (H10)
  4. CORSMiddleware            (H15, Starlette)
  5. BodySizeLimitMiddleware   (H8)
  6. RateLimitMiddleware       (H2)
  7. InternalErrorMiddleware   (ensures 500 envelopes receive CORS + security headers)

Note: The in-memory SlidingWindowRateLimiter is single-instance only. Production
deployments must enforce gateway or Redis rate limits.
"""

import logging
import math
import re
import time
import uuid
from collections import OrderedDict, deque
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import error_response

access_log = logging.getLogger("dawai.access")
error_log = logging.getLogger("dawai")

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

DEFAULT_MAX_BODY_BYTES = 16 * 1024  # 16 KiB
RX_MAX_BODY_BYTES = 8 * 1024 * 1024  # 8 MiB
HEALTH_RATE_LIMIT_PER_MINUTE = 60
RATE_LIMIT_WINDOW_SECONDS = 60.0
RATE_LIMIT_MAX_KEYS = 10_000

STRICT_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'; "
    "base-uri 'none'"
)


def _sanitize_log_text(value: str) -> str:
    return value.replace("\r", "").replace("\n", "")


def _get_header(scope: Scope, name: bytes) -> str | None:
    target = name.lower()
    values = [v.decode("latin-1") for k, v in scope.get("headers", []) if k.lower() == target]
    if not values:
        return None
    return ", ".join(values)


def _set_header(headers: list[tuple[bytes, bytes]], name: bytes, value: bytes) -> None:
    lower = name.lower()
    for idx, (k, _) in enumerate(headers):
        if k.lower() == lower:
            headers[idx] = (name, value)
            return
    headers.append((name, value))


def validate_or_generate_request_id(raw_value: str | None) -> str:
    """Accept client X-Request-ID only if it matches ^[A-Za-z0-9_-]{8,64}$."""
    if raw_value and REQUEST_ID_RE.fullmatch(raw_value):
        return raw_value
    return uuid.uuid4().hex


def resolve_client_ip(scope: Scope, trusted_proxy_ips: frozenset[str]) -> str:
    """Determine client IP. Uses X-Forwarded-For ONLY when direct peer is trusted."""
    client = scope.get("client")
    peer_ip = client[0] if client and client[0] else "unknown"
    if not trusted_proxy_ips or peer_ip not in trusted_proxy_ips:
        return peer_ip

    raw_xff = _get_header(scope, b"x-forwarded-for")
    if not raw_xff:
        return peer_ip

    hops = [part.strip() for part in raw_xff.split(",") if part.strip()]
    if not hops:
        return peer_ip

    # Walk right-to-left and pick the right-most untrusted address.
    for hop in reversed(hops):
        if hop not in trusted_proxy_ips:
            return hop
    return hops[0]


class SlidingWindowRateLimiter:
    """Bounded-memory LRU sliding-window rate limiter (single-instance only)."""

    def __init__(
        self,
        *,
        window_seconds: float = RATE_LIMIT_WINDOW_SECONDS,
        max_keys: int = RATE_LIMIT_MAX_KEYS,
    ) -> None:
        self._window = window_seconds
        self._max_keys = max_keys
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._buckets)

    def check(self, key: str, limit: int, now: float | None = None) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        ts = time.monotonic() if now is None else now
        bucket = self._buckets.get(key)
        if bucket is None:
            if len(self._buckets) >= self._max_keys:
                self._buckets.popitem(last=False)
            bucket = deque()
            self._buckets[key] = bucket
        else:
            self._buckets.move_to_end(key)

        cutoff = ts - self._window
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= limit:
            retry_after = max(1, math.ceil(self._window - (ts - bucket[0])))
            return False, retry_after

        bucket.append(ts)
        return True, 0


class SecurityHeadersMiddleware:
    """Outermost pure ASGI middleware applying SECURITY_RULES §7 headers to every response."""

    def __init__(self, app: ASGIApp, *, is_production: bool) -> None:
        self.app = app
        self.is_production = is_production

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        use_docs_csp = (not self.is_production) and path == "/docs"
        csp_value = (DOCS_CSP if use_docs_csp else STRICT_CSP).encode("ascii")

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                _set_header(headers, b"x-content-type-options", b"nosniff")
                _set_header(headers, b"x-frame-options", b"DENY")
                _set_header(headers, b"referrer-policy", b"no-referrer")
                _set_header(headers, b"content-security-policy", csp_value)
                _set_header(headers, b"cross-origin-resource-policy", b"same-site")
                _set_header(headers, b"permissions-policy", b"camera=(), microphone=(), geolocation=()")
                _set_header(headers, b"cache-control", b"no-store")
                if self.is_production:
                    _set_header(
                        headers,
                        b"strict-transport-security",
                        b"max-age=31536000; includeSubDomains",
                    )
                state = scope.get("state")
                if isinstance(state, dict) and "request_id" in state:
                    _set_header(headers, b"x-request-id", str(state["request_id"]).encode("ascii"))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestIdMiddleware:
    """Validate or generate X-Request-ID and expose it on scope.state and response headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_id = _get_header(scope, b"x-request-id")
        request_id = validate_or_generate_request_id(raw_id)
        state = scope.setdefault("state", {})
        state["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                _set_header(headers, b"x-request-id", request_id.encode("ascii"))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_request_id)


class AccessLogMiddleware:
    """Privacy-safe structured access log: request_id method route_template status duration_ms.

    Never logs query strings, search queries, request/response bodies, or raw unmatched paths.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            state = scope.get("state") or {}
            request_id = _sanitize_log_text(str(state.get("request_id", "-")))
            method = _sanitize_log_text(str(scope.get("method", "-")))
            route = scope.get("route")
            route_path = getattr(route, "path", None)
            root_path = str(scope.get("root_path") or "")
            if route_path:
                rp = str(route_path)
                full_template = (
                    rp if (not root_path or rp.startswith(root_path)) else f"{root_path}{rp}"
                )
                route_template = _sanitize_log_text(full_template)
            else:
                route_template = "<unmatched>"
            access_log.info(
                "%s %s %s %d %.2fms",
                request_id,
                method,
                route_template,
                status_code,
                duration_ms,
            )


class _BodyTooLargeError(Exception):
    pass


class BodySizeLimitMiddleware:
    """Pure ASGI body size limiter enforcing 16 KiB default and 8 MiB for POST /rx/extract.

    Checks Content-Length first AND counts streamed request bytes so chunked or
    spoofed-Content-Length payloads cannot bypass the cap.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        api_prefix: str = "/api/v1",
        default_limit: int = DEFAULT_MAX_BODY_BYTES,
        rx_limit: int = RX_MAX_BODY_BYTES,
    ) -> None:
        self.app = app
        self.rx_path = f"{api_prefix}/rx/extract"
        self.default_limit = default_limit
        self.rx_limit = rx_limit

    def _limit_for(self, scope: Scope) -> int:
        if scope.get("method") == "POST" and scope.get("path") == self.rx_path:
            return self.rx_limit
        return self.default_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = self._limit_for(scope)
        raw_cl = _get_header(scope, b"content-length")
        if raw_cl is not None:
            try:
                content_length = int(raw_cl.strip())
                if content_length < 0:
                    raise ValueError("negative")
            except ValueError:
                resp = error_response(400, "BAD_REQUEST", "Invalid Content-Length header.")
                await resp(scope, receive, send)
                return
            if content_length > limit:
                resp = error_response(413, "FILE_TOO_LARGE", "Request body is too large.")
                await resp(scope, receive, send)
                return

        # For chunked/unknown-length write requests, pre-drain up to limit+1 bytes so
        # even endpoints that take no body parameter (e.g. 501 /rx/extract) reject oversized bodies.
        transfer_encoding = _get_header(scope, b"transfer-encoding")
        buffered: deque[Message] = deque()
        received_bytes = 0
        if raw_cl is None and transfer_encoding and scope.get("method") in ("POST", "PUT", "PATCH"):
            while True:
                msg = await receive()
                if msg["type"] == "http.request":
                    chunk = msg.get("body", b"")
                    received_bytes += len(chunk)
                    if received_bytes > limit:
                        resp = error_response(413, "FILE_TOO_LARGE", "Request body is too large.")
                        await resp(scope, receive, send)
                        return
                    buffered.append(msg)
                    if not msg.get("more_body", False):
                        break
                else:
                    buffered.append(msg)
                    break

        streamed_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal streamed_bytes
            if buffered:
                return buffered.popleft()
            msg = await receive()
            if msg["type"] == "http.request":
                streamed_bytes += len(msg.get("body", b""))
                if streamed_bytes > limit:
                    raise _BodyTooLargeError()
            return msg

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLargeError:
            if not response_started:
                resp = error_response(413, "FILE_TOO_LARGE", "Request body is too large.")
                await resp(scope, receive, send)


class RateLimitMiddleware:
    """Pure ASGI sliding-window per-IP rate limiter with route-specific tiers."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        api_prefix: str = "/api/v1",
        default_limit: int = 120,
        expensive_limit: int = 10,
        health_limit: int = HEALTH_RATE_LIMIT_PER_MINUTE,
        trusted_proxy_ips: frozenset[str] = frozenset(),
        limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self.app = app
        self.api_prefix = api_prefix
        self.default_limit = default_limit
        self.expensive_limit = expensive_limit
        self.health_limit = health_limit
        self.trusted_proxy_ips = trusted_proxy_ips
        self.limiter = limiter or SlidingWindowRateLimiter()
        self._expensive_paths = frozenset({f"{api_prefix}/rx/extract", f"{api_prefix}/chat"})
        self._health_path = f"{api_prefix}/health"

    def _bucket_and_limit(self, scope: Scope) -> tuple[str, int]:
        path = scope.get("path", "")
        method = scope.get("method", "")
        if method == "POST" and path in self._expensive_paths:
            return "expensive", self.expensive_limit
        if path == self._health_path:
            return "health", self.health_limit
        return "default", self.default_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_ip = resolve_client_ip(scope, self.trusted_proxy_ips)
        bucket_name, limit = self._bucket_and_limit(scope)
        allowed, retry_after = self.limiter.check(f"{bucket_name}:{client_ip}", limit)
        if not allowed:
            resp = error_response(429, "RATE_LIMITED", "Too many requests. Please slow down.")
            resp.headers["Retry-After"] = str(retry_after)
            await resp(scope, receive, send)
            return

        await self.app(scope, receive, send)


class InternalErrorMiddleware:
    """Innermost error boundary so 500 responses pass back through CORS and SecurityHeaders."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            state: dict[str, Any] = scope.get("state") or {}
            req_id = _sanitize_log_text(str(state.get("request_id", "-")))
            error_log.exception("unhandled error request_id=%s", req_id)
            if not response_started:
                resp = error_response(
                    500, "INTERNAL_ERROR", "Something went wrong. Please try again."
                )
                await resp(scope, receive, send)
