from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, me, read, session, verify, voice
from app.core.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Seekho Maths Tutor",
        version="0.1.0",
        description="Finds where a student's handwritten working broke and guides the fix.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Idempotency-Key"],
    )
    app.include_router(health.router)
    app.include_router(read.router)
    app.include_router(verify.router)
    app.include_router(session.router)
    app.include_router(voice.router)
    app.include_router(me.router)
    return app


app = create_app()
