import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from lifedirector.config import get_settings
from lifedirector.routers import entries, events, health, mlops, narrative

settings = get_settings()
log = structlog.get_logger()

# ── Rate limiter (shared instance, imported by routers) ───────────────────────
limiter = Limiter(key_func=get_remote_address)

# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="LifeDirector API",
    description="AI-powered personal narrative engine",
    version="0.1.0",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
)

# Rate limit error handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request logging middleware ────────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):  # type: ignore[no-untyped-def]
    log.info("request", method=request.method, path=request.url.path)
    response = await call_next(request)
    log.info("response", status_code=response.status_code, path=request.url.path)
    return response


# ── Global error handler ──────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("unhandled_exception", exc=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "code": "INTERNAL_ERROR"},
    )


# ── Serve uploaded images as static files ─────────────────────────────────────
import os
os.makedirs(settings.images_dir, exist_ok=True)
os.makedirs(settings.audio_dir, exist_ok=True)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(entries.router)
app.include_router(events.router)
app.include_router(narrative.router)
app.include_router(mlops.router)

# Sentry (optional)
if settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        traces_sample_rate=0.2,
    )


@app.on_event("startup")
async def startup_event() -> None:
    log.info("lifedirector_starting", env=settings.app_env)


@app.on_event("shutdown")
async def shutdown_event() -> None:
    log.info("lifedirector_shutdown")
