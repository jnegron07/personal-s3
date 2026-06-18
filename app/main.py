from fastapi import FastAPI, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.routes import s3, ui

limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])

app = FastAPI(
    title="Personal S3",
    description="S3-compatible personal file server with AWS SigV4 authentication",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# Middleware-level enforcement — applies to every route without per-route decorators
app.add_middleware(SlowAPIMiddleware)


@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


# UI router first — its static prefix /browse must win over S3's /{bucket}
app.include_router(ui.router, tags=["Browser UI"])
app.include_router(s3.router, tags=["S3 API"])
