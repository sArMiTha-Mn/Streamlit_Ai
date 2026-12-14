"""Simple in-memory per-client rate limit (fine for one server process; use Redis if you scale out)."""
import time
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
from .config import settings

_hits: dict[str, deque] = defaultdict(deque)


async def rate_limit_middleware(request: Request, call_next):
    if request.method == "OPTIONS" or request.url.path == "/health":
        return await call_next(request)
    auth = request.headers.get("authorization", "")
    client = request.client.host if request.client else "unknown"
    key = f"{client}:{auth[-16:]}"
    now, window = time.monotonic(), 60.0
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= settings.rate_limit_per_minute:
        return JSONResponse({"detail": "Too many requests. Slow down a little."}, status_code=429)
    q.append(now)
    return await call_next(request)
