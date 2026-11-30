"""Mock extraction and analysis pipeline for local Flutter UI integration."""

from __future__ import annotations

import asyncio
import logging
from uuid import uuid4

try:
    from backend.repositories import BlobStorage, CaseRepository
    from backend.schemas import (
        MANDATORY_DISCLAIMER,
        AuditEventType,
        CaseStatus,
        ChecklistItem,
        DetectedLanguage,
        DocumentType,
        EvidenceItem,
        ExtractedField,
        ExtractionRecord,
        ExtractionStatus,
        FindingRecord,
        LanguageCode,
        LegalCitation,
        ReportRecord,
        RiskLevel,
        Severity,
        SkepticVerdict,
        SourceRegion,
    )
    from backend.schemas.records import utc_now
except ModuleNotFoundError:
    from repositories import BlobStorage, CaseRepository
    from schemas import (
        MANDATORY_DISCLAIMER,
        AuditEventType,
        CaseStatus,
        ChecklistItem,
        DetectedLanguage,
        DocumentType,
        EvidenceItem,
        ExtractedField,
        ExtractionRecord,
        ExtractionStatus,
        FindingRecord,
        LanguageCode,
        LegalCitation,
        ReportRecord,
        RiskLevel,
        Severity,
        SkepticVerdict,
        SourceRegion,
    )
    from schemas.records import utc_now

logger = logging.getLogger(__name__)

_SYNTHETIC_PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj\n"
    b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n"
    b"0000000053 00000 n \n0000000102 00000 n \n"
    b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF\n"
)


async def run_mock_extraction(
    case_id: str,
    repo: CaseRepository,
    step_delay_seconds: float = 0.02,
) -> None:
    """Emit synthetic Stage 1 extraction events and sample masked extractions."""
    try:
        await _run_mock_extraction_inner(case_id, repo, step_delay_seconds)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning(
            "Mock extraction failed for case_id=%s error=%s",
            case_id,
            type(exc).__name__,
        )
        case = await repo.get_case(case_id)
        if case is not None:
            case.status = CaseStatus.FAILED
            case.updated_at = utc_now()
            await repo.update_case(case)
            await repo.append_audit_event(
                case_id,
                AuditEventType.PIPELINE_FAILED,
                "DocumentIntelAgent",
                "Mock extraction failed.",
                metadata={"error_type": type(exc).__name__},
            )


async def _run_mock_extraction_inner(
    case_id: str,
    repo: CaseRepository,
    step_delay_seconds: float,
) -> None:
    case = await repo.get_case(case_id)
    if case is None:
        return

    await repo.append_audit_event(
        case_id,
        AuditEventType.EXTRACTION_STARTED,
        "DocumentIntelAgent",
        "Mock extraction started for uploaded documents.",
    )

    docs = await repo.list_documents(case_id)
    default_types = [
        DocumentType.FARD,
        DocumentType.REGISTRY_DEED,
        DocumentType.STAMP_PAPER,
        DocumentType.SALE_AGREEMENT,
        DocumentType.ONLINE_VERIFICATION,
    ]
    for idx, doc in enumerate(docs):
        if step_delay_seconds > 0:
            await asyncio.sleep(step_delay_seconds)
        doc_type = doc.document_type_hint or default_types[idx % len(default_types)]
        doc.detected_type = doc_type
        doc.extraction_status = ExtractionStatus.EXTRACTED
        await repo.update_document(doc)

        extraction = ExtractionRecord(
            document_id=doc.document_id,
            document_type=doc_type,
            language_detected=DetectedLanguage.MIXED,
            overall_confidence=0.88,
            fields={
                "party_name": ExtractedField(
                    value="Tariq Mahmood (Synthetic)",
                    confidence=0.92,
                    source_region=SourceRegion(page=1, bbox=[0.1, 0.1, 0.2, 0.6]),
                ),
                "party_cnic_masked": ExtractedField(
                    value="*****-****567-1",
                    confidence=0.94,
                    source_region=SourceRegion(page=1, bbox=[0.22, 0.1, 0.28, 0.5]),
                ),
                "khasra_number": ExtractedField(
                    value="142/2",
                    confidence=0.68,
                    source_region=SourceRegion(page=1, bbox=[0.35, 0.12, 0.42, 0.4]),
                ),
            },
        )
        await repo.upsert_extraction(case_id, extraction)
        await repo.append_audit_event(
            case_id,
            AuditEventType.DOCUMENT_EXTRACTED,
            "DocumentIntelAgent",
            f"Extracted {doc_type.value} fields (mock).",
            metadata={"document_id": doc.document_id, "document_type": doc_type.value},
        )

    case.status = CaseStatus.REVIEW_REQUIRED
    case.updated_at = utc_now()
    await repo.update_case(case)
    await repo.append_audit_event(
        case_id,
        AuditEventType.REVIEW_REQUIRED,
        "OrchestratorAgent",
        "Extraction complete. Waiting for user review before analysis.",
    )
    logger.info("Mock extraction finished for case_id=%s", case_id)


async def run_mock_analysis(
    case_id: str,
    language: LanguageCode,
    repo: CaseRepository,
    blobs: BlobStorage,
    step_delay_seconds: float = 0.02,
) -> None:
    """Emit a realistic Stage 2 timeline sequence and store a synthetic report."""
    try:
        await _run_mock_analysis_inner(case_id, language, repo, blobs, step_delay_seconds)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning(
            "Mock analysis failed for case_id=%s error=%s",
            case_id,
            type(exc).__name__,
        )
        case = await repo.get_case(case_id)
        if case is not None:
            case.status = CaseStatus.FAILED
            case.updated_at = utc_now()
            await repo.update_case(case)
            await repo.append_audit_event(
                case_id,
                AuditEventType.PIPELINE_FAILED,
                "OrchestratorAgent",
                "Mock analysis failed.",
                metadata={"error_type": type(exc).__name__},
            )


async def _run_mock_analysis_inner(
    case_id: str,
    language: LanguageCode,
    repo: CaseRepository,
    blobs: BlobStorage,
    step_delay_seconds: float,
) -> None:
    case = await repo.get_case(case_id)
    if case is None:
        return

    async def _step(
        event_type: AuditEventType,
        agent: str,
        summary: str,
        metadata: dict[str, object] | None = None,
    ) -> None:
        if step_delay_seconds > 0:
            await asyncio.sleep(step_delay_seconds)
        await repo.append_audit_event(case_id, event_type, agent, summary, metadata)

    await _step(
        AuditEventType.AGENT_STARTED,
        "OrchestratorAgent",
        "Planned Punjab due-diligence checks from confirmed extractions.",
    )
    await _step(
        AuditEventType.AGENT_STARTED,
        "ForensicsAgent",
        "Running deterministic cross-document checks FOR-001 through FOR-008.",
    )
    await _step(
        AuditEventType.TOOL_CALLED,
        "ForensicsAgent",
        "Executed check_date_order (FOR-005) and check_name_mismatch (FOR-001).",
        {"check_ids": ["FOR-001", "FOR-005"]},
    )

    docs = await repo.list_documents(case_id)
    primary_doc_id = docs[0].document_id if docs else "doc_mock_1"
    secondary_doc_id = docs[1].document_id if len(docs) > 1 else primary_doc_id

    finding_critical = FindingRecord(
        finding_id="mock_for_005",
        check_id="FOR-005",
        title="Mock: Sale deed execution date precedes stamp paper issue date",
        initial_severity=Severity.CRITICAL,
        final_severity=Severity.CRITICAL,
        skeptic_verdict=SkepticVerdict.CONFIRMED,
        skeptic_reason="Confirmed by deterministic date check with high OCR confidence.",
        evidence_quality_score=0.94,
        confidence=0.93,
        evidence=[
            EvidenceItem(
                document_id=primary_doc_id,
                field="execution_date",
                observed="2026-10-01",
                expected=">= 2026-10-15",
                confidence=0.95,
            )
        ],
        legal_citations=[
            LegalCitation(
                act="Stamp Act, 1899 (Punjab)",
                section="Section 27-A / Schedule I",
                summary="Stamp instrument must be issued prior to deed execution.",
                source_url="https://es.punjab.gov.pk",
                verified=True,
            )
        ],
        uses_unverified_rate=False,
    )
    finding_downgraded = FindingRecord(
        finding_id="mock_for_001",
        check_id="FOR-001",
        title="Mock: Minor name transliteration variance (Muhammad vs Mohammad)",
        initial_severity=Severity.HIGH,
        final_severity=Severity.LOW,
        skeptic_verdict=SkepticVerdict.DOWNGRADED,
        skeptic_reason="Likely English-Urdu phonetic spelling variant; masked CNIC suffix matches.",
        evidence_quality_score=0.55,
        confidence=0.62,
        evidence=[
            EvidenceItem(
                document_id=secondary_doc_id,
                field="seller.name",
                observed="Mohammad Tariq (*****-****567-1)",
                expected="Muhammad Tariq (*****-****567-1)",
                confidence=0.72,
            )
        ],
        legal_citations=[],
        uses_unverified_rate=False,
    )
    await repo.replace_findings(case_id, [finding_critical, finding_downgraded])

    await _step(
        AuditEventType.FINDING_RAISED,
        "ForensicsAgent",
        "Raised candidate findings FOR-005 (CRITICAL) and FOR-001 (HIGH).",
        {"finding_ids": ["mock_for_005", "mock_for_001"]},
    )
    await _step(
        AuditEventType.AGENT_STARTED,
        "LegalKnowledgeAgent",
        "Retrieved statutory references from curated Punjab property law corpus.",
    )
    await _step(
        AuditEventType.AGENT_STARTED,
        "SkepticAgent",
        "Challenging candidate findings against OCR confidence and corroboration.",
    )
    await _step(
        AuditEventType.FINDING_DOWNGRADED,
        "SkepticAgent",
        "Downgraded FOR-001 from HIGH to LOW (phonetic transliteration variance).",
        {"finding_id": "mock_for_001", "verdict": "downgraded"},
    )
    await _step(
        AuditEventType.AGENT_STARTED,
        "ReportAgent",
        "Composing bilingual risk report, checklist, and PDF.",
    )

    report_id = f"rep_{uuid4().hex[:10]}"
    pdf_uri = f"cases/{case_id}/reports/{report_id}.pdf"
    await blobs.put_bytes(pdf_uri, _SYNTHETIC_PDF_BYTES, "application/pdf")

    report = ReportRecord(
        report_id=report_id,
        language=language,
        disclaimer=MANDATORY_DISCLAIMER,
        overall_risk_level=RiskLevel.CRITICAL,
        executive_summary_en=(
            "[MOCK REPORT] 1 critical chronological issue (FOR-005) confirmed and "
            "1 name spelling variance (FOR-001) downgraded by Skeptic."
        ),
        executive_summary_ur=(
            "[فرضی رپورٹ] تاریخ کی ترتیب کا ایک اہم مسئلہ (FOR-005) تصدیق ہوا ہے "
            "جبکہ نام کے ہجے کا معمولی فرق کم کر دیا گیا ہے۔"
        ),
        verification_checklist=[
            ChecklistItem(
                authority="Punjab e-Stamp / Sub-Registrar",
                action_en="Verify stamp serial issuance date on es.punjab.gov.pk.",
                action_ur="es.punjab.gov.pk پر اسٹامپ پیپر کی تاریخ اجراء کی تصدیق کریں۔",
                linked_finding_ids=["mock_for_005"],
                priority=Severity.CRITICAL,
            ),
            ChecklistItem(
                authority="Punjab Land Records Authority (PLRA)",
                action_en="Confirm Fard ID and owner details at onlinefard.punjab-zameen.gov.pk.",
                action_ur="PLRA پورٹل یا اراضی ریکارڈ سینٹر سے فرد کی تصدیق کروائیں۔",
                linked_finding_ids=["mock_for_001"],
                priority=Severity.MEDIUM,
            ),
        ],
        unverified_notices=[
            "Mock pipeline active: Punjab valuation tables will be verified in Milestone 3."
        ],
        pdf_storage_uri=pdf_uri,
    )
    await repo.save_report(case_id, report)

    case.status = CaseStatus.COMPLETED
    case.summary_risk_level = RiskLevel.CRITICAL
    case.updated_at = utc_now()
    await repo.update_case(case)

    await _step(
        AuditEventType.REPORT_READY,
        "ReportAgent",
        "Mock risk report and PDF are ready.",
        {"report_id": report_id},
    )
    logger.info("Mock analysis finished for case_id=%s report_id=%s", case_id, report_id)
