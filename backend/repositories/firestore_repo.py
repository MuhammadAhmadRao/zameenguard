"""Cloud Firestore implementation of CaseRepository (used in cloud environments)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from google.cloud import firestore

try:
    from backend.schemas import (
        AuditEventRecord,
        AuditEventType,
        CaseRecord,
        DocumentRecord,
        ExtractionRecord,
        FindingRecord,
        ReportRecord,
    )
except ModuleNotFoundError:
    from schemas import (
        AuditEventRecord,
        AuditEventType,
        CaseRecord,
        DocumentRecord,
        ExtractionRecord,
        FindingRecord,
        ReportRecord,
    )

from .base import CaseRepository


class FirestoreCaseRepository(CaseRepository):
    """Firestore-backed CaseRepository using ADC / Cloud Run service account."""

    def __init__(self, project_id: str, database: str = "(default)") -> None:
        self._project_id = project_id
        self._database = database
        self._client: firestore.AsyncClient | None = None

    def _db(self) -> firestore.AsyncClient:
        if self._client is None:
            self._client = firestore.AsyncClient(
                project=self._project_id, database=self._database
            )
        return self._client

    def _case_ref(self, case_id: str) -> firestore.AsyncDocumentReference:
        return self._db().collection("cases").document(case_id)

    async def create_case(self, case: CaseRecord) -> CaseRecord:
        await self._case_ref(case.case_id).set(case.model_dump(mode="json"))
        return case

    async def get_case(self, case_id: str) -> CaseRecord | None:
        snap = await self._case_ref(case_id).get()
        if not snap.exists:
            return None
        return CaseRecord.model_validate(snap.to_dict())

    async def list_cases_by_owner(self, owner_uid: str) -> list[CaseRecord]:
        query = (
            self._db()
            .collection("cases")
            .where("owner_uid", "==", owner_uid)
            .order_by("updated_at", direction=firestore.Query.DESCENDING)
        )
        items: list[CaseRecord] = []
        async for snap in query.stream():
            items.append(CaseRecord.model_validate(snap.to_dict()))
        return items

    async def count_cases_by_owner(self, owner_uid: str) -> int:
        query = self._db().collection("cases").where("owner_uid", "==", owner_uid)
        count = 0
        async for _ in query.stream():
            count += 1
        return count

    async def update_case(self, case: CaseRecord) -> CaseRecord:
        await self._case_ref(case.case_id).set(case.model_dump(mode="json"))
        return case

    async def add_document(self, document: DocumentRecord) -> DocumentRecord:
        ref = self._case_ref(document.case_id).collection("documents").document(
            document.document_id
        )
        await ref.set(document.model_dump(mode="json"))
        return document

    async def list_documents(self, case_id: str) -> list[DocumentRecord]:
        query = self._case_ref(case_id).collection("documents").order_by("uploaded_at")
        items: list[DocumentRecord] = []
        async for snap in query.stream():
            items.append(DocumentRecord.model_validate(snap.to_dict()))
        return items

    async def get_document(self, case_id: str, document_id: str) -> DocumentRecord | None:
        snap = (
            await self._case_ref(case_id)
            .collection("documents")
            .document(document_id)
            .get()
        )
        if not snap.exists:
            return None
        return DocumentRecord.model_validate(snap.to_dict())

    async def update_document(self, document: DocumentRecord) -> DocumentRecord:
        ref = self._case_ref(document.case_id).collection("documents").document(
            document.document_id
        )
        await ref.set(document.model_dump(mode="json"))
        return document

    async def upsert_extraction(
        self, case_id: str, extraction: ExtractionRecord
    ) -> ExtractionRecord:
        ref = self._case_ref(case_id).collection("extractions").document(
            extraction.document_id
        )
        await ref.set(extraction.model_dump(mode="json"))
        return extraction

    async def get_extraction(
        self, case_id: str, document_id: str
    ) -> ExtractionRecord | None:
        snap = (
            await self._case_ref(case_id)
            .collection("extractions")
            .document(document_id)
            .get()
        )
        if not snap.exists:
            return None
        return ExtractionRecord.model_validate(snap.to_dict())

    async def list_extractions(self, case_id: str) -> list[ExtractionRecord]:
        items: list[ExtractionRecord] = []
        async for snap in self._case_ref(case_id).collection("extractions").stream():
            items.append(ExtractionRecord.model_validate(snap.to_dict()))
        return items

    async def replace_findings(
        self, case_id: str, findings: list[FindingRecord]
    ) -> list[FindingRecord]:
        coll = self._case_ref(case_id).collection("findings")
        async for snap in coll.stream():
            await snap.reference.delete()
        for finding in findings:
            await coll.document(finding.finding_id).set(finding.model_dump(mode="json"))
        return findings

    async def list_findings(self, case_id: str) -> list[FindingRecord]:
        items: list[FindingRecord] = []
        async for snap in self._case_ref(case_id).collection("findings").stream():
            items.append(FindingRecord.model_validate(snap.to_dict()))
        return items

    async def save_report(self, case_id: str, report: ReportRecord) -> ReportRecord:
        ref = self._case_ref(case_id).collection("reports").document(report.report_id)
        await ref.set(report.model_dump(mode="json"))
        return report

    async def get_latest_report(self, case_id: str) -> ReportRecord | None:
        query = (
            self._case_ref(case_id)
            .collection("reports")
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(1)
        )
        async for snap in query.stream():
            return ReportRecord.model_validate(snap.to_dict())
        return None

    async def append_audit_event(
        self,
        case_id: str,
        event_type: AuditEventType,
        agent_name: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEventRecord:
        events_coll = self._case_ref(case_id).collection("audit_events")
        existing = await self.list_audit_events(case_id)
        next_id = (existing[-1].event_id + 1) if existing else 1
        record = AuditEventRecord(
            event_id=next_id,
            event_type=event_type,
            agent_name=agent_name,
            summary=summary,
            metadata=metadata or {},
        )
        await events_coll.document(f"{next_id:08d}").set(record.model_dump(mode="json"))
        return record

    async def list_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> list[AuditEventRecord]:
        query = (
            self._case_ref(case_id)
            .collection("audit_events")
            .where("event_id", ">", after_event_id)
            .order_by("event_id")
        )
        items: list[AuditEventRecord] = []
        async for snap in query.stream():
            items.append(AuditEventRecord.model_validate(snap.to_dict()))
        return items

    async def subscribe_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> AsyncIterator[AuditEventRecord]:
        cursor = after_event_id
        while True:
            batch = await self.list_audit_events(case_id, after_event_id=cursor)
            for item in batch:
                cursor = item.event_id
                yield item
            await asyncio.sleep(0.5)

    async def delete_case_cascade(self, case_id: str) -> None:
        case_ref = self._case_ref(case_id)
        for sub in ("documents", "extractions", "findings", "reports", "audit_events"):
            async for snap in case_ref.collection(sub).stream():
                await snap.reference.delete()
        await case_ref.delete()

