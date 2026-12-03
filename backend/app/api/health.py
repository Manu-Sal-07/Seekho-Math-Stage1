from fastapi import APIRouter

from app.core.settings import get_settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness plus which providers have keys configured (never the keys)."""
    settings = get_settings()
    models = settings.config.get("models", {})
    return {
        "status": "ok",
        "providers_configured": settings.provider_configured(),
        "models": {role: m.get("primary", {}).get("id") for role, m in models.items()},
    }
