# ZameenGuard — Data Model & Schemas (`DATA_MODEL.md`)

> **Privacy Rule**: Full 13-digit Pakistani CNICs (`XXXXX-XXXXXXX-X`) MUST be masked to `*****-****123-4` (last 4 digits max) immediately upon extraction before persisting to Firestore or emitting logs.

---

## 1. Cloud Storage Layout
Bucket: `gs://${GCS_BUCKET_NAME}/`

- **Uploaded source documents**: `cases/{case_id}/uploads/{document_id}.{ext}`
  - Allowed extensions/MIME: `.jpg` (`image/jpeg`), `.png` (`image/png`), `.webp` (`image/webp`), `.pdf` (`application/pdf`).
  - Max size: `10 MB` per file.
- **Generated PDF reports**: `cases/{case_id}/reports/{report_id}.pdf`

---

## 2. Firestore Collections & Fields

### `cases/{case_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `case_id` | `string` | UUIDv4 |
| `owner_uid` | `string` | Firebase Auth UID (enforced on all reads/writes/deletes) |
| `title` | `string` | User label (e.g., `"Lahore Plot #12 Due Diligence"`) |
| `province` | `string` | Active province pack (`"punjab"` for MVP) |
| `preferred_language` | `string` | `"en"` \| `"ur"` |
| `status` | `string` | `CREATED` \| `EXTRACTING` \| `REVIEW_REQUIRED` \| `ANALYZING` \| `COMPLETED` \| `FAILED` |
| `document_count` | `integer` | Count of uploaded files (`0–10`) |
| `summary_risk_level` | `string \| null` | `CRITICAL` \| `HIGH` \| `MEDIUM` \| `LOW` \| `CLEAR` |
| `created_at` | `timestamp` | UTC ISO-8601 |
| `updated_at` | `timestamp` | UTC ISO-8601 |

### `cases/{case_id}/documents/{document_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `document_id` | `string` | UUIDv4 |
| `case_id` | `string` | Parent case ID |
| `document_type_hint` | `string \| null` | Optional user hint (`fard`, `registry_deed`, `stamp_paper`, `sale_agreement`, `online_verification`) |
| `detected_type` | `string \| null` | Classified by Document Intelligence |
| `storage_uri` | `string` | `cases/{case_id}/uploads/{document_id}.{ext}` |
| `mime_type` | `string` | Verified via magic bytes |
| `size_bytes` | `integer` | Enforced `<= 10_485_760` |
| `extraction_status` | `string` | `PENDING` \| `EXTRACTED` \| `UNREADABLE` \| `CONFIRMED` |
| `uploaded_at` | `timestamp` | UTC |

### `cases/{case_id}/extractions/{document_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `document_id` | `string` | Matches document ID |
| `document_type` | `string` | One of the 5 supported types |
| `language_detected` | `string` | `"ur"` \| `"en"` \| `"mixed"` |
| `overall_confidence` | `float` | `0.0–1.0` |
| `fields` | `map` | Per-field `{value, confidence, source_region}` (CNICs pre-masked) |
| `user_edited_fields` | `list[string]` | Field keys modified by buyer during HITL review |
| `confirmed_by_user` | `boolean` | `true` after `PATCH`/`POST /analyze` confirmation |
| `confirmed_at` | `timestamp \| null` | UTC |

### `cases/{case_id}/findings/{finding_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `finding_id` | `string` | UUID or deterministic slug |
| `check_id` | `string` | `FOR-001` .. `FOR-008` or `LLM-REASONING` |
| `title` | `string` | Concise finding summary |
| `initial_severity` | `string` | `CRITICAL` \| `HIGH` \| `MEDIUM` \| `LOW` |
| `final_severity` | `string` | Adjusted after Skeptic (`CRITICAL`..`LOW` or `DISMISSED`) |
| `skeptic_verdict` | `string` | `confirmed` \| `downgraded` \| `dismissed` |
| `skeptic_reason` | `string` | Explanation from Skeptic agent |
| `evidence_quality_score` | `float` | `0.0–1.0` |
| `confidence` | `float` | `0.0–1.0` |
| `evidence` | `list[map]` | `[{document_id, field, observed, expected, confidence}]` |
| `legal_citations` | `list[map]` | `[{act, section, source_url, verified}]` |
| `uses_unverified_rate` | `boolean` | `true` if any referenced Province Pack rate has `verified: false` |

### `cases/{case_id}/reports/{report_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `report_id` | `string` | UUIDv4 |
| `language` | `string` | `"en"` \| `"ur"` |
| `disclaimer` | `string` | Mandatory non-legal-advice notice |
| `overall_risk_level` | `string` | `CRITICAL` \| `HIGH` \| `MEDIUM` \| `LOW` \| `CLEAR` |
| `executive_summary_en` | `string` | Plain-language English summary |
| `executive_summary_ur` | `string` | Plain-language Urdu summary |
| `verification_checklist` | `list[map]` | `[{authority, action_en, action_ur, linked_finding_ids, priority}]` |
| `unverified_notices` | `list[string]` | Explicit warnings for any `verified: false` rates used |
| `pdf_storage_uri` | `string` | `cases/{case_id}/reports/{report_id}.pdf` |
| `created_at` | `timestamp` | UTC |

### `cases/{case_id}/audit_events/{event_id}`
| Field | Type | Notes |
| :--- | :--- | :--- |
| `event_id` | `integer` | Monotonic sequence ID (used for SSE `Last-Event-ID`) |
| `event_type` | `string` | `agent_started`, `tool_called`, `finding_raised`, `finding_downgraded`, `report_ready`, `pipeline_failed` |
| `agent_name` | `string` | Originating ADK agent |
| `summary` | `string` | Safe non-PII status message |
| `metadata` | `map` | Check IDs, timings, non-PII counts only |
| `timestamp` | `timestamp` | UTC |

---

## 3. Pydantic Agent I/O Model Outlines (Design Spec Only)

### `ProvincePack` (Config/Data Model)
| Field | Type | Notes |
| :--- | :--- | :--- |
| `province_id` | `str` | e.g., `"punjab"` |
| `display_name` | `str` | e.g., `"Punjab (PLRA / e-Stamp)"` |
| `default_marla_sqft` | `float` | `225.0` or `272.25` (with explicit basis note) |
| `stamp_duty_rules` | `list[StampDutyRule]` | `{instrument_type, rate_percent, fixed_fee_pkr, source_url, verified}` |
| `valuation_tables` | `list[ValuationEntry]` | `{district, tehsil, locality, unit, rate_pkr, effective_year, source_url, verified}` |
| `authorities` | `list[AuthorityRef]` | `{name, portal_url, verification_steps}` |

### `DocumentIntelligenceInput` / `DocumentIntelligenceOutput`
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `case_id`, `document_id`, `storage_uri`, `mime_type`, `document_type_hint` | `str`, `str`, `str`, `str`, `str \| None` | Identifies uploaded artifact in GCS |
| **Output** | `document_id`, `document_type`, `language_detected`, `overall_confidence`, `fields`, `warnings` | `str`, `Literal[...]`, `Literal["ur","en","mixed"]`, `float`, `dict[str, ExtractedField]`, `list[str]` | Strict extraction JSON with `source_region` & masked CNICs |

### `OrchestratorInput` / `OrchestratorOutput` (`CasePlan`)
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `case_id`, `province`, `confirmed_extractions`, `preferred_language` | `str`, `str`, `list[DocumentExtraction]`, `Literal["en","ur"]` | Confirmed HITL bundle |
| **Output** | `case_id`, `present_document_types`, `missing_document_types`, `applicable_check_ids`, `legal_topics_needed`, `warnings` | `str`, `list[str]`, `list[str]`, `list[str]`, `list[str]`, `list[str]` | Plan stored at `state["case_plan"]` |

### `ForensicsInput` / `ForensicsOutput`
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `case_plan`, `confirmed_extractions`, `province_pack` | `CasePlan`, `list[DocumentExtraction]`, `ProvincePack` | Inputs passed via `Session.state` |
| **Output** | `findings`, `skipped_checks`, `execution_notes` | `list[CandidateFinding]`, `list[SkippedCheck]`, `list[str]` | Candidate findings (`FOR-001..FOR-008`) with deterministic evidence |

### `LegalKnowledgeInput` / `LegalKnowledgeOutput`
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `legal_topics_needed`, `candidate_check_ids`, `province` | `list[str]`, `list[str]`, `str` | Driven by `case_plan` & `findings` |
| **Output** | `citations`, `unverified_references` | `list[LegalCitation]`, `list[str]` | Exact `{act, section, summary, source_url, verified}` |

### `SkepticInput` / `SkepticOutput`
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `candidate_findings`, `confirmed_extractions`, `legal_citations` | `list[CandidateFinding]`, `list[DocumentExtraction]`, `list[LegalCitation]` | Full evidence context |
| **Output** | `reviewed_findings` | `list[ReviewedFinding]` | Adds `verdict` (`confirmed`/`downgraded`/`dismissed`), `reason`, `evidence_quality_score`, `final_severity` |

### `ReportInput` / `ReportOutput`
| Direction | Field | Type | Description |
| :--- | :--- | :--- | :--- |
| **Input** | `case_id`, `preferred_language`, `reviewed_findings`, `legal_citations`, `skipped_checks`, `province_pack` | Typed models | All verified outputs |
| **Output** | `disclaimer`, `overall_risk_level`, `executive_summary_en`, `executive_summary_ur`, `findings_section`, `verification_checklist`, `unverified_notices` | Typed fields | Rendered to JSON + PDF (`ReportLab` / `WeasyPrint`) |

---

## 4. PII, Masking & Deletion Behavior
- **Stored PII (Minimized)**: Party names and father/husband names extracted from documents (required for cross-document identity verification), masked CNICs (`*****-****123-4`), and user email/UID in Firebase Auth.
- **Never Stored or Logged**: Full 13-digit CNIC numbers, raw OCR text dumps in logs, or unmasked `raw_excerpt` strings containing CNIC digits.
- **User-Triggered Hard Deletion (`DELETE /cases/{case_id}`)**:
  1. Verifies `case.owner_uid == auth_user.uid`.
  2. Deletes all objects under `gs://${GCS_BUCKET_NAME}/cases/{case_id}/`.
  3. Recursively deletes subcollections (`documents`, `extractions`, `findings`, `reports`, `audit_events`) and the parent `cases/{case_id}` document in Firestore.
  4. Returns `204 No Content`.

