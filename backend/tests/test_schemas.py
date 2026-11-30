"""Unit tests for Pydantic schemas, ProvincePack, and CNIC masking validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

try:
    from backend.schemas import (
        MANDATORY_DISCLAIMER,
        AuthorityRef,
        CandidateFinding,
        CasePlan,
        CaseRecord,
        DocumentIntelligenceOutput,
        DocumentType,
        EvidenceItem,
        ExtractedField,
        ForensicsOutput,
        LanguageCode,
        LegalCitation,
        LegalKnowledgeOutput,
        NormalizedArea,
        PartyInfo,
        ProvincePack,
        ReportOutput,
        ReviewedFinding,
        RiskLevel,
        Severity,
        SkepticOutput,
        SkepticVerdict,
        SourceRegion,
        StampDutyRule,
        ValuationEntry,
        contains_unmasked_cnic,
        mask_cnic,
        redact_cnics_in_text,
    )
except ModuleNotFoundError:
    from schemas import (
        MANDATORY_DISCLAIMER,
        AuthorityRef,
        CandidateFinding,
        CasePlan,
        CaseRecord,
        DocumentIntelligenceOutput,
        DocumentType,
        EvidenceItem,
        ExtractedField,
        ForensicsOutput,
        LanguageCode,
        LegalCitation,
        LegalKnowledgeOutput,
        NormalizedArea,
        PartyInfo,
        ProvincePack,
        ReportOutput,
        ReviewedFinding,
        RiskLevel,
        Severity,
        SkepticOutput,
        SkepticVerdict,
        SourceRegion,
        StampDutyRule,
        ValuationEntry,
        contains_unmasked_cnic,
        mask_cnic,
        redact_cnics_in_text,
    )


def test_mask_cnic_formats_last_four_digits_only() -> None:
    """mask_cnic handles hyphenated, compact, Urdu-digit, and pre-masked CNICs."""
    assert mask_cnic("35202-1234567-1") == "*****-****567-1"
    assert mask_cnic("3520212345671") == "*****-****567-1"
    assert mask_cnic("۳۵۲۰۲-۱۲۳۴۵۶۷-۱") == "*****-****567-1"
    assert mask_cnic("*****-****567-1") == "*****-****567-1"


def test_mask_cnic_rejects_invalid_length() -> None:
    """Invalid CNIC strings fail clearly."""
    with pytest.raises(ValueError, match="13 digits"):
        mask_cnic("12345-67")


def test_redact_cnics_in_text() -> None:
    """Arbitrary text redacts both hyphenated and compact 13-digit CNICs."""
    raw = "Seller CNIC 35202-1234567-1 and buyer 6110198765432 verified."
    redacted = redact_cnics_in_text(raw)
    assert "35202-1234567-1" not in redacted
    assert "6110198765432" not in redacted
    assert "*****-****567-1" in redacted
    assert "*****-****543-2" in redacted
    assert not contains_unmasked_cnic(redacted)


def test_party_info_rejects_unmasked_cnic() -> None:
    """Schemas must refuse unmasked 13-digit CNICs."""
    with pytest.raises(ValidationError, match="masked"):
        PartyInfo(name="Tariq Mahmood", cnic_masked="35202-1234567-1")

    valid = PartyInfo(name="Tariq Mahmood", cnic_masked="*****-****567-1")
    assert valid.cnic_masked == "*****-****567-1"


def test_extracted_field_rejects_unmasked_cnic_in_value_or_excerpt() -> None:
    """ExtractedField rejects raw 13-digit CNICs in value or source_region.raw_excerpt."""
    with pytest.raises(ValidationError, match="Unmasked 13-digit CNIC"):
        ExtractedField(value="35202-1234567-1", confidence=0.9)

    with pytest.raises(ValidationError, match="Unmasked 13-digit CNIC"):
        ExtractedField(
            value="*****-****567-1",
            confidence=0.9,
            source_region=SourceRegion(page=1, raw_excerpt="CNIC: 3520212345671"),
        )


def test_agent_and_province_pack_schemas_roundtrip() -> None:
    """All 6 agent I/O models and ProvincePack validate cleanly."""
    pack = ProvincePack(
        province_id="punjab",
        display_name="Punjab (PLRA / e-Stamp)",
        default_marla_sqft=225.0,
        stamp_duty_rules=[
            StampDutyRule(
                instrument_type="registry_deed",
                rate_percent=1.0,
                fixed_fee_pkr=1000.0,
                source_url="https://es.punjab.gov.pk",
                verified=False,
            )
        ],
        valuation_tables=[
            ValuationEntry(
                district="Lahore",
                tehsil="Model Town",
                locality="Synthetic Block A",
                unit="marla",
                rate_pkr=1_500_000.0,
                effective_year="2026",
                source_url="https://es.punjab.gov.pk",
                verified=False,
            )
        ],
        authorities=[
            AuthorityRef(
                name="Punjab Land Records Authority (PLRA)",
                portal_url="https://onlinefard.punjab-zameen.gov.pk",
                verification_steps=["Verify Fard ID and verification code online."],
            )
        ],
    )

    case = CaseRecord(case_id="case_001", owner_uid="uid_1", title="Synthetic Case")
    extraction = DocumentIntelligenceOutput(
        document_id="doc_001",
        document_type=DocumentType.FARD,
        language_detected="mixed",
        overall_confidence=0.92,
        fields={
            "total_area": ExtractedField(
                value=NormalizedArea(marla=5.0).model_dump(),
                confidence=0.95,
            )
        },
    )
    plan = CasePlan(
        case_id=case.case_id,
        present_document_types=[DocumentType.FARD],
        missing_document_types=[DocumentType.REGISTRY_DEED],
        applicable_check_ids=["FOR-007"],
        legal_topics_needed=["plra_fard"],
    )
    finding = CandidateFinding(
        finding_id="find_001",
        check_id="FOR-008",
        title="Potential under-declaration vs. reference table",
        severity=Severity.MEDIUM,
        confidence=0.88,
        evidence=[
            EvidenceItem(
                document_id="doc_002",
                field="declared_consideration_pkr",
                observed=4_000_000,
                expected=7_500_000,
                confidence=0.9,
            )
        ],
        details="Declared price below unverified reference rate.",
        uses_unverified_rate=True,
    )
    forensics_out = ForensicsOutput(findings=[finding])
    citation = LegalCitation(
        act="Stamp Act, 1899",
        section="Section 27-A",
        summary="Duty assessed on higher of declared price or DC rate.",
        source_url="https://es.punjab.gov.pk",
        verified=True,
    )
    legal_out = LegalKnowledgeOutput(citations=[citation])
    skeptic_out = SkepticOutput(
        reviewed_findings=[
            ReviewedFinding(
                finding_id="find_001",
                check_id="FOR-008",
                title=finding.title,
                initial_severity=Severity.MEDIUM,
                final_severity=Severity.LOW,
                verdict=SkepticVerdict.DOWNGRADED,
                reason="Valuation entry has verified=false.",
                evidence_quality_score=0.65,
                confidence=0.82,
                evidence=finding.evidence,
                legal_citations=[citation],
                uses_unverified_rate=True,
            )
        ]
    )
    report = ReportOutput(
        overall_risk_level=RiskLevel.LOW,
        executive_summary_en="One unverified valuation note flagged.",
        executive_summary_ur="ایک غیر تصدیق شدہ ویلیوایشن نوٹ ملا ہے۔",
        findings_section=skeptic_out.reviewed_findings,
        unverified_notices=["Reference valuation entry is unverified."],
    )

    assert len(forensics_out.findings) == 1
    assert len(legal_out.citations) == 1
    assert plan.case_id == "case_001"
    assert pack.province_id == "punjab"
    assert report.disclaimer == MANDATORY_DISCLAIMER
    assert LanguageCode.EN.value == "en"
