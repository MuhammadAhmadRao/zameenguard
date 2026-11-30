"""Pydantic Input/Output contract schemas for all 6 ADK agents."""

from __future__ import annotations

from pydantic import Field

from .common import (
    MANDATORY_DISCLAIMER,
    ChecklistItem,
    DetectedLanguage,
    DocumentType,
    EvidenceItem,
    ExtractedField,
    LanguageCode,
    LegalCitation,
    ProvincePack,
    RiskLevel,
    Severity,
    SkepticVerdict,
    StrictModel,
)


class DocumentIntelligenceInput(StrictModel):
    """Input to DocumentIntelAgent."""

    case_id: str
    document_id: str
    storage_uri: str
    mime_type: str
    document_type_hint: DocumentType | None = None


class DocumentIntelligenceOutput(StrictModel):
    """Structured extraction output produced by DocumentIntelAgent."""

    document_id: str
    document_type: DocumentType
    language_detected: DetectedLanguage
    overall_confidence: float = Field(ge=0.0, le=1.0)
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class OrchestratorInput(StrictModel):
    """Input to OrchestratorAgent after HITL extraction confirmation."""

    case_id: str
    province: str = "punjab"
    confirmed_extractions: list[DocumentIntelligenceOutput] = Field(default_factory=list)
    preferred_language: LanguageCode = LanguageCode.EN


class CasePlan(StrictModel):
    """Structured case plan written to Session.state['case_plan']."""

    case_id: str
    present_document_types: list[DocumentType] = Field(default_factory=list)
    missing_document_types: list[DocumentType] = Field(default_factory=list)
    applicable_check_ids: list[str] = Field(default_factory=list)
    legal_topics_needed: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


OrchestratorOutput = CasePlan


class SkippedCheck(StrictModel):
    """Deterministic check skipped due to incomplete document bundle."""

    check_id: str
    reason: str


class CandidateFinding(StrictModel):
    """Candidate fraud finding raised by ForensicsAgent before Skeptic review."""

    finding_id: str
    check_id: str
    title: str
    severity: Severity
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    details: str
    uses_unverified_rate: bool = False


class ForensicsInput(StrictModel):
    """Input to ForensicsAgent."""

    case_plan: CasePlan
    confirmed_extractions: list[DocumentIntelligenceOutput]
    province_pack: ProvincePack


class ForensicsOutput(StrictModel):
    """Output from ForensicsAgent."""

    findings: list[CandidateFinding] = Field(default_factory=list)
    skipped_checks: list[SkippedCheck] = Field(default_factory=list)
    execution_notes: list[str] = Field(default_factory=list)


class LegalKnowledgeInput(StrictModel):
    """Input to LegalKnowledgeAgent."""

    legal_topics_needed: list[str] = Field(default_factory=list)
    candidate_check_ids: list[str] = Field(default_factory=list)
    province: str = "punjab"


class LegalKnowledgeOutput(StrictModel):
    """Output from LegalKnowledgeAgent."""

    citations: list[LegalCitation] = Field(default_factory=list)
    unverified_references: list[str] = Field(default_factory=list)


class ReviewedFinding(StrictModel):
    """Skeptic-reviewed finding with explicit verdict and evidence score."""

    finding_id: str
    check_id: str
    title: str
    initial_severity: Severity
    final_severity: Severity
    verdict: SkepticVerdict
    reason: str
    evidence_quality_score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    legal_citations: list[LegalCitation] = Field(default_factory=list)
    uses_unverified_rate: bool = False


class SkepticInput(StrictModel):
    """Input to SkepticAgent."""

    candidate_findings: list[CandidateFinding] = Field(default_factory=list)
    confirmed_extractions: list[DocumentIntelligenceOutput] = Field(default_factory=list)
    legal_citations: list[LegalCitation] = Field(default_factory=list)


class SkepticOutput(StrictModel):
    """Output from SkepticAgent."""

    reviewed_findings: list[ReviewedFinding] = Field(default_factory=list)


class ReportInput(StrictModel):
    """Input to ReportAgent."""

    case_id: str
    preferred_language: LanguageCode = LanguageCode.EN
    reviewed_findings: list[ReviewedFinding] = Field(default_factory=list)
    legal_citations: list[LegalCitation] = Field(default_factory=list)
    skipped_checks: list[SkippedCheck] = Field(default_factory=list)
    province_pack: ProvincePack


class ReportOutput(StrictModel):
    """Final bilingual risk report produced by ReportAgent."""

    disclaimer: str = MANDATORY_DISCLAIMER
    overall_risk_level: RiskLevel
    executive_summary_en: str
    executive_summary_ur: str
    findings_section: list[ReviewedFinding] = Field(default_factory=list)
    verification_checklist: list[ChecklistItem] = Field(default_factory=list)
    unverified_notices: list[str] = Field(default_factory=list)
    pdf_storage_uri: str = ""

