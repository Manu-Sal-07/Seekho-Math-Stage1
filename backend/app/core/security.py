"""Edge protections: response headers, request size cap and a per-client rate limit.

The limiter is in memory (one process). That is right for a single small deployment; a bigger one
would move it to the proxy or Redis. Costly routes (AI reading, voice, tutoring) get tight limits
because each call spends free-tier quota that the whole class shares.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-site",
    # the API only ever returns JSON, images or audio, never a page that runs script
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}

# (path prefix, method) -> (max calls, per seconds)
LIMITS: list[tuple[str, str, int, int]] = [
    ("/api/read", "POST", 20, 60),
    ("/api/voice/", "POST", 40, 60),
    ("/api/session", "POST", 60, 60),
    ("/api/me/link", "POST", 30, 60),
    ("/api/doubts", "POST", 20, 60),
]
MAX_BODY = 10 * 1024 * 1024  # a photo is capped lower by the route; nothing here is bigger


def client_key(request: Request, trust_proxy: bool) -> str:
    """The caller's address. Behind a trusted proxy that is the last X-Forwarded-For entry."""
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


class Edge:
    def __init__(self, app: ASGIApp, *, trust_proxy: bool = False, enabled: bool = True) -> None:
        self.app = app
        self.trust_proxy = trust_proxy
        self.enabled = enabled
        self.hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def _limited(self, who: str, path: str, method: str) -> int | None:
        """Seconds to wait when over the limit, else None."""
        now = time.monotonic()
        for prefix, m, n, per in LIMITS:
            if method == m and path.startswith(prefix):
                q = self.hits[(who, prefix)]
                while q and now - q[0] > per:
                    q.popleft()
                if len(q) >= n:
                    return max(1, int(per - (now - q[0])))
                q.append(now)
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        reject: JSONResponse | None = None
        if self.enabled:
            size = request.headers.get("content-length")
            if size and size.isdigit() and int(size) > MAX_BODY:
                reject = JSONResponse({"detail": "That upload is too large."}, status_code=413)
            else:
                wait = self._limited(
                    client_key(request, self.trust_proxy), request.url.path, request.method
                )
                if wait is not None:
                    reject = JSONResponse(
                        {"detail": f"Too many requests. Please wait {wait} seconds."},
                        status_code=429,
                        headers={"Retry-After": str(wait)},
                    )

        async def send_with_headers(message: dict) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {k.lower() for k, _ in headers}
                for k, v in HEADERS.items():
                    if k.lower().encode() not in present:
                        headers.append((k.lower().encode(), v.encode()))
                message["headers"] = headers
            await send(message)

        if reject is not None:
            await reject(scope, receive, send_with_headers)
            return
        await self.app(scope, receive, send_with_headers)


def purge_old_photos(folder, days: int) -> int:
    """Delete stored page photos older than the retention period. Returns how many went."""
    cutoff = time.time() - days * 86400
    gone = 0
    if folder.is_dir():
        for f in folder.glob("*.jpg"):
            if f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)
                gone += 1
    return gone
