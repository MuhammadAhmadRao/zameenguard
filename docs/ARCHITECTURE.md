# ZameenGuard — System Architecture (`ARCHITECTURE.md`)

> **Mandatory Disclaimer**: ZameenGuard is an automated property due-diligence assistant for Pakistan. **It is NOT legal advice.** Every output, report, and UI screen must prominently display this disclaimer.

---

## 1. Component Architecture

ZameenGuard runs as a stateless Cloud Run backend (`FastAPI` + `google-adk==2.15.1`) backed by managed Google Cloud / Firebase services, with a Flutter web-first client (`app/`) and a synthetic evaluation harness (`eval/`).

```mermaid
flowchart LR
    Client["Flutter Web/Mobile Client"] -->|"Firebase ID Token + REST"| API["FastAPI API on Cloud Run"]
    Client -->|"SSE Event Stream"| API
    API -->|"Verify JWT"| Auth["Firebase Auth"]
    API -->|"Upload & Download PDF/Images"| GCS["Google Cloud Storage"]
    API -->|"Cases, Extractions, Findings, Audit"| FS["Cloud Firestore"]
    API -->|"Background Runner.run_async"| ADK["Google ADK Pipeline"]
    ADK -->|"GOOGLE_GENAI_USE_VERTEXAI=true (ADC / SA)"| Vertex["Vertex AI Gemini Models"]
    ADK -->|"Read Active Pack"| Prov["Province Pack Config (Punjab)"]
    ADK -->|"Section-Cited Search"| Law["Curated Law Corpus (Local)"]
```

*(Stretch goal: **Voice Q&A** adds a Gemini Live API audio session grounded in the finalized `reports/{report_id}` JSON.)*

---

## 2. Two-Stage Multi-Agent Flow & Human-in-the-Loop

Execution is split into **Stage 1 (Extraction)** and **Stage 2 (Analysis)** around an explicit **Human-in-the-Loop (HITL) Extraction Review** checkpoint so low-confidence OCR errors (e.g., a misread *khasra* digit or Urdu spelling) are corrected by the buyer *before* Forensics runs.

```mermaid
flowchart TD
    Upload["Buyer Uploads 1-5 Docs"] --> Stage1["Stage 1: Document Intelligence LlmAgent (Gemini Vision)"]
    Stage1 -->|"Mask CNICs + Per-Field Confidence"| HITL["HITL Gate: Buyer Reviews & Edits Extractions"]
    HITL -->|"POST /analyze (Confirmed Fields)"| Orch["Stage 2a: Orchestrator LlmAgent (Case Plan & Doc Inventory)"]

    Orch -->|"Session.state: case_plan"| Seq["Stage 2b: SequentialAgent AnalysisPipeline"]
    Seq --> Forensics["Forensics LlmAgent + Deterministic FunctionTools"]
    ForensicsTools["Python Tools: FOR-001..FOR-008 + Province Pack"] <--> Forensics
    Forensics -->|"state: forensics_findings"| Legal["Legal Knowledge LlmAgent + Section Search Tool"]
    Legal -->|"state: legal_citations"| Skeptic["Skeptic LlmAgent (Challenge, Score, Confirm/Downgrade/Dismiss)"]
    Skeptic -->|"state: skeptic_review"| Report["Report LlmAgent (JSON + PDF + Urdu/English + Checklist)"]
    Report -->|"Persist & Emit report_ready"| SSE["SSE Stream to Flutter Timeline"]
```

---

## 3. Google ADK Orchestration Design (`google-adk==2.15.1`)

We verified the available primitives in the installed `google-adk==2.15.1` package: `LlmAgent`, `SequentialAgent`, `ParallelAgent`, `AgentTool`, `FunctionTool`, `Runner.run_async`, `InMemorySessionService` / `DatabaseSessionService`, `Session.state`, `output_key`, `output_schema`, and agent/tool lifecycle callbacks (`before_agent_callback`, `after_tool_callback`, `after_agent_callback`, `retry_config`).

### Pattern Comparison & Choice

| ADK Pattern | Pros | Cons | Verdict |
| :--- | :--- | :--- | :--- |
| **LLM `sub_agents` (`transfer_to_agent`)** | Flexible routing | Non-deterministic; LLM can skip Skeptic or loop unexpectedly | Rejected for core pipeline |
| **Pure `AgentTool` hub under one `LlmAgent`** | Dynamic tool selection | Higher token cost; harder to guarantee strict Skeptic-after-Forensics ordering | Used only selectively if needed; not whole pipeline |
| **`Orchestrator LlmAgent` + `SequentialAgent` (`AnalysisPipeline`)** | Orchestrator reasons about missing docs/checks via tools; `SequentialAgent` guarantees deterministic ordering (`Forensics` → `LegalKnowledge` → `Skeptic` → `Report`) sharing `Session.state` via `output_key` | Fixed stage order after planning | **Chosen** — simplest genuinely agentic design with hard safety guarantees |

### How State Flows in `google-adk`
- **Invocation**: FastAPI launches `Runner.run_async(user_id=..., session_id=..., state_delta={...})` in a background `asyncio.Task`.
- **Shared State (`Session.state`)**:
  - `case_context`: `{case_id, province, preferred_language}`
  - `confirmed_extractions`: user-verified JSON extractions (masked CNICs only)
  - `case_plan` (`output_key` of `Orchestrator`)
  - `forensics_findings` (`output_key` of `Forensics`)
  - `legal_citations` (`output_key` of `LegalKnowledge`)
  - `skeptic_review` (`output_key` of `Skeptic`)
  - `final_report` (`output_key` of `Report`)
- **Strict Boundaries**: Every agent defines Pydantic `output_schema` so malformed outputs fail validation before entering downstream state.

---

## 4. Async Processing & Live Timeline Transport

When `POST /cases/{case_id}/extract` or `POST /cases/{case_id}/analyze` is called, FastAPI returns `202 Accepted` immediately and runs the ADK `Runner` in a background task. ADK lifecycle callbacks (`before_agent_callback`, `before_tool_callback`, `after_tool_callback`, `after_agent_callback`) append ordered `AuditEvent` records to Firestore (`audit_events`) and push to an in-memory per-case `asyncio.Queue` fan-out.

### Transport Comparison & Choice

| Option | Pros | Cons | Verdict |
| :--- | :--- | :--- | :--- |
| **Server-Sent Events (SSE)** | Standard HTTP/1.1 & HTTP/2 over Cloud Run; unidirectional push matches progress stream; built-in `Last-Event-ID` replay from Firestore | Server-to-client only (fine since edits/triggers use REST) | **Chosen** (`GET /cases/{case_id}/events`) |
| **WebSockets** | Bidirectional | Unnecessary complexity; Cloud Run sticky connection/timeout management | Rejected |
| **Direct Firestore Listeners** | Zero backend streaming code | Couples Flutter UI directly to Firestore schema & security rules; harder local testing | Rejected |

**Events Emitted**: `extraction_started`, `document_extracted`, `review_required`, `agent_started`, `tool_called`, `finding_raised`, `finding_downgraded`, `report_ready`, `pipeline_failed`.

---

## 5. Legal Knowledge RAG Design & Curated Sources

### RAG Option Comparison & Choice

| Option | Pros | Cons | Verdict |
| :--- | :--- | :--- | :--- |
| **Local Curated Markdown/JSON Corpus + Deterministic Section/Keyword `FunctionTool`** | Zero extra cloud infra; 100% deterministic citations; fast; trivial to unit-test and verify in `/eval` | Scales only to curated summaries (tens of sections) | **Chosen** — ideal for a small, high-precision curated legal set |
| **Vertex AI Search / Discovery Engine** | Managed semantic search | Extra GCP provisioning & latency for ~15–25 statutory sections | Rejected for MVP |
| **External Vector DB (`pgvector` / Qdrant)** | Dense embeddings | Operational overhead + risk of unverified/fuzzy chunk boundaries | Rejected for MVP |

### Curated Source Documents (`backend/knowledge/law/`)
Every entry carries `{act, section, title, summary, source_url, verified}`:
1. **Transfer of Property Act, 1882 — Section 54**: Defines sale of immovable property (≥ PKR 100 requires a registered instrument) and clarifies that a contract for sale (*iqrar nama* / *bayana*) does not itself create ownership or charge.
2. **Registration Act, 1908 — Sections 17 & 49**: Section 17(1)(b) mandates compulsory registration of sale deeds; Section 49 renders unregistered deeds ineffective to pass title or serve as primary proof of transfer.
3. **Stamp Act, 1899 (Punjab Amendments) — Section 27-A & Schedule I (Articles 23, 5(cc))**: Stamp duty on conveyance is assessed on the higher of declared value or District Collector (DC) valuation table; e-Stamp portal reference (`https://es.punjab.gov.pk`).
4. **Punjab Land Revenue Act, 1967 — Sections 41-A, 41-B, 42, 42-A**: Duty to report mutations (*intiqal*) and transition from manual *patwari* entry to computerized Arazi Record Centres (ARCs).
5. **Punjab Land Records Authority (PLRA) Act, 2017 (Act VI of 2017) — Sections 17 & 28**: Establishes PLRA, computerized *fard* issuance, and overriding digitized authority (`https://www.punjab-zameen.gov.pk`, `https://onlinefard.punjab-zameen.gov.pk`, `https://eregistration.punjab-zameengov.pk` → `https://eregistration.punjab-zameen.gov.pk`).
6. **Punjab Province Pack (`backend/knowledge/provinces/punjab/`)**: Modular YAML/JSON data holding stamp duty rate tables, sample DC valuation bands, *marla* basis rules (`225` vs `272.25` sq ft), and authority checklist templates. Every numeric entry includes `source_url` and `verified: true | false`.

---

## 6. Failure Handling & Resilience

| Failure Mode | Handling Strategy |
| :--- | :--- |
| **Low-confidence OCR field (`confidence < 0.75`)** | Highlighted in yellow on the HITL Extraction Review screen; Skeptic treats low-confidence source fields as downgrade signals rather than hard fraud. |
| **Unreadable / blurry / wrong file** | Upload validator checks magic bytes + size (`≤ 10 MB`). If Vision yields `< 0.35` overall confidence or detects non-document image, Document Intelligence marks status `unreadable` and prompts user to re-upload without failing valid sibling docs. |
| **Vertex AI transient / 429 errors** | Configure ADK `retry_config` (exponential backoff, max 3 retries) on `LlmAgent` and `timeout` guard per stage (`60s` extraction, `90s` Stage 2). |
| **Partial document set (e.g., only 2 of 5 docs)** | Orchestrator records missing document types in `case_plan`; Forensics runs only checks whose required document pairs exist and explicitly flags *"Incomplete document bundle — checks X/Y skipped"* in the report. |
| **Unhandled pipeline exception** | Emit `pipeline_failed` SSE event with sanitized error code (no stack traces/PII), mark case `FAILED`, and allow safe retry from confirmed extractions. |
