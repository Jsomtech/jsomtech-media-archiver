"""Aggregate FastAPI API router mounted under /api."""

from fastapi import APIRouter

from backend.api import (
    behance,
    collections,
    connection,
    dashboard,
    downloader,
    duplicates,
    exports,
    gallery,
    posts,
    settings,
)

api_router = APIRouter(prefix="/api")

api_router.include_router(dashboard.router)
api_router.include_router(connection.router)
api_router.include_router(posts.router)
api_router.include_router(gallery.router)
api_router.include_router(downloader.router)
api_router.include_router(duplicates.router)
api_router.include_router(collections.router)
api_router.include_router(behance.router)
api_router.include_router(exports.router)
api_router.include_router(settings.router)
