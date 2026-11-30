"""Firestore persistence record schemas matching docs/DATA_MODEL.md."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import Field

from .common import (
    MANDATORY_DISCLAIMER,
    AuditEventType,
    CaseStatus,
    ChecklistItem,
    DetectedLanguage,
    DocumentType,
    EvidenceItem,
    ExtractedField,
    ExtractionStatus,
    LanguageCode,
    LegalCitation,
    RiskLevel,
    Severity,
    SkepticVerdict,
    StrictModel,
)


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class CaseRecord(StrictModel):
    """Firestore `cases/{case_id}` document schema."""

    case_id: str
    owner_uid: str
    title: str = Field(min_length=1, max_length=160)
    province: str = "punjab"
    preferred_language: LanguageCode = LanguageCode.EN
    status: CaseStatus = CaseStatus.CREATED
    document_count: int = Field(default=0, ge=0)
    summary_risk_level: RiskLevel | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class DocumentRecord(StrictModel):
    """Firestore `cases/{case_id}/documents/{document_id}` document schema."""

    document_id: str
    case_id: str
    document_type_hint: DocumentType | None = None
    detected_type: DocumentType | None = None
    storage_uri: str
    mime_type: str
    size_bytes: int = Field(gt=0)
    extraction_status: ExtractionStatus = ExtractionStatus.PENDING
    uploaded_at: datetime = Field(default_factory=utc_now)


class ExtractionRecord(StrictModel):
    """Firestore `cases/{case_id}/extractions/{document_id}` document schema."""

    document_id: str
    document_type: DocumentType
    language_detected: DetectedLanguage = DetectedLanguage.MIXED
    overall_confidence: float = Field(ge=0.0, le=1.0)
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    user_edited_fields: list[str] = Field(default_factory=list)
    confirmed_by_user: bool = False
    confirmed_at: datetime | None = None


class FindingRecord(StrictModel):
    """Firestore `cases/{case_id}/findings/{finding_id}` document schema."""

    finding_id: str
    check_id: str
    title: str
    initial_severity: Severity
    final_severity: Severity
    skeptic_verdict: SkepticVerdict
    skeptic_reason: str
    evidence_quality_score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    legal_citations: list[LegalCitation] = Field(default_factory=list)
    uses_unverified_rate: bool = False


class ReportRecord(StrictModel):
    """Firestore `cases/{case_id}/reports/{report_id}` document schema."""

    report_id: str
    language: LanguageCode = LanguageCode.EN
    disclaimer: str = MANDATORY_DISCLAIMER
    overall_risk_level: RiskLevel
    executive_summary_en: str
    executive_summary_ur: str
    verification_checklist: list[ChecklistItem] = Field(default_factory=list)
    unverified_notices: list[str] = Field(default_factory=list)
    pdf_storage_uri: str
    created_at: datetime = Field(default_factory=utc_now)


class AuditEventRecord(StrictModel):
    """Firestore `cases/{case_id}/audit_events/{event_id}` document schema."""

    event_id: int = Field(ge=1)
    event_type: AuditEventType
    agent_name: str
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)

