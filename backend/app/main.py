import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import asyncio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
import uvicorn

from .config.db import engine, Base, IS_SQLITE
from .config.settings import get_settings
from .models import awaaz_model  # noqa: F401 - ensures awaaz_saved_summaries table is registered
from .routes import awaaz_routes, medora_routes, voice_routes
from .services.rate_limiter import SlidingWindowRateLimiter, resolve_client_ip
from .services.voice_service import IndicTTSService

settings = get_settings()
settings.validate_runtime_security()

# Initialize SevaSetu Awaaz tables (consent-gated summaries only; no mandatory user profiles)
try:
    Base.metadata.create_all(bind=engine)
    if IS_SQLITE:
        with engine.connect() as conn:
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(awaaz_saved_summaries);")).fetchall()]
            if "owner_token_hash" not in cols:
                conn.execute(text("ALTER TABLE awaaz_saved_summaries ADD COLUMN owner_token_hash VARCHAR(64);"))
                conn.commit()
    else:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE awaaz_saved_summaries ADD COLUMN IF NOT EXISTS owner_token_hash VARCHAR(64);"))
            conn.commit()
except Exception as e:
    if settings.is_production:
        raise RuntimeError(f"Production database initialization failed: {e}") from e
    print(f"⚠️ Notice: DB initialization notice: {e}")

app = FastAPI(
    title="SevaSetu Awaaz API",
    description="Multilingual voice-first patient communication assistant (Marathi, Hindi, Indian English).",
)
print(f"[INFO] SevaSetu Awaaz backend initializing (env={settings.ENVIRONMENT})...")

allowed_origins = settings.get_allowed_origins()
cors_kwargs = dict(
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Awaaz-CSRF", "X-Awaaz-Token", "X-Awaaz-Tokens"],
    expose_headers=[
        "X-TTS-Engine",
        "X-TTS-Language",
        "X-TTS-Voice",
        "X-Detected-Language",
        "X-RateLimit-Category",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Backend",
    ],
)
if not settings.is_production:
    cors_kwargs["allow_origin_regex"] = r"^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$"

app.add_middleware(CORSMiddleware, **cors_kwargs)

rate_limiter = SlidingWindowRateLimiter(redis_url=settings.REDIS_URL)
_trusted_proxy_ips = settings.get_trusted_proxy_ips()


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path or ""
    rate_meta = None

    if path.startswith("/api/") and request.method != "OPTIONS":
        client_ip = resolve_client_ip(request, _trusted_proxy_ips)
        allowed, category, remaining, limit, backend_mode = await rate_limiter.check(client_ip, path)
        rate_meta = (category, remaining, limit, backend_mode)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a moment and try again."},
                headers={
                    "Retry-After": "60",
                    "X-RateLimit-Category": category,
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Backend": backend_mode,
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Referrer-Policy": "strict-origin-when-cross-origin",
                },
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if rate_meta:
        category, remaining, limit, backend_mode = rate_meta
        response.headers["X-RateLimit-Category"] = category
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Backend"] = backend_mode
    return response


@app.on_event("startup")
async def startup_event():
    try:
        asyncio.create_task(IndicTTSService.warmup_indian_greetings())
    except Exception as e:
        print(f"⚠️ Indian TTS greeting warmup notice: {e}")


app.include_router(awaaz_routes.router, prefix="/api")
app.include_router(voice_routes.router, prefix="/api")
app.include_router(medora_routes.router, prefix="/api")


@app.get("/")
@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "SevaSetu Awaaz Backend",
        "environment": settings.ENVIRONMENT,
        "rate_limiter_backend": rate_limiter.active_backend,
        "languages": ["mr", "hi", "en"],
    }


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
