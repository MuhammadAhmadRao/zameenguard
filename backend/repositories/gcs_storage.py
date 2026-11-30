"""Google Cloud Storage implementation of BlobStorage (used in cloud environments)."""

from __future__ import annotations

import asyncio

from google.cloud import storage

from .base import BlobStorage


class GCSBlobStorage(BlobStorage):
    """GCS-backed BlobStorage using ADC / Cloud Run service account."""

    def __init__(self, bucket_name: str, project_id: str | None = None) -> None:
        self._bucket_name = bucket_name
        self._project_id = project_id
        self._client: storage.Client | None = None

    def _bucket(self) -> storage.Bucket:
        if not self._bucket_name:
            raise ValueError("GCS_BUCKET must be configured before using GCSBlobStorage.")
        if self._client is None:
            self._client = storage.Client(project=self._project_id)
        return self._client.bucket(self._bucket_name)

    async def put_bytes(self, uri: str, data: bytes, content_type: str) -> None:
        def _upload() -> None:
            blob = self._bucket().blob(uri)
            blob.upload_from_string(data, content_type=content_type)

        await asyncio.to_thread(_upload)

    async def get_bytes(self, uri: str) -> bytes | None:
        def _download() -> bytes | None:
            blob = self._bucket().blob(uri)
            if not blob.exists():
                return None
            return blob.download_as_bytes()

        return await asyncio.to_thread(_download)

    async def delete_prefix(self, prefix: str) -> int:
        def _delete_all() -> int:
            bucket = self._bucket()
            blobs = list(bucket.list_blobs(prefix=prefix))
            if not blobs:
                return 0
            bucket.delete_blobs(blobs)
            return len(blobs)

        return await asyncio.to_thread(_delete_all)

