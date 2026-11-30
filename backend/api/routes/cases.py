"""Case lifecycle, upload, HITL review, SSE stream, report, and delete endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile
from fastapi.responses import StreamingResponse

try:
    from backend.schemas import (
        MANDATORY_DISCLAIMER,
        AnalyzeRequest,
        AnalyzeTriggerResponse,
        AuditEventRecord,
        AuditEventType,
        CaseDetailResponse,
        CaseListResponse,
        CaseRecord,
        CaseStatus,
        CaseSummary,
        CreateCaseRequest,
        CreateCaseResponse,
        DocumentRecord,
        DocumentType,
        ExtractedField,
        ExtractionRecord,
        ExtractionStatus,
        ExtractTriggerResponse,
        PatchExtractionRequest,
        ReportResponse,
        UploadDocumentResponse,
        redact_cnics_in_text,
    )
    from backend.schemas.records import utc_now
except ModuleNotFoundError:
    from schemas import (
        MANDATORY_DISCLAIMER,
        AnalyzeRequest,
        AnalyzeTriggerResponse,
        AuditEventRecord,
        AuditEventType,
        CaseDetailResponse,
        CaseListResponse,
        CaseRecord,
        CaseStatus,
        CaseSummary,
        CreateCaseRequest,
        CreateCaseResponse,
        DocumentRecord,
        DocumentType,
        ExtractedField,
        ExtractionRecord,
        ExtractionStatus,
        ExtractTriggerResponse,
        PatchExtractionRequest,
        ReportResponse,
        UploadDocumentResponse,
        redact_cnics_in_text,
    )
    from schemas.records import utc_now

from ..auth import AuthenticatedUser, get_current_user
from ..config import Settings, get_settings
from ..deps import AppContainer, get_container
from ..errors import ApiError
from ..pipeline_mock import run_mock_analysis, run_mock_extraction
from ..upload_validation import validate_uploaded_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cases", tags=["cases"])


def _redact_override_value(value: object) -> object:
    if isinstance(value, str):
        return redact_cnics_in_text(value)
    if isinstance(value, list):
        return [_redact_override_value(item) for item in value]
    if isinstance(value, dict):
        return {k: _redact_override_value(v) for k, v in value.items()}
    return value


async def _require_owned_case(
    case_id: str, user: AuthenticatedUser, container: AppContainer
) -> CaseRecord:
    case = await container.repo.get_case(case_id)
    if case is None:
        raise ApiError(
            status_code=404,
            code="CASE_NOT_FOUND",
            message=f"Case '{case_id}' was not found.",
        )
    if case.owner_uid != user.uid:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN",
            message="You do not have access to this case.",
        )
    return case


def _format_sse_event(event: AuditEventRecord) -> str:
    payload = event.model_dump(mode="json")
    return f"id: {event.event_id}\nevent: {event.event_type.value}\ndata: {json.dumps(payload)}\n\n"


@router.post("", status_code=201, response_model=CreateCaseResponse)
async def create_case(
    body: CreateCaseRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    container: AppContainer = Depends(get_container),
) -> CreateCaseResponse:
    """Create a new property due-diligence case for the authenticated user."""
    await container.rate_limiter.check_and_record(user.uid)
    existing_count = await container.repo.count_cases_by_owner(user.uid)
    if existing_count >= settings.max_cases_per_user:
        raise ApiError(
            status_code=429,
            code="MAX_CASES_EXCEEDED",
            message="Maximum number of active cases per user reached.",
            details={"max_cases_per_user": settings.max_cases_per_user},
        )

    case_id = f"case_{uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    case = CaseRecord(
        case_id=case_id,
        owner_uid=user.uid,
        title=body.title,
        province=body.province,
        preferred_language=body.preferred_language,
        status=CaseStatus.CREATED,
        created_at=now,
        updated_at=now,
    )
    await container.repo.create_case(case)
    logger.info("Created case_id=%s province=%s", case_id, body.province)
    return CreateCaseResponse(
        case_id=case.case_id,
        status=case.status,
        province=case.province,
        preferred_language=case.preferred_language,
        created_at=case.created_at,
    )


@router.get("", response_model=CaseListResponse)
async def list_cases(
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> CaseListResponse:
    """List all cases belonging to the authenticated caller."""
    await container.rate_limiter.check_and_record(user.uid)
    records = await container.repo.list_cases_by_owner(user.uid)
    summaries = [
        CaseSummary(
            case_id=c.case_id,
            title=c.title,
            status=c.status,
            province=c.province,
            preferred_language=c.preferred_language,
            summary_risk_level=c.summary_risk_level,
            document_count=c.document_count,
            updated_at=c.updated_at,
        )
        for c in records
    ]
    return CaseListResponse(cases=summaries)


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(
    case_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> CaseDetailResponse:
    """Return case metadata, documents, and current masked extractions."""
    await container.rate_limiter.check_and_record(user.uid)
    case = await _require_owned_case(case_id, user, container)
    documents = await container.repo.list_documents(case_id)
    extractions = await container.repo.list_extractions(case_id)
    return CaseDetailResponse(
        case_id=case.case_id,
        title=case.title,
        province=case.province,
        preferred_language=case.preferred_language,
        status=case.status,
        document_count=case.document_count,
        summary_risk_level=case.summary_risk_level,
        documents=documents,
        extractions=extractions,
        created_at=case.created_at,
        updated_at=case.updated_at,
        disclaimer=MANDATORY_DISCLAIMER,
    )


@router.post("/{case_id}/documents", status_code=201, response_model=UploadDocumentResponse)
async def upload_document(
    case_id: str,
    file: UploadFile = File(...),
    document_type_hint: DocumentType | None = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    container: AppContainer = Depends(get_container),
) -> UploadDocumentResponse:
    """Upload a JPEG/PNG/WEBP/PDF property document within configured limits."""
    await container.rate_limiter.check_and_record(user.uid)
    case = await _require_owned_case(case_id, user, container)

    existing_docs = await container.repo.list_documents(case_id)
    if len(existing_docs) >= settings.max_docs_per_case:
        raise ApiError(
            status_code=409,
            code="MAX_DOCUMENTS_EXCEEDED",
            message=f"A case may contain at most {settings.max_docs_per_case} documents.",
            details={"max_docs_per_case": settings.max_docs_per_case},
        )

    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    mime_type, ext = validate_uploaded_file(
        data=raw_bytes,
        declared_content_type=file.content_type,
        max_upload_bytes=settings.max_upload_bytes,
    )

    document_id = f"doc_{uuid4().hex[:10]}"
    storage_uri = f"cases/{case_id}/uploads/{document_id}.{ext}"
    await container.blobs.put_bytes(storage_uri, raw_bytes, mime_type)

    doc = DocumentRecord(
        document_id=document_id,
        case_id=case_id,
        document_type_hint=document_type_hint,
        storage_uri=storage_uri,
        mime_type=mime_type,
        size_bytes=len(raw_bytes),
        extraction_status=ExtractionStatus.PENDING,
    )
    await container.repo.add_document(doc)

    case.document_count = len(existing_docs) + 1
    case.updated_at = utc_now()
    await container.repo.update_case(case)
    logger.info(
        "Uploaded document_id=%s case_id=%s size_bytes=%d",
        document_id,
        case_id,
        len(raw_bytes),
    )
    return UploadDocumentResponse(
        document_id=doc.document_id,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        extraction_status=doc.extraction_status,
    )


@router.post("/{case_id}/extract", status_code=202, response_model=ExtractTriggerResponse)
async def trigger_extraction(
    case_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    container: AppContainer = Depends(get_container),
) -> ExtractTriggerResponse:
    """Trigger Stage 1 document extraction (MOCK_PIPELINE locally; stub until Milestone 3)."""
    await container.rate_limiter.check_and_record(user.uid)
    case = await _require_owned_case(case_id, user, container)
    docs = await container.repo.list_documents(case_id)
    if not docs:
        raise ApiError(
            status_code=409,
            code="INVALID_CASE_STATE",
            message="Upload at least one document before starting extraction.",
        )

    if not settings.mock_pipeline:
        # TODO(Milestone 3): Wire DocumentIntelAgent via Vertex AI Runner here.
        raise ApiError(
            status_code=501,
            code="PIPELINE_NOT_IMPLEMENTED",
            message="Document Intelligence agent is not wired yet (set MOCK_PIPELINE=true locally).",
        )

    case.status = CaseStatus.EXTRACTING
    case.updated_at = utc_now()
    await container.repo.update_case(case)

    task = asyncio.create_task(run_mock_extraction(case_id, container.repo))
    container.background_tasks[case_id] = task
    return ExtractTriggerResponse(case_id=case_id, status=CaseStatus.EXTRACTING)


@router.patch(
    "/{case_id}/extractions/{document_id}",
    response_model=ExtractionRecord,
)
async def patch_extraction(
    case_id: str,
    document_id: str,
    body: PatchExtractionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ExtractionRecord:
    """Apply HITL field edits and mask any raw CNIC digits before persistence."""
    await container.rate_limiter.check_and_record(user.uid)
    await _require_owned_case(case_id, user, container)
    extraction = await container.repo.get_extraction(case_id, document_id)
    if extraction is None:
        raise ApiError(
            status_code=404,
            code="EXTRACTION_NOT_FOUND",
            message=f"Extraction for document '{document_id}' was not found.",
        )

    edited_keys = set(extraction.user_edited_fields)
    for field_key, new_value in body.field_overrides.items():
        safe_value = _redact_override_value(new_value)
        existing_field = extraction.fields.get(field_key)
        if existing_field is not None:
            existing_field.value = safe_value
            existing_field.confidence = 1.0
        else:
            extraction.fields[field_key] = ExtractedField(value=safe_value, confidence=1.0)
        edited_keys.add(field_key)

    if body.document_type is not None:
        extraction.document_type = body.document_type
    extraction.user_edited_fields = sorted(edited_keys)
    extraction.confirmed_by_user = body.confirmed
    if body.confirmed:
        extraction.confirmed_at = utc_now()

    await container.repo.upsert_extraction(case_id, extraction)
    return extraction


@router.post("/{case_id}/analyze", status_code=202, response_model=AnalyzeTriggerResponse)
async def trigger_analysis(
    case_id: str,
    body: AnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    container: AppContainer = Depends(get_container),
) -> AnalyzeTriggerResponse:
    """Confirm extractions and start Stage 2 analysis (MOCK_PIPELINE locally; stub until Milestone 3)."""
    await container.rate_limiter.check_and_record(user.uid)
    case = await _require_owned_case(case_id, user, container)

    if not settings.mock_pipeline:
        # TODO(Milestone 3): Wire OrchestratorAgent + SequentialAgent pipeline here.
        raise ApiError(
            status_code=501,
            code="PIPELINE_NOT_IMPLEMENTED",
            message="Analysis pipeline is not wired yet (set MOCK_PIPELINE=true locally).",
        )

    if body.preferred_language is not None:
        case.preferred_language = body.preferred_language
    case.status = CaseStatus.ANALYZING
    case.updated_at = utc_now()
    await container.repo.update_case(case)

    if body.confirm_all:
        for ext in await container.repo.list_extractions(case_id):
            if not ext.confirmed_by_user:
                ext.confirmed_by_user = True
                ext.confirmed_at = utc_now()
                await container.repo.upsert_extraction(case_id, ext)

    task = asyncio.create_task(
        run_mock_analysis(case_id, case.preferred_language, container.repo, container.blobs)
    )
    container.background_tasks[case_id] = task
    return AnalyzeTriggerResponse(case_id=case_id, status=CaseStatus.ANALYZING)


@router.get("/{case_id}/events")
async def stream_case_events(
    case_id: str,
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> StreamingResponse:
    """Stream case audit events via Server-Sent Events with Last-Event-ID replay."""
    await _require_owned_case(case_id, user, container)
    try:
        cursor = int(last_event_id) if last_event_id is not None else 0
    except ValueError as exc:
        raise ApiError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Last-Event-ID must be an integer.",
        ) from exc

    async def _event_generator():
        async for event in container.repo.subscribe_audit_events(
            case_id, after_event_id=cursor
        ):
            if await request.is_disconnected():
                break
            yield _format_sse_event(event)
            if event.event_type in (
                AuditEventType.REPORT_READY,
                AuditEventType.PIPELINE_FAILED,
            ):
                break

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{case_id}/report", response_model=ReportResponse)
async def get_report(
    case_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ReportResponse:
    """Fetch finalized risk report JSON, findings, and verification checklist."""
    await container.rate_limiter.check_and_record(user.uid)
    await _require_owned_case(case_id, user, container)
    report = await container.repo.get_latest_report(case_id)
    if report is None:
        raise ApiError(
            status_code=404,
            code="REPORT_NOT_FOUND",
            message="No finalized report exists for this case yet.",
        )
    findings = await container.repo.list_findings(case_id)
    return ReportResponse(
        report_id=report.report_id,
        case_id=case_id,
        language=report.language,
        disclaimer=report.disclaimer,
        overall_risk_level=report.overall_risk_level,
        executive_summary_en=report.executive_summary_en,
        executive_summary_ur=report.executive_summary_ur,
        findings=findings,
        verification_checklist=report.verification_checklist,
        unverified_notices=report.unverified_notices,
        pdf_download_url=f"/api/v1/cases/{case_id}/report/pdf",
        created_at=report.created_at,
    )


@router.get("/{case_id}/report/pdf")
async def download_report_pdf(
    case_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> Response:
    """Download the generated PDF risk report bytes."""
    await container.rate_limiter.check_and_record(user.uid)
    await _require_owned_case(case_id, user, container)
    report = await container.repo.get_latest_report(case_id)
    if report is None:
        raise ApiError(
            status_code=404,
            code="REPORT_NOT_FOUND",
            message="No finalized report exists for this case yet.",
        )
    pdf_bytes = await container.blobs.get_bytes(report.pdf_storage_uri)
    if pdf_bytes is None:
        raise ApiError(
            status_code=404,
            code="REPORT_PDF_NOT_FOUND",
            message="Report PDF object is missing.",
        )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="zameenguard-{case_id}.pdf"'
        },
    )


@router.delete("/{case_id}", status_code=204)
async def delete_case(
    case_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> Response:
    """Permanently delete a case, all Firestore subcollections, and all stored files."""
    await container.rate_limiter.check_and_record(user.uid)
    await _require_owned_case(case_id, user, container)

    active_task = container.background_tasks.pop(case_id, None)
    if active_task is not None and not active_task.done():
        active_task.cancel()

    deleted_blobs = await container.blobs.delete_prefix(f"cases/{case_id}/")
    await container.repo.delete_case_cascade(case_id)
    logger.info("Deleted case_id=%s deleted_blobs=%d", case_id, deleted_blobs)
    return Response(status_code=204)
