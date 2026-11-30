"""Shared dependency container for repositories, blob storage, rate limiting, and tasks."""

from __future__ import annotations

import asyncio
import os
from functools import lru_cache

try:
    from backend.repositories import (
        BlobStorage,
        CaseRepository,
        FirestoreCaseRepository,
        GCSBlobStorage,
        InMemoryBlobStorage,
        InMemoryCaseRepository,
    )
except ModuleNotFoundError:
    from repositories import (
        BlobStorage,
        CaseRepository,
        FirestoreCaseRepository,
        GCSBlobStorage,
        InMemoryBlobStorage,
        InMemoryCaseRepository,
    )

from .config import Settings, get_settings
from .rate_limit import SlidingWindowRateLimiter


class AppContainer:
    """Holds singleton service dependencies for the FastAPI application."""

    def __init__(self, settings: Settings) -> None:
        use_cloud = bool(
            (os.environ.get("K_SERVICE") or settings.app_env.lower() == "production")
            and settings.gcs_bucket
        )
        if use_cloud:
            self.repo: CaseRepository = FirestoreCaseRepository(
                project_id=settings.gcp_project_id,
                database=settings.firestore_database,
            )
            self.blobs: BlobStorage = GCSBlobStorage(
                bucket_name=settings.gcs_bucket,
                project_id=settings.gcp_project_id,
            )
        else:
            self.repo = InMemoryCaseRepository()
            self.blobs = InMemoryBlobStorage()

        self.rate_limiter = SlidingWindowRateLimiter(
            max_requests_per_minute=settings.rate_limit_requests_per_minute
        )
        self.background_tasks: dict[str, asyncio.Task[None]] = {}


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    """Return cached singleton AppContainer."""
    return AppContainer(get_settings())

