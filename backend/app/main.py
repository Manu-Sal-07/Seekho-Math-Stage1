from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import doubts, health, me, read, session, verify, voice
from app.core.security import Edge, purge_old_photos
from app.core.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Seekho Maths Tutor",
        version="0.1.0",
        description="Finds where a student's handwritten working broke and guides the fix.",
    )
    app.add_middleware(
        Edge,
        trust_proxy=settings.config.get("security", {}).get("trust_proxy", False),
        enabled=settings.config.get("security", {}).get("edge", True),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Student-Id"],
    )
    purge_old_photos(settings.storage_path / "photos", settings.image_retention_days)
    app.include_router(health.router)
    app.include_router(read.router)
    app.include_router(verify.router)
    app.include_router(session.router)
    app.include_router(voice.router)
    app.include_router(me.router)
    app.include_router(doubts.router)
    return app


app = create_app()
