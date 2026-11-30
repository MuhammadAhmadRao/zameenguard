"""Unit tests for InMemoryCaseRepository and InMemoryBlobStorage fakes."""

from __future__ import annotations

import asyncio

try:
    from backend.repositories import InMemoryBlobStorage, InMemoryCaseRepository
    from backend.schemas import (
        AuditEventType,
        CaseRecord,
        DocumentRecord,
        DocumentType,
        ExtractedField,
        ExtractionRecord,
        FindingRecord,
        ReportRecord,
        RiskLevel,
        Severity,
        SkepticVerdict,
    )
except ModuleNotFoundError:
    from repositories import InMemoryBlobStorage, InMemoryCaseRepository
    from schemas import (
        AuditEventType,
        CaseRecord,
        DocumentRecord,
        DocumentType,
        ExtractedField,
        ExtractionRecord,
        FindingRecord,
        ReportRecord,
        RiskLevel,
        Severity,
        SkepticVerdict,
    )


def test_repository_crud_audit_replay_and_cascade_delete() -> None:
    """Verify full lifecycle, Last-Event-ID replay, and cascade deletion on fakes."""

    async def _run() -> None:
        repo = InMemoryCaseRepository()
        blobs = InMemoryBlobStorage()

        case = CaseRecord(case_id="c1", owner_uid="u1", title="Test Case")
        await repo.create_case(case)
        assert await repo.count_cases_by_owner("u1") == 1
        assert len(await repo.list_cases_by_owner("u1")) == 1

        doc = DocumentRecord(
            document_id="d1",
            case_id="c1",
            storage_uri="cases/c1/uploads/d1.png",
            mime_type="image/png",
            size_bytes=128,
        )
        await repo.add_document(doc)
        await blobs.put_bytes(doc.storage_uri, b"\x89PNG\r\n\x1a\npayload", "image/png")

        ext = ExtractionRecord(
            document_id="d1",
            document_type=DocumentType.FARD,
            overall_confidence=0.91,
            fields={"fard_number": ExtractedField(value="F-101", confidence=0.95)},
        )
        await repo.upsert_extraction("c1", ext)
        assert (await repo.get_extraction("c1", "d1")) is not None

        finding = FindingRecord(
            finding_id="f1",
            check_id="FOR-005",
            title="Date order mismatch",
            initial_severity=Severity.CRITICAL,
            final_severity=Severity.CRITICAL,
            skeptic_verdict=SkepticVerdict.CONFIRMED,
            skeptic_reason="High-confidence execution date precedes stamp issue date.",
            evidence_quality_score=0.95,
            confidence=0.94,
        )
        await repo.replace_findings("c1", [finding])
        assert len(await repo.list_findings("c1")) == 1

        report = ReportRecord(
            report_id="r1",
            overall_risk_level=RiskLevel.CRITICAL,
            executive_summary_en="Critical issue found.",
            executive_summary_ur="اہم مسئلہ ملا ہے۔",
            pdf_storage_uri="cases/c1/reports/r1.pdf",
        )
        await repo.save_report("c1", report)
        await blobs.put_bytes(report.pdf_storage_uri, b"%PDF-1.4 fake", "application/pdf")
        assert (await repo.get_latest_report("c1")) is not None

        ev1 = await repo.append_audit_event(
            "c1", AuditEventType.AGENT_STARTED, "OrchestratorAgent", "Started"
        )
        ev2 = await repo.append_audit_event(
            "c1", AuditEventType.TOOL_CALLED, "ForensicsAgent", "Ran FOR-005"
        )
        assert (ev1.event_id, ev2.event_id) == (1, 2)
        replayed = await repo.list_audit_events("c1", after_event_id=1)
        assert [e.event_id for e in replayed] == [2]

        await repo.delete_case_cascade("c1")
        deleted_blobs = await blobs.delete_prefix("cases/c1/")
        assert deleted_blobs == 2
        assert await repo.get_case("c1") is None
        assert await repo.list_documents("c1") == []
        assert await repo.list_extractions("c1") == []
        assert await repo.list_findings("c1") == []
        assert await repo.get_latest_report("c1") is None
        assert await repo.list_audit_events("c1") == []
        assert await blobs.get_bytes(doc.storage_uri) is None

    asyncio.run(_run())

