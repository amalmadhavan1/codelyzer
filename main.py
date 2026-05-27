import logging
import os
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.middleware import RequestLoggingMiddleware
from app.core.exceptions import register_exception_handlers
from app.services.groq_llm_service import GroqLLMService
from app.services.chunking_service import ChunkingService
from app.services.java_analysis_service import JavaAnalysisService

configure_logging()
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="GitHub codebase analysis API for Java Spring Boot repositories using Groq LLMs.",
    )

    # CORS — tighten origins in production via env var
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(o) for o in os.environ.get("CORS_ALLOWED_ORIGINS", "*").split(",")],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    # Structured request logging middleware
    app.add_middleware(RequestLoggingMiddleware)

    # Register routers
    app.include_router(router, prefix="/api/v1")

    # Exception handlers
    register_exception_handlers(app)

    # Startup and shutdown events
    @app.on_event("startup")
    async def _startup() -> None:
        logger.info("Starting %s v%s", settings.app_name, settings.app_version)
        # create workdir
        settings.repo_workdir.mkdir(parents=True, exist_ok=True)

        # initialize shared services and attach to app state for DI
        try:
            app.state.llm_service = GroqLLMService()
        except Exception:
            logger.exception("Failed to initialize Groq LLM service; continuing without it")
            app.state.llm_service = None

        app.state.chunker = ChunkingService()

        try:
            app.state.java_analyzer = JavaAnalysisService()
        except Exception:
            logger.exception("Failed to initialize Java analysis service; routes will create ephemeral analyzer")
            app.state.java_analyzer = None

        # Repository loader attached to app.state for DI across routes
        try:
            from app.services.repo_loader import RepositoryLoader

            app.state.repo_loader = RepositoryLoader(workdir=settings.repo_workdir / "repositories")
        except Exception:
            logger.exception("Failed to initialize RepositoryLoader; routes will create ephemeral loaders")
            app.state.repo_loader = None

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        logger.info("Shutting down %s", settings.app_name)
        # best-effort cleanup of stateful clients
        try:
            client = getattr(app.state, "llm_service", None)
            if client and hasattr(client, "close"):
                client.close()
        except Exception:
            logger.exception("Error closing LLM client")

    return app


app = create_app()


@app.get("/", tags=["root"], include_in_schema=False)
async def root() -> Any:
    return {"status": "ready", "version": settings.app_version}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 8000)),
        log_level=os.environ.get("LOG_LEVEL", "info"),
        reload=os.environ.get("DEV_RELOAD", "false").lower() in ("1", "true"),
    )
