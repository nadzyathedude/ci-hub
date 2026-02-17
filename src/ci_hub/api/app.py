"""FastAPI application factory with lifespan, CORS, and routers."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ci_hub.api.routes import alerts, competitors, reports, ws
from ci_hub.config import get_settings
from ci_hub.utils.logging import configure_logging, get_logger

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(json_output=True)
    log.info("app_startup")
    yield
    log.info("app_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="CI Hub API",
        description="AI Competitive Intelligence Hub",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.api.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(competitors.router, prefix="/api/v1/competitors", tags=["competitors"])
    app.include_router(reports.router, prefix="/api/v1/reports", tags=["reports"])
    app.include_router(alerts.router, prefix="/api/v1/alerts", tags=["alerts"])
    app.include_router(ws.router, tags=["websocket"])

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app
