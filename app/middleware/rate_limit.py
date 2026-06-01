import time
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app import redis_client
from app.logging_config import get_logger

logger = get_logger("taskflow.ratelimit")


class RateLimitMiddleware(BaseHTTPMiddleware):
    # 按 IP 滑动窗口限流，计数放 Redis ZSET

    def __init__(self, app, limit: int = 120, window_seconds: int = 60):
        super().__init__(app)
        self.limit = limit
        self.window = window_seconds

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path.startswith("/static") or request.url.path in {
            "/",
            "/health",
            "/metrics",
            "/docs",
            "/openapi.json",
            "/redoc",
        }:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        key = f"ratelimit:{client_ip}"
        now = time.time()
        window_start = now - self.window

        pipe = redis_client.redis_client.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, self.window + 1)
        _, _, count, _ = pipe.execute()

        if count > self.limit:
            logger.warning(
                "限流触发 ip=%s %s %s count=%s",
                client_ip,
                request.method,
                request.url.path,
                count,
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": str(self.window)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.limit - count))
        return response
