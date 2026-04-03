import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.config import Settings, get_settings
from lifedirector.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Liveness + dependency health check."""
    checks: dict[str, str] = {}

    # Database
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    # Ollama
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{settings.ollama_host}/api/tags")
            checks["ollama"] = "ok" if r.status_code == 200 else f"status {r.status_code}"
    except Exception as exc:
        checks["ollama"] = f"error: {exc}"

    # Whisper
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{settings.whisper_asr_url}/docs")
            checks["whisper"] = "ok" if r.status_code == 200 else f"status {r.status_code}"
    except Exception as exc:
        checks["whisper"] = f"error: {exc}"

    # fal.ai — verify key is configured (no network call needed at health time)
    checks["fal_ai"] = "ok" if settings.fal_key and settings.fal_key != "your_fal_api_key_here" else "missing FAL_KEY in env"

    all_ok = all(v == "ok" for v in checks.values())

    return {
        "status": "ok" if all_ok else "degraded",
        "checks": checks,
        "version": "0.1.0",
    }
