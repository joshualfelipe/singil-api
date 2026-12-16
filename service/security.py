"""Security headers and a small per-client rate limit (spec section 11)."""

import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

RATE_LIMIT_REQUESTS = 300
RATE_LIMIT_WINDOW_SECONDS = 60
UNLIMITED_PATHS = {"/health"}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
}

_recent_requests: dict[str, deque[float]] = defaultdict(deque)


def _client_key(request: Request) -> str:
    """The caller's address; behind Render's proxy it is the first X-Forwarded-For entry."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _is_over_limit(key: str, now: float) -> bool:
    recent = _recent_requests[key]
    while recent and now - recent[0] > RATE_LIMIT_WINDOW_SECONDS:
        recent.popleft()
    if len(recent) >= RATE_LIMIT_REQUESTS:
        return True
    recent.append(now)
    return False


def register_security(app: FastAPI) -> None:
    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path in UNLIMITED_PATHS or request.method == "OPTIONS":
            response = await call_next(request)
        elif _is_over_limit(_client_key(request), time.monotonic()):
            response = JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests. Try again in a minute.",
                    }
                },
                headers={"Retry-After": str(RATE_LIMIT_WINDOW_SECONDS)},
            )
        else:
            response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response
