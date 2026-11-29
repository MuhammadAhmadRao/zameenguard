# ZameenGuard — REST & Streaming API Specification (`API.md`)

Base path: `/api/v1` (except `/health` at root).

---

## 1. Authentication & Authorization
- All endpoints under `/api/v1/*` require a valid Firebase ID token in the HTTP header:
  - `Authorization: Bearer <firebase_id_token>`
- The backend verifies tokens via `firebase-admin` (`auth.verify_id_token`) and extracts `uid`.
- Every case resource enforces ownership (`case.owner_uid == uid`); unauthorized access returns `403 Forbidden` (or `404` when hiding existence).
- SSE (`GET /api/v1/cases/{case_id}/events`) accepts `Authorization: Bearer <token>` (preferred via fetch-based SSE client in Flutter Web) or a short-lived single-use query token if `EventSource` fallback is required.

---

## 2. Standard Error Format
All `4xx`/`5xx` errors return a structured JSON envelope with zero raw stack traces or PII:

```json
{
  "error": {
    "code": "UPLOAD_TOO_LARGE",
    "message": "Uploaded file exceeds the 10 MB per-file limit.",
    "details": {
      "max_bytes": 10485760
    }
  }
}
```

Common error codes: `UNAUTHORIZED` (`401`), `FORBIDDEN` (`403`), `CASE_NOT_FOUND` (`404`), `UNSUPPORTED_MEDIA_TYPE` (`415`), `UPLOAD_TOO_LARGE` (`413`), `INVALID_CASE_STATE` (`409`), `VALIDATION_ERROR` (`422`), `UPSTREAM_MODEL_ERROR` (`502`).

---

## 3. Upload Constraints
- **Allowed MIME types** (checked via both `Content-Type` and file magic bytes): `image/jpeg`, `image/png`, `image/webp`, `application/pdf`.
- **Max file size**: `10 MB` (`10,485,760` bytes) per file.
- **Max documents per case**: `10` files.

---

## 4. Endpoints

### `GET /health` (Public)
- **Response `200 OK`**: `{"status": "ok"}`

### `POST /api/v1/cases`
Create a new due-diligence case.
- **Request**:
  ```json
  {
    "title": "Lahore 5-Marla Plot Verification",
    "province": "punjab",
    "preferred_language": "en"
  }
  ```
- **Response `201 Created`**:
  ```json
  {
    "case_id": "case_9b1deb4d",
    "status": "CREATED",
    "province": "punjab",
    "preferred_language": "en",
    "created_at": "2026-11-29T05:00:00Z"
  }
  ```

### `GET /api/v1/cases`
List cases owned by the authenticated user.
- **Response `200 OK`**: `{"cases": [{ "case_id": "...", "title": "...", "status": "...", "summary_risk_level": "HIGH", "updated_at": "..." }]}`

### `GET /api/v1/cases/{case_id}`
Get full case metadata, uploaded documents, current extractions (CNICs masked), and status.
- **Response `200 OK`**:
  ```json
  {
    "case_id": "case_9b1deb4d",
    "title": "Lahore 5-Marla Plot Verification",
    "province": "punjab",
    "preferred_language": "en",
    "status": "REVIEW_REQUIRED",
    "documents": [],
    "extractions": [],
    "disclaimer": "ZameenGuard is an automated due-diligence assistant and is NOT legal advice."
  }
  ```

### `POST /api/v1/cases/{case_id}/documents`
Upload a property document (`multipart/form-data`: `file`, optional `document_type_hint`).
- **Response `201 Created`**:
  ```json
  {
    "document_id": "doc_001",
    "mime_type": "image/jpeg",
    "size_bytes": 1843200,
    "extraction_status": "PENDING"
  }
  ```

### `POST /api/v1/cases/{case_id}/extract`
Trigger Stage 1 (Document Intelligence) asynchronously across uploaded `PENDING` documents.
- **Response `202 Accepted`**: `{"case_id": "case_9b1deb4d", "status": "EXTRACTING"}`

### `PATCH /api/v1/cases/{case_id}/extractions/{document_id}`
Human-in-the-Loop edit: buyer corrects or confirms extracted fields prior to Forensics. (Full CNIC inputs submitted accidentally are immediately masked before storage.)
- **Request**:
  ```json
  {
    "field_overrides": {
      "khasra_numbers": ["142/2", "143/1"]
    },
    "confirmed": true
  }
  ```
- **Response `200 OK`**: Updated extraction object with `user_edited_fields` and `confirmed_by_user: true`.

### `POST /api/v1/cases/{case_id}/analyze`
Confirm all extractions and start Stage 2 (`Orchestrator` → `SequentialAgent` pipeline) asynchronously.
- **Request**: `{"preferred_language": "ur", "confirm_all": true}`
- **Response `202 Accepted`**: `{"case_id": "case_9b1deb4d", "status": "ANALYZING"}`

### `GET /api/v1/cases/{case_id}/events` (SSE Stream)
Streams real-time agent/tool progress events (`Content-Type: text/event-stream`). Supports `Last-Event-ID` header to replay missed events from Firestore `audit_events`.
- **Stream payload format**:
  ```text
  id: 4
  event: tool_called
  data: {"event_id":4,"agent_name":"ForensicsAgent","summary":"Ran FOR-005 date-order check","timestamp":"2026-11-29T05:02:11Z"}

  id: 7
  event: finding_downgraded
  data: {"event_id":7,"agent_name":"SkepticAgent","summary":"Downgraded FOR-001 transliteration variance","timestamp":"2026-11-29T05:02:18Z"}

  id: 9
  event: report_ready
  data: {"event_id":9,"agent_name":"ReportAgent","summary":"Risk report ready","report_id":"rep_001","timestamp":"2026-11-29T05:02:26Z"}
  ```

### `GET /api/v1/cases/{case_id}/report`
Fetch the finalized risk report JSON, findings (with evidence, confidence, Skeptic verdicts, and legal citations), and authority checklist.
- **Response `200 OK`**: Includes `disclaimer`, `overall_risk_level`, `executive_summary_en`, `executive_summary_ur`, `findings`, `verification_checklist`, `unverified_notices`, and `pdf_download_url`.

### `GET /api/v1/cases/{case_id}/report/pdf`
Download or stream the generated PDF risk report (`Content-Type: application/pdf`).

### `DELETE /api/v1/cases/{case_id}`
Hard-delete the entire case: purges Firestore (`cases/{case_id}` and all subcollections) and Cloud Storage (`cases/{case_id}/*`).
- **Response `204 No Content`**

