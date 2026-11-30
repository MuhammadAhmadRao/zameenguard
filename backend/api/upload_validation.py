"""Magic-byte and file-size validation for uploaded property documents."""

from __future__ import annotations

try:
    from backend.schemas import ALLOWED_UPLOAD_MIME_TYPES
except ModuleNotFoundError:
    from schemas import ALLOWED_UPLOAD_MIME_TYPES

from .errors import ApiError

_MIME_TO_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "application/pdf": "pdf",
}


def detect_mime_from_magic_bytes(data: bytes) -> str | None:
    """Detect allowed image/PDF MIME type purely from leading magic bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def validate_uploaded_file(
    data: bytes,
    declared_content_type: str | None,
    max_upload_bytes: int,
) -> tuple[str, str]:
    """Validate upload non-empty size, magic bytes, and declared MIME compatibility."""
    if not data:
        raise ApiError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Uploaded file is empty.",
        )

    if len(data) > max_upload_bytes:
        raise ApiError(
            status_code=413,
            code="UPLOAD_TOO_LARGE",
            message=f"Uploaded file exceeds the {max_upload_bytes} byte limit.",
            details={"max_bytes": max_upload_bytes, "actual_bytes": len(data)},
        )

    detected_mime = detect_mime_from_magic_bytes(data)
    if detected_mime is None or detected_mime not in ALLOWED_UPLOAD_MIME_TYPES:
        raise ApiError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Only JPEG, PNG, WEBP, and PDF files are supported.",
            details={"allowed_mime_types": sorted(ALLOWED_UPLOAD_MIME_TYPES)},
        )

    normalized_declared = (declared_content_type or "").split(";")[0].strip().lower()
    if (
        normalized_declared
        and normalized_declared != "application/octet-stream"
        and normalized_declared != detected_mime
    ):
        raise ApiError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Declared Content-Type does not match file signature.",
            details={
                "declared_mime": normalized_declared,
                "detected_mime": detected_mime,
            },
        )

    return detected_mime, _MIME_TO_EXT[detected_mime]

