# ZameenGuard — Build Plan (`BUILD_PLAN.md`)

- **Today**: Sunday, 29 Nov 2026
- **Submission Deadline**: Friday, 4 Dec 2026, 11:59 PM PKT (6 build days)
- **Live Judging**: Sunday, 6 Dec 2026 (Saturday 5 Dec reserved for rehearsal & buffer)
- **Build Principle**: **Shippable, deployed, and demo-able end-to-end by Day 5.** Every slice ends with passing tests (`pytest` / `flutter test`).

---

## Schedule Overview

| Day | Focus | End-of-Day Milestone |
| :--- | :--- | :--- |
| **Day 1 (Sun 29 Nov)** | Backend Skeleton, Cloud Run Deploy, Data Layer & Province Pack | `/health` + Firestore + GCS + Firebase Auth live on Cloud Run |
| **Day 2 (Mon 30 Nov)** | Synthetic Document Generator, 22 Eval Cases & Harness Skeleton | Synthetic images/PDFs + `label.json` generated; `FOR-001..008` unit-tested |
| **Day 3 (Tue 1 Dec)** | Agents One by One (Doc Intel, Forensics, Legal Knowledge, Skeptic, Report, Orchestrator + SSE) | End-to-end backend pipeline passing `/eval` (`≥ 90%` recall, `≤ 10%` FPR) |
| **Day 4 (Wed 2 Dec)** | Flutter Web UI (Auth, Upload, HITL Review, SSE Timeline, Findings + Urdu/RTL, PDF, Delete) | Full buyer journey working end-to-end against Cloud Run API |
| **Day 5 (Thu 3 Dec)** | Voice Q&A Stretch (Gemini Live API) OR Early Hardening + E2E QA | Feature-complete app deployed & tested end-to-end |
| **Day 6 (Fri 4 Dec)** | Hardening, Final `/eval` Run, Demo Video, README & Submission (< 11:59 PM PKT) | Submitted before deadline with verified Cloud Run URL |

---

## Ordered Task Breakdown

### Milestone 1: Backend Skeleton, Cloud Run & Data Layer (Day 1 — Sun 29 Nov)
1. **Task 1.1 — Config, Pydantic Schemas & CNIC Masking**
   - *Deps*: Phase 0 backend (`backend/api/main.py`).
   - *Acceptance Criteria*: `Settings` supports Vertex AI (`GOOGLE_GENAI_USE_VERTEXAI=true`), model IDs from env, upload limits; `mask_cnic()` passes unit tests on all CNIC formats.
   - *Antigravity Prompt Chunk*: `/plan` "Implement `backend/tools/schemas.py`, `cnic_masking.py`, and updated `config.py` with unit tests."
2. **Task 1.2 — Punjab Province Pack & Curated Legal Corpus**
   - *Deps*: Task 1.1.
   - *Acceptance Criteria*: `backend/knowledge/provinces/punjab/` and `backend/knowledge/law/` created; every rate/citation carries `source_url` and `verified: bool`; loader unit tests pass.
   - *Antigravity Prompt Chunk*: `/plan` "Create Punjab Province Pack data, curated law corpus, and deterministic loader/search tools with unit tests."
3. **Task 1.3 — Firestore, GCS, Firebase Auth & Case CRUD + `DELETE /cases/{case_id}`**
   - *Deps*: Task 1.1.
   - *Acceptance Criteria*: `POST /cases`, `GET /cases`, `GET /cases/{id}`, `POST /documents` (magic-byte + `10 MB` check), `DELETE /cases/{id}` implemented with repository abstractions and `pytest` tests using in-memory/mocked GCP backends.
   - *Antigravity Prompt Chunk*: `/plan` "Implement Firestore/GCS storage services, Firebase Auth middleware, and Case/Upload/Delete REST endpoints with tests."
4. **Task 1.4 — Containerize & Deploy Baseline to Cloud Run**
   - *Deps*: Task 1.3.
   - *Acceptance Criteria*: `backend/Dockerfile`, `.dockerignore`, and `infra/deploy.sh` created; Cloud Run service responds `200 OK` on `/health` with Vertex AI IAM permissions verified.
   - *Antigravity Prompt Chunk*: `/deploy` using `cloudrun-deploy`.

### Milestone 2: Synthetic Data Generator & Eval Harness (Day 2 — Mon 30 Nov)
5. **Task 2.1 — Deterministic Forensics Tools (`FOR-001`..`FOR-008`)**
   - *Deps*: Tasks 1.1, 1.2.
   - *Acceptance Criteria*: All 8 deterministic Python functions implemented in `backend/tools/forensics_tools.py` with full `pytest` coverage (including `FOR-008` under-declaration & `verified: false` handling).
   - *Antigravity Prompt Chunk*: `/plan` "Implement deterministic Forensics tools FOR-001 through FOR-008 with unit tests."
6. **Task 2.2 — Synthetic Bilingual Document Generator & 22 Eval Cases**
   - *Deps*: Task 1.2.
   - *Acceptance Criteria*: `eval/synth_gen/` generates synthetic *fard*, *deed*, *stamp paper*, *agreement*, and *online verification* images/PDFs (Urdu+English, mild skew/noise, fake names only) across 6 clean + 16 single-fraud cases with `label.json`.
   - *Antigravity Prompt Chunk*: `/plan` "Build synthetic bilingual document generator and generate 22 labeled eval cases under `eval/cases/`."
7. **Task 2.3 — Eval Harness Runner (`eval/harness/`)**
   - *Deps*: Tasks 2.1, 2.2.
   - *Acceptance Criteria*: Runner computes per-check detection rate and FPR and writes JSON + markdown summary; smoke-tested on deterministic tools first.
   - *Antigravity Prompt Chunk*: `/plan` "Implement `eval/harness/run_eval.py` computing TPR/FPR per check ID with tests."

### Milestone 3: Multi-Agent Pipeline One by One (Day 3 — Tue 1 Dec)
8. **Task 3.1 — Document Intelligence Agent (`POST /extract` & `PATCH /extractions`)**
   - *Deps*: Tasks 1.1, 1.3, 2.2.
   - *Acceptance Criteria*: Extracts all 5 synthetic document types via Vertex AI Gemini Vision into `DocumentExtraction`, masks CNICs, flags `< 0.75` confidence, and supports HITL `PATCH` overrides.
   - *Antigravity Prompt Chunk*: `/plan` "Implement Document Intelligence ADK agent, prompt `doc_intel_v1.md`, extraction/HITL endpoints, and tests."
9. **Task 3.2 — Forensics, Legal Knowledge & Skeptic Agents**
   - *Deps*: Tasks 1.2, 2.1, 3.1.
   - *Acceptance Criteria*: Each `LlmAgent` defined with versioned prompt, strict Pydantic `output_schema`, `FunctionTool` bindings, and mocked `pytest` tests; Skeptic outputs `verdict`, `reason`, and `evidence_quality_score`.
   - *Antigravity Prompt Chunk*: `/plan` "Implement Forensics, LegalKnowledge, and Skeptic ADK agents with versioned prompts and mocked tests."
10. **Task 3.3 — Report Agent (JSON + Bilingual PDF) & Orchestrator + SSE Stream**
    - *Deps*: Task 3.2.
    - *Acceptance Criteria*: `OrchestratorAgent` + `SequentialAgent` pipeline runs on `POST /analyze`, streams SSE events (`GET /events`), generates English/Urdu report + PDF with mandatory disclaimer + `verified: false` notices.
    - *Antigravity Prompt Chunk*: `/plan` "Implement ReportAgent (with PDF generation), OrchestratorAgent, SequentialAgent pipeline, and SSE `/events` endpoint."
11. **Task 3.4 — Full Pipeline `/eval` Gate**
    - *Deps*: Tasks 2.3, 3.3.
    - *Acceptance Criteria*: `/eval` achieves `≥ 90%` detection rate and `≤ 10%` FPR; tune prompts/Skeptic rules if needed.
    - *Antigravity Prompt Chunk*: `/eval`.

### Milestone 4: Flutter Web-First UI (Day 4 — Wed 2 Dec)
12. **Task 4.1 — Flutter App Shell, Firebase Auth & Case Upload Flow**
    - *Deps*: Task 1.3, 1.4.
    - *Acceptance Criteria*: Feature-first `app/lib/features/{auth,cases,upload}/`, persistent disclaimer banner, file/camera upload with validation.
    - *Antigravity Prompt Chunk*: `/plan` "Scaffold Flutter web app with Firebase Auth, Cases Dashboard, and New Case Upload screens."
13. **Task 4.2 — HITL Review Screen, SSE Live Timeline, Findings & Urdu/RTL + PDF/Delete**
    - *Deps*: Tasks 3.3, 4.1.
    - *Acceptance Criteria*: Interactive field editing on Review screen, live SSE timeline cards, Findings Dashboard with evidence/confidence/Skeptic badges, working Urdu RTL toggle, PDF download, and `Delete Case` modal.
    - *Antigravity Prompt Chunk*: `/plan` "Implement HITL Review, SSE Live Timeline, Findings/Report Dashboard, Urdu RTL toggle, PDF download, and Delete Case in Flutter."

### Milestone 5: Stretch Goal — Voice Q&A (Day 5 — Thu 3 Dec)
14. **Task 5.1 — Gemini Live API Voice Q&A (Stretch)**
    - *Deps*: Milestone 4 complete and green.
    - *Acceptance Criteria*: Grounded Urdu/English voice Q&A over finalized report JSON (cut immediately if Milestone 4 slips past Day 4 evening).
    - *Antigravity Prompt Chunk*: `/plan` "Add optional Gemini Live API voice Q&A endpoint and Flutter mic drawer grounded in report JSON."

### Milestone 6: Hardening, Demo & Submission (Day 6 — Fri 4 Dec)
15. **Task 6.1 — End-to-End Smoke, Security Audit & Cloud Run Redeploy**
    - *Deps*: Milestones 1–4.
    - *Acceptance Criteria*: `/review` passes with 0 critical/high issues; `/eval` report archived; live Cloud Run + Flutter Web tested end-to-end with 5 synthetic docs in `< 60s`.
16. **Task 6.2 — 5-Minute Demo Video, Submission Write-up & Final Push**
    - *Deps*: Task 6.1.
    - *Acceptance Criteria*: Recorded 5-minute demo matching `SPEC.md` script, `README.md` updated with live links, submitted before **Fri 4 Dec 2026, 11:59 PM PKT**.

---

## Cut List (Drop in This Exact Order If Time Runs Short)
1. **Cut 1**: Gemini Live API Voice Q&A (stretch goal — keep text Urdu/English summaries & RTL toggle).
2. **Cut 2**: ICT (Islamabad) Province Pack (already deferred; Punjab pack demonstrates swappable architecture).
3. **Cut 3**: Fancy PDF layout styling (fall back to clean, minimal single-column ReportLab PDF with Urdu + English + disclaimer + checklist).
4. **Cut 4**: Camera-specific native hooks in Flutter (standard responsive file picker already opens mobile camera/gallery on mobile web browsers).
5. **Never Cut**: CNIC masking, HITL Extraction Review, Deterministic Forensics (`FOR-001..008`), Skeptic verification, SSE timeline, `DELETE /cases/{case_id}`, `/eval` metrics, and the non-legal-advice disclaimer.

