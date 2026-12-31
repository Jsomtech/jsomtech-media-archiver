"""FastAPI application entrypoint for JSOMTECH MEDIA ARCHIVE."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.router import api_router
from backend.app.config import configure_logging, get_settings
from backend.database.session import init_db
from backend.services.container import ServiceContainer, build_default_container


def create_app(services: Optional[ServiceContainer] = None) -> FastAPI:
    """Create and configure the JSOMTECH MEDIA ARCHIVE FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db()
        container = services or build_default_container()
        container.storage.ensure_structure()
        configure_logging(container.storage.logs_dir)
        container.downloader.recover_interrupted_jobs()
        app.state.services = container
        yield
        await container.downloader.shutdown()

    app = FastAPI(
        title=settings.app_name,
        description=(
            f"{settings.app_tagline} — Official Meta Graph API Facebook Page Poster "
            f"Downloader & Digital Asset Archiving System for {settings.company_name}."
        ),
        version="1.0.0",
        docs_url="/api/docs" if settings.is_debug else None,
        redoc_url="/api/redoc" if settings.is_debug else None,
        lifespan=lifespan,
    )

    allowed_origins = [
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    if settings.frontend_url and settings.frontend_url not in allowed_origins:
        allowed_origins.append(settings.frontend_url)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=r"^chrome-extension://[a-z]{32}$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/api/health", tags=["System"])
    def health_check() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "tagline": settings.app_tagline,
            "company": settings.company_name,
            "website": settings.company_website,
            "facebook_page": settings.facebook_page_url,
            "env": settings.app_env,
        }

    app.include_router(api_router)

    # Serve compiled frontend bundle when running unified production server
    frontend_dist = settings.repo_root / "frontend" / "dist"
    if frontend_dist.exists() and (frontend_dist / "index.html").exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "Not found"})
            candidate = (frontend_dist / full_path).resolve()
            try:
                candidate.relative_to(frontend_dist.resolve())
                if candidate.is_file():
                    return FileResponse(candidate)
            except ValueError:
                pass
            return FileResponse(frontend_dist / "index.html")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=cfg.backend_host,
        port=cfg.backend_port,
        reload=cfg.is_debug,
    )
