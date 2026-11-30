"""Abstract repository interfaces for case persistence and blob storage."""

from __future__ import annotations

from abc import ABC, abstractmethod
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


class CaseRepository(ABC):
    """Persistence contract for cases, documents, extractions, findings, reports, and audit events."""

    @abstractmethod
    async def create_case(self, case: CaseRecord) -> CaseRecord:
        """Persist a newly created case."""

    @abstractmethod
    async def get_case(self, case_id: str) -> CaseRecord | None:
        """Fetch a case by ID, or None if missing."""

    @abstractmethod
    async def list_cases_by_owner(self, owner_uid: str) -> list[CaseRecord]:
        """List all cases belonging to a given user, newest first."""

    @abstractmethod
    async def count_cases_by_owner(self, owner_uid: str) -> int:
        """Return total number of active cases owned by a user."""

    @abstractmethod
    async def update_case(self, case: CaseRecord) -> CaseRecord:
        """Update an existing case record."""

    @abstractmethod
    async def add_document(self, document: DocumentRecord) -> DocumentRecord:
        """Attach an uploaded document record to a case."""

    @abstractmethod
    async def list_documents(self, case_id: str) -> list[DocumentRecord]:
        """List all documents belonging to a case."""

    @abstractmethod
    async def get_document(self, case_id: str, document_id: str) -> DocumentRecord | None:
        """Fetch a single document record by ID."""

    @abstractmethod
    async def update_document(self, document: DocumentRecord) -> DocumentRecord:
        """Update a document record."""

    @abstractmethod
    async def upsert_extraction(
        self, case_id: str, extraction: ExtractionRecord
    ) -> ExtractionRecord:
        """Create or update an extraction record for a document."""

    @abstractmethod
    async def get_extraction(
        self, case_id: str, document_id: str
    ) -> ExtractionRecord | None:
        """Fetch an extraction record by document ID."""

    @abstractmethod
    async def list_extractions(self, case_id: str) -> list[ExtractionRecord]:
        """List all extraction records for a case."""

    @abstractmethod
    async def replace_findings(
        self, case_id: str, findings: list[FindingRecord]
    ) -> list[FindingRecord]:
        """Replace findings for a case."""

    @abstractmethod
    async def list_findings(self, case_id: str) -> list[FindingRecord]:
        """List all findings for a case."""

    @abstractmethod
    async def save_report(self, case_id: str, report: ReportRecord) -> ReportRecord:
        """Persist a finalized risk report."""

    @abstractmethod
    async def get_latest_report(self, case_id: str) -> ReportRecord | None:
        """Return the latest finalized risk report for a case."""

    @abstractmethod
    async def append_audit_event(
        self,
        case_id: str,
        event_type: AuditEventType,
        agent_name: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEventRecord:
        """Append an ordered audit event and notify active stream subscribers."""

    @abstractmethod
    async def list_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> list[AuditEventRecord]:
        """List audit events for a case with event_id > after_event_id."""

    @abstractmethod
    def subscribe_audit_events(
        self, case_id: str, after_event_id: int = 0
    ) -> AsyncIterator[AuditEventRecord]:
        """Yield historical (after_event_id) and live audit events for SSE streaming."""

    @abstractmethod
    async def delete_case_cascade(self, case_id: str) -> None:
        """Permanently delete a case and all of its subcollections."""


class BlobStorage(ABC):
    """Object storage abstraction for uploaded documents and generated PDF reports."""

    @abstractmethod
    async def put_bytes(self, uri: str, data: bytes, content_type: str) -> None:
        """Store raw bytes at the specified relative storage URI."""

    @abstractmethod
    async def get_bytes(self, uri: str) -> bytes | None:
        """Fetch stored bytes by relative URI, or None if missing."""

    @abstractmethod
    async def delete_prefix(self, prefix: str) -> int:
        """Delete all objects matching a path prefix and return deleted count."""

