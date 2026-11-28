"""Minimal FastAPI entrypoint for Phase 0 environment verification."""

from fastapi import FastAPI

from .config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="ZameenGuard property due-diligence API (not legal advice).",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}

