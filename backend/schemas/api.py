"""FastAPI request and response schemas matching docs/API.md."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from .common import (
    MANDATORY_DISCLAIMER,
    CaseStatus,
    ChecklistItem,
    DocumentType,
    ExtractionStatus,
    LanguageCode,
    RiskLevel,
    SafeFieldValue,
    StrictModel,
)
from .records import DocumentRecord, ExtractionRecord, FindingRecord


class HealthResponse(StrictModel):
    """Health check response."""

    status: str = "ok"


class CreateCaseRequest(StrictModel):
    """Body for POST /api/v1/cases."""

    title: str = Field(min_length=1, max_length=160)
    province: str = Field(default="punjab", min_length=2, max_length=32)
    preferred_language: LanguageCode = LanguageCode.EN


class CreateCaseResponse(StrictModel):
    """Response for POST /api/v1/cases."""

    case_id: str
    status: CaseStatus
    province: str
    preferred_language: LanguageCode
    created_at: datetime


class CaseSummary(StrictModel):
    """Summary entry returned by GET /api/v1/cases."""

    case_id: str
    title: str
    status: CaseStatus
    province: str
    preferred_language: LanguageCode
    summary_risk_level: RiskLevel | None = None
    document_count: int
    updated_at: datetime


class CaseListResponse(StrictModel):
    """Response for GET /api/v1/cases."""

    cases: list[CaseSummary] = Field(default_factory=list)


class CaseDetailResponse(StrictModel):
    """Response for GET /api/v1/cases/{case_id}."""

    case_id: str
    title: str
    province: str
    preferred_language: LanguageCode
    status: CaseStatus
    document_count: int
    summary_risk_level: RiskLevel | None = None
    documents: list[DocumentRecord] = Field(default_factory=list)
    extractions: list[ExtractionRecord] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    disclaimer: str = MANDATORY_DISCLAIMER


class UploadDocumentResponse(StrictModel):
    """Response for POST /api/v1/cases/{case_id}/documents."""

    document_id: str
    mime_type: str
    size_bytes: int
    extraction_status: ExtractionStatus


class ExtractTriggerResponse(StrictModel):
    """Response for POST /api/v1/cases/{case_id}/extract."""

    case_id: str
    status: CaseStatus


class PatchExtractionRequest(StrictModel):
    """Body for PATCH /api/v1/cases/{case_id}/extractions/{document_id}."""

    field_overrides: dict[str, Any] = Field(default_factory=dict)
    confirmed: bool = True
    document_type: DocumentType | None = None


class AnalyzeRequest(StrictModel):
    """Body for POST /api/v1/cases/{case_id}/analyze."""

    preferred_language: LanguageCode | None = None
    confirm_all: bool = True


class AnalyzeTriggerResponse(StrictModel):
    """Response for POST /api/v1/cases/{case_id}/analyze."""

    case_id: str
    status: CaseStatus


class ReportResponse(StrictModel):
    """Response for GET /api/v1/cases/{case_id}/report."""

    report_id: str
    case_id: str
    language: LanguageCode
    disclaimer: str = MANDATORY_DISCLAIMER
    overall_risk_level: RiskLevel
    executive_summary_en: str
    executive_summary_ur: str
    findings: list[FindingRecord] = Field(default_factory=list)
    verification_checklist: list[ChecklistItem] = Field(default_factory=list)
    unverified_notices: list[str] = Field(default_factory=list)
    pdf_download_url: str
    created_at: datetime
    safe_note: SafeFieldValue | None = None

