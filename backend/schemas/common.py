"""Shared Pydantic schemas, enums, CNIC masking, and ProvincePack models."""

from __future__ import annotations

import re
from enum import Enum
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

MANDATORY_DISCLAIMER = (
    "ZameenGuard is an automated property due-diligence assistant for Pakistan. "
    "It is NOT legal advice and does not replace verification by a qualified "
    "property lawyer, patwari, Arazi Record Center, or sub-registrar."
)

ALLOWED_UPLOAD_MIME_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/pdf",
    }
)

_UNICODE_DIGIT_TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_HYPHENATED_CNIC_RE = re.compile(r"(?<!\d)(\d{5})[-\s](\d{7})[-\s](\d)(?!\d)")
_COMPACT_CNIC_RE = re.compile(r"(?<!\d)(\d{13})(?!\d)")
_MASKED_CNIC_RE = re.compile(r"^\*{5}-\*{4}\d{3}-\d$")


class CaseStatus(str, Enum):
    """Lifecycle status of a due-diligence case."""

    CREATED = "CREATED"
    EXTRACTING = "EXTRACTING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    ANALYZING = "ANALYZING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DocumentType(str, Enum):
    """Supported Pakistani property document types."""

    FARD = "fard"
    REGISTRY_DEED = "registry_deed"
    STAMP_PAPER = "stamp_paper"
    SALE_AGREEMENT = "sale_agreement"
    ONLINE_VERIFICATION = "online_verification"


class ExtractionStatus(str, Enum):
    """Per-document extraction lifecycle state."""

    PENDING = "PENDING"
    EXTRACTED = "EXTRACTED"
    UNREADABLE = "UNREADABLE"
    CONFIRMED = "CONFIRMED"


class LanguageCode(str, Enum):
    """User-facing UI/report language selection."""

    EN = "en"
    UR = "ur"


class DetectedLanguage(str, Enum):
    """Language detected inside an uploaded document."""

    UR = "ur"
    EN = "en"
    MIXED = "mixed"


class Severity(str, Enum):
    """Finding severity level."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    DISMISSED = "DISMISSED"


class RiskLevel(str, Enum):
    """Overall case/report risk classification."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    CLEAR = "CLEAR"


class SkepticVerdict(str, Enum):
    """Adversarial verification verdict emitted by the Skeptic agent."""

    CONFIRMED = "confirmed"
    DOWNGRADED = "downgraded"
    DISMISSED = "dismissed"


class AuditEventType(str, Enum):
    """Ordered timeline/SSE event types."""

    EXTRACTION_STARTED = "extraction_started"
    DOCUMENT_EXTRACTED = "document_extracted"
    REVIEW_REQUIRED = "review_required"
    AGENT_STARTED = "agent_started"
    TOOL_CALLED = "tool_called"
    FINDING_RAISED = "finding_raised"
    FINDING_DOWNGRADED = "finding_downgraded"
    REPORT_READY = "report_ready"
    PIPELINE_FAILED = "pipeline_failed"


class MarlaBasis(str, Enum):
    """Regional square-feet-per-marla conversion standard."""

    SQFT_225 = "225_sqft"
    SQFT_272_25 = "272.25_sqft"
    UNKNOWN = "unknown"


class PartyRelationship(str, Enum):
    """Normalized relationship qualifier on Pakistani property instruments."""

    SON_OF = "son_of"
    DAUGHTER_OF = "daughter_of"
    WIFE_OF = "wife_of"
    UNKNOWN = "unknown"


def _normalize_digits(text: str) -> str:
    return text.translate(_UNICODE_DIGIT_TRANSLATION)


def mask_cnic(raw_cnic: str) -> str:
    """Mask a Pakistani 13-digit CNIC, preserving at most the last 4 digits."""
    normalized = _normalize_digits(raw_cnic).strip()
    if _MASKED_CNIC_RE.match(normalized):
        return normalized
    digits = re.sub(r"\D", "", normalized)
    if len(digits) != 13:
        raise ValueError("CNIC must contain exactly 13 digits or be pre-masked.")
    return f"*****-****{digits[9:12]}-{digits[12]}"


def contains_unmasked_cnic(text: str) -> bool:
    """Return True if text contains any unmasked 13-digit CNIC pattern."""
    normalized = _normalize_digits(text)
    return bool(
        _HYPHENATED_CNIC_RE.search(normalized) or _COMPACT_CNIC_RE.search(normalized)
    )


def redact_cnics_in_text(text: str) -> str:
    """Redact any 13-digit CNIC sequences found inside arbitrary text."""
    normalized = _normalize_digits(text)
    redacted = _HYPHENATED_CNIC_RE.sub(
        lambda m: f"*****-****{m.group(2)[4:]}-{m.group(3)}",
        normalized,
    )
    return _COMPACT_CNIC_RE.sub(
        lambda m: f"*****-****{m.group(1)[9:12]}-{m.group(1)[12]}",
        redacted,
    )


def _validate_masked_cnic(value: str) -> str:
    normalized = _normalize_digits(value).strip()
    if not _MASKED_CNIC_RE.match(normalized):
        raise ValueError(
            "CNIC must be masked in '*****-****123-4' format (max 4 trailing digits)."
        )
    return normalized


def _validate_no_raw_cnic_in_value(value: Any) -> Any:
    if isinstance(value, str) and contains_unmasked_cnic(value):
        raise ValueError("Unmasked 13-digit CNIC is forbidden in schema fields.")
    if isinstance(value, list):
        for item in value:
            _validate_no_raw_cnic_in_value(item)
    elif isinstance(value, dict):
        for nested in value.values():
            _validate_no_raw_cnic_in_value(nested)
    return value


MaskedCNIC = Annotated[str, AfterValidator(_validate_masked_cnic)]
SafeFieldValue = Annotated[Any, AfterValidator(_validate_no_raw_cnic_in_value)]


class StrictModel(BaseModel):
    """Base Pydantic model enforcing strict boundaries."""

    model_config = ConfigDict(extra="forbid")


class SourceRegion(StrictModel):
    """Bounding box and snippet provenance inside an uploaded document."""

    page: int = Field(ge=1)
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    raw_excerpt: SafeFieldValue | None = None


class ExtractedField(StrictModel):
    """Single extracted field with confidence and document provenance."""

    value: SafeFieldValue = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_region: SourceRegion | None = None


class NormalizedArea(StrictModel):
    """Pakistani land area representation with explicit marla basis."""

    kanal: float = Field(default=0.0, ge=0.0)
    marla: float = Field(default=0.0, ge=0.0)
    sq_ft: float | None = Field(default=None, ge=0.0)
    marla_basis: MarlaBasis = MarlaBasis.UNKNOWN
    normalized_sqft: float | None = Field(default=None, ge=0.0)


class PartyInfo(StrictModel):
    """Seller, buyer, or recorded owner identity with masked CNIC."""

    name: str
    father_or_husband_name: str | None = None
    relationship: PartyRelationship = PartyRelationship.UNKNOWN
    cnic_masked: MaskedCNIC | None = None
    share_fraction: str | None = None


class EvidenceItem(StrictModel):
    """Concrete document-field evidence supporting a finding."""

    document_id: str
    field: str
    observed: SafeFieldValue
    expected: SafeFieldValue = None
    confidence: float = Field(ge=0.0, le=1.0)


class LegalCitation(StrictModel):
    """Statutory or portal citation returned by LegalKnowledgeAgent."""

    act: str
    section: str
    summary: str
    source_url: str
    verified: bool


class ChecklistItem(StrictModel):
    """Actionable authority verification step for the buyer."""

    authority: str
    action_en: str
    action_ur: str
    linked_finding_ids: list[str] = Field(default_factory=list)
    priority: Severity = Severity.MEDIUM


class ErrorDetail(StrictModel):
    """Structured API error payload."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(StrictModel):
    """Top-level structured API error wrapper."""

    error: ErrorDetail


class StampDutyRule(StrictModel):
    """Provincial stamp duty rule with source provenance."""

    instrument_type: str
    rate_percent: float = Field(ge=0.0)
    fixed_fee_pkr: float = Field(default=0.0, ge=0.0)
    source_url: str
    verified: bool


class ValuationEntry(StrictModel):
    """Provincial DC/valuation benchmark entry for FOR-008."""

    district: str
    tehsil: str
    locality: str
    unit: str
    rate_pkr: float = Field(gt=0.0)
    effective_year: str
    source_url: str
    verified: bool


class AuthorityRef(StrictModel):
    """Official verification authority reference."""

    name: str
    portal_url: str
    verification_steps: list[str] = Field(default_factory=list)


class ProvincePack(StrictModel):
    """Swappable provincial rules bundle (e.g., Punjab, later ICT)."""

    province_id: str
    display_name: str
    default_marla_sqft: float = Field(gt=0.0)
    stamp_duty_rules: list[StampDutyRule] = Field(default_factory=list)
    valuation_tables: list[ValuationEntry] = Field(default_factory=list)
    authorities: list[AuthorityRef] = Field(default_factory=list)
