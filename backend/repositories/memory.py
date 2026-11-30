"""In-memory fakes implementing CaseRepository and BlobStorage for local dev & tests."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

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

from .base import BlobStorage, CaseRepository


class InMemoryCaseRepository(CaseRepository):
    """Thread/async-safe in-memory CaseRepository with live SSE pub/sub queues."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._cases: dict[str, CaseRecord] = {}
        self._documents: dict[str, dict[str, DocumentRecord]] = defaultdict(dict)
        self._extractions: dict[str, dict[str, ExtractionRecord]] = defaultdict(dict)
        self._findings: dict[str, list[FindingRecord]] = defaultdict(list)
        self._reports: dict[str, list[ReportRecord]] = defaultdict(list)
        self._audit_events: dict[str, list[AuditEventRecord]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue[AuditEventRecord]]] = defaultdict(
            list
        )

    async def create_case(self, case: CaseRecord) -> CaseRecord:
        async with self._lock:
            self._cases[case.case_id] = case.model_copy(deep=True)
            return case.model_copy(deep=True)

    async def get_case(self, case_id: str) -> CaseRecord | None:
        async with self._lock:
            case = self._cases.get(case_id)
            return case.model_copy(deep=True) if case else None

    async def list_cases_by_owner(self, owner_uid: str) -> list[CaseRecord]:
        async with self._lock:
            owned = [
                c.model_copy(deep=True)
                for c in self._cases.values()
                if c.owner_uid == owner_uid
            ]
            owned.sort(key=lambda item: item.updated_at, reverse=True)
            return owned

    async def count_cases_by_owner(self, owner_uid: str) -> int:
        async with self._lock:
            return sum(1 for c in self._cases.values() if c.owner_uid == owner_uid)

    async def update_case(self, case: CaseRecord) -> CaseRecord:
        async with self._lock:
            self._cases[case.case_id] = case.model_copy(deep=True)
            return case.model_copy(deep=True)

    async def add_document(self, document: DocumentRecord) -> DocumentRecord:
        async with self._lock:
            self._documents[document.case_id][document.document_id] = document.model_copy(
                deep=True
            )
            return document.model_copy(deep=True)

    async def list_documents(self, case_id: str) -> list[DocumentRecord]:
        async with self._lock:
            docs = [
                d.model_copy(deep=True) for d in self._documents.get(case_id, {}).values()
            ]
            docs.sort(key=lambda item: item.uploaded_at)
            return docs

    async def get_document(self, case_id: str, document_id: str) -> DocumentRecord | None:
        async with self._lock:
            doc = self._documents.get(case_id, {}).get(document_id)
            return doc.model_copy(deep=True) if doc else None

    async def update_document(self, document: DocumentRecord) -> DocumentRecord:
        async with self._lock:
            self._documents[document.case_id][document.document_id] = document.model_copy(
                deep=True
            )
            return document.model_copy(deep=True)

    async def upsert_extraction(
        self, case_id: str, extraction: ExtractionRecord
    ) -> ExtractionRecord:
        async with self._lock:
            self._extractions[case_id][extraction.document_id] = extraction.model_copy(
                deep=True
            )
            return extraction.model_copy(deep=True)

    async def get_extraction(
        self, case_id: str, document_id: str
    ) -> ExtractionRecord | None:
        async with self._lock:
            ext = self._extractions.get(case_id, {}).get(document_id)
            return ext.model_copy(deep=True) if ext else None

    async def list_extractions(self, case_id: str) -> list[ExtractionRecord]:
        async with self._lock:
            return [
                e.model_copy(deep=True)
                for e in self._extractions.get(case_id, {}).values()
            ]

    async def replace_findings(
        self, case_id: str, findings: list[FindingRecord]
    ) -> list[FindingRecord]:
        async with self._lock:
            self._findings[case_id] = [f.model_copy(deep=True) for f in findings]
            return [f.model_copy(deep=True) for f in findings]

    async def list_findings(self, case_id: str) -> list[FindingRecord]:
        async with self._lock:
            return [f.model_copy(deep=True) for f in self._findings.get(case_id, [])]

    async def save_report(self, case_id: str, report: ReportRecord) -> ReportRecord:
        async with self._lock:
            self._reports[case_id].append(report.model_copy(deep=True))
            return report.model_copy(deep=True)

    async def get_latest_report(self, case_id: str) -> ReportRecord | None:
        async with self._lock:
            reports = self._reports.get(case_id, [])
            if not reports:
                return None
            return reports[-1].model_copy(deep=True)

    async def append_audit_event(
        self,
        case_id: str,
        event_type: AuditEventType,
        agent_name: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEventRecord:
        async with self._lock:
            existing = self._audit_events[case_id]
            next_id = (existing[-1].event_id + 1) if existing else 1
            record = AuditEventRecord(
                event_id=next_id,
                event_type=event_type,
                agent_name=agent_name,
                summary=summary,
                metadata=metadata or {},
            )
            existing.append(record)
            for queue in self._subscribers.get(case_id, []):
                queue.put_nowait(record.model_copy(deep=True))
            return record.model_copy(deep=True)

    async def list_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> list[AuditEventRecord]:
        async with self._lock:
            return [
                e.model_copy(deep=True)
                for e in self._audit_events.get(case_id, [])
                if e.event_id > after_event_id
            ]

    async def subscribe_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> AsyncIterator[AuditEventRecord]:
        queue: asyncio.Queue[AuditEventRecord] = asyncio.Queue()
        async with self._lock:
            backlog = [
                e.model_copy(deep=True)
                for e in self._audit_events.get(case_id, [])
                if e.event_id > after_event_id
            ]
            self._subscribers[case_id].append(queue)

        last_sent = after_event_id
        try:
            for item in backlog:
                last_sent = item.event_id
                yield item
            while True:
                item = await queue.get()
                if item.event_id > last_sent:
                    last_sent = item.event_id
                    yield item
        finally:
            async with self._lock:
                subs = self._subscribers.get(case_id, [])
                if queue in subs:
                    subs.remove(queue)

    async def delete_case_cascade(self, case_id: str) -> None:
        async with self._lock:
            self._cases.pop(case_id, None)
            self._documents.pop(case_id, None)
            self._extractions.pop(case_id, None)
            self._findings.pop(case_id, None)
            self._reports.pop(case_id, None)
            self._audit_events.pop(case_id, None)
            self._subscribers.pop(case_id, None)


class InMemoryBlobStorage(BlobStorage):
    """In-memory object storage fake for local runs and pytest."""

    def __init__(self) -> None:
        self._blobs: dict[str, tuple[bytes, str]] = {}

    async def put_bytes(self, uri: str, data: bytes, content_type: str) -> None:
        self._blobs[uri] = (data, content_type)

    async def get_bytes(self, uri: str) -> bytes | None:
        entry = self._blobs.get(uri)
        return entry[0] if entry else None

    async def delete_prefix(self, prefix: str) -> int:
        keys = [key for key in self._blobs if key.startswith(prefix)]
        for key in keys:
            self._blobs.pop(key, None)
        return len(keys)

