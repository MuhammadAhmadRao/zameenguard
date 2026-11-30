# Architecture & Engineering Decisions (`DECISIONS.md`)

Record every non-obvious technical or product decision here with context, decision, and consequences.

---

## ADR-001: Monorepo Layout & Phase 0 Scaffolding Boundary
- **Date**: 2026-11-28
- **Status**: Accepted
- **Context**: ZameenGuard is a 6-day hackathon project for Google DevFest Pakistan 2026 requiring fast iteration across backend agents, evaluation harness, Flutter client, and Cloud Run deployment.
- **Decision**: Organize everything in a single monorepo (`backend/`, `app/`, `eval/`, `infra/`, `docs/`, `.agents/`). Phase 0 creates only scaffolding, documentation, and a minimal `/health` FastAPI service with no agent or UI feature code.
- **Consequences**: Clear boundaries between components from day one without premature complexity.

## ADR-002: Config-Driven Gemini Model IDs
- **Date**: 2026-11-28
- **Status**: Accepted
- **Context**: Model IDs evolve frequently across Gemini API and Vertex AI, and hardcoding model strings risks breakage or stale references.
- **Decision**: Keep all Gemini model identifiers (`GEMINI_MODEL_ORCHESTRATOR`, `GEMINI_MODEL_VISION`, `GEMINI_MODEL_REASONING`, `GEMINI_MODEL_REPORT`) in environment configuration (`.env.example` / `pydantic-settings`). Verify current model IDs against official Google documentation before implementing Phase 1 agents.
- **Consequences**: Switching models or toggling between Gemini API and Vertex AI (`GOOGLE_GENAI_USE_VERTEXAI`) requires zero code edits.

## ADR-003: Minimal Pinned Dependencies in Phase 0
- **Date**: 2026-11-28
- **Status**: Accepted
- **Context**: Phase 0 only needs to prove that Python 3.11+, Google ADK, and FastAPI work cleanly together via `/health`.
- **Decision**: Pin only `google-adk`, `fastapi`, `uvicorn`, `pydantic-settings`, `python-dotenv`, `pytest`, and `httpx` in `backend/requirements.txt`. Defer `google-cloud-firestore`, `google-cloud-storage`, `firebase-admin`, and PDF/RAG packages to the phases that implement those integrations.
- **Consequences**: Fast, clean environment verification with minimal install footprint and zero unused dependencies.

## ADR-004: Preserve Existing Repository Initial Commit
- **Date**: 2026-11-28
- **Status**: Accepted
- **Context**: The workspace already had `.git` initialized with commit `2aab078` (`Initial commit`, containing `.gitattributes`) synced to `origin/main`.
- **Decision**: Keep `2aab078` intact and add the Phase 0 scaffolding as a single clean commit on `main` rather than rewriting git history.
- **Consequences**: Remote history stays clean with no force-push required.

## ADR-005: Workspace Customization Layout & Slash-Command Skills
- **Date**: 2026-11-28
- **Status**: Accepted
- **Context**: Antigravity 2.0 discovers workspace customizations under `.agents/` (with `.agent/` only as a legacy fallback) and deprecates `.agents/workflows/*.md` in favor of `.agents/skills/<name>/SKILL.md` for `/<name>` slash commands. Additionally, Pakistani property records use two regional *marla* standards (`225` vs `272.25` sq ft) and 5-7-1 hyphenated CNICs.
- **Decision**:
  1. Keep `.agents/` as the canonical workspace root and implement all 4 slash commands (`plan`, `review`, `eval`, `deploy`) as skills under `.agents/skills/<name>/SKILL.md` instead of deprecated `.agents/workflows/*.md`.
  2. Standardize CNIC masking to `*****-****123-4` (preserving the 5-7-1 hyphenated format with at most the last 4 digits visible).
  3. Require an explicit `marla_basis` (`"225_sqft"`, `"272.25_sqft"`, or `"unknown"`) in document extraction schemas so Forensics never silently assumes a single conversion factor.
- **Consequences**: Clean alignment with Antigravity 2.0 discovery and progressive disclosure, unambiguous CNIC redaction, and fewer false positives from regional *marla* differences.

## ADR-006: Vertex AI via ADC & Service Account (No API Keys in Code)
- **Date**: 2026-11-29
- **Status**: Accepted
- **Context**: ZameenGuard runs locally during development and on Google Cloud Run in production. Managing static `GEMINI_API_KEY` secrets increases leak risk and complicates IAM governance.
- **Decision**: Standardize on Vertex AI (`GOOGLE_GENAI_USE_VERTEXAI=true`) using Application Default Credentials (`gcloud auth application-default login`) locally and the Cloud Run service account IAM role (`roles/aiplatform.user`) in production. Keep all Gemini model IDs in environment configuration and verify current model IDs from official Google documentation before configuring runtime environments.
- **Consequences**: Zero static LLM API keys required in code or Cloud Run secrets; seamless IAM-based auditing.

## ADR-007: Punjab Primary Jurisdiction via Swappable Province Packs
- **Date**: 2026-11-29
- **Status**: Accepted
- **Context**: Property registration, stamp duty rates, District Collector (DC) valuation tables, and land-record portals differ across Pakistani provinces and territories (e.g., Punjab PLRA/e-Stamp vs. Islamabad ICT).
- **Decision**: Target **Punjab** as the primary MVP jurisdiction, but isolate all stamp duty percentages, DC/valuation reference tables, *marla* conversion defaults, and authority checklist templates inside a swappable **Province Pack** data/config bundle (`backend/knowledge/provinces/<province>/`), selectable per case (`province="punjab"`).
- **Consequences**: Forensics and Report logic remain jurisdiction-agnostic; adding an ICT (Islamabad) pack later is a data/config addition rather than a code rewrite.

## ADR-008: Source-Backed & Verification-Flagged Legal/Valuation Values
- **Date**: 2026-11-29
- **Status**: Accepted
- **Context**: Stamp duty schedules, DC valuation tables, and statutory section citations can change via Finance Acts or vary by tehsil/mouza. Inventing numbers would produce misleading risk flags.
- **Decision**: Every numeric rule value (stamp duty rate, DC rate entry, fee) and statutory reference in a Province Pack or Legal Knowledge corpus MUST include `source_url` and `verified: true | false`. Any rule or finding relying on an unverified (`verified: false`) placeholder or stale rate MUST be explicitly marked as unverified in both the API payload, PDF report, and Flutter UI.
- **Consequences**: Full auditability and honest uncertainty communication; zero fabricated statutory or valuation numbers.

## ADR-009: Two-Stage ADK Orchestration, SSE Streaming & Local Curated RAG
- **Date**: 2026-11-29
- **Status**: Accepted
- **Context**: The user needs a live "agent activity" timeline in Flutter, a human-in-the-loop review/correction step after document extraction, and strict section-cited legal context over a small corpus within a 6-day build timeline.
- **Decision**:
  1. Split execution into two stages around a Firestore-persisted Human-in-the-Loop checkpoint: **Stage 1** (`Document Intelligence` `LlmAgent` extraction) → user review/edit → **Stage 2** (ADK `Orchestrator` + `SequentialAgent` pipeline over `Forensics`, `Legal Knowledge`, `Skeptic`, and `Report`).
  2. Stream progress events from FastAPI to Flutter using **Server-Sent Events (SSE)** (`GET /cases/{case_id}/events`) backed by an ordered Firestore/in-memory event log.
  3. Implement Legal Knowledge RAG as a deterministic keyword/tag + section-indexed search tool over a small curated local Markdown/JSON corpus (`backend/knowledge/law/`), returning exact statute/section citations.
- **Consequences**: Deterministic stage ordering (Skeptic never bypassed), simple firewall/Cloud Run-friendly streaming with automatic reconnects, and zero extra vector-database operational overhead.

## ADR-010: GCP Project, Regional Layout & Separate Vertex AI Location
- **Date**: 2026-11-30
- **Status**: Accepted
- **Context**: Cloud Run, Firestore, and Cloud Storage should sit together in `us-central1` for baseline low-latency persistence, while specific Vertex AI Gemini model availability can differ by region.
- **Decision**: Use `zameenguard` as the configured `GCP_PROJECT_ID` (`GOOGLE_CLOUD_PROJECT`) and `us-central1` (`GCP_REGION`) for Cloud Run, Firestore, and Cloud Storage, while keeping `GOOGLE_CLOUD_LOCATION` as a separate environment variable for Vertex AI model endpoints.
- **Consequences**: Vertex AI region can be switched via config without relocating Firestore or Cloud Storage resources.

## ADR-011: Firebase Auth Providers & API-Only Data Access
- **Date**: 2026-11-30
- **Status**: Accepted
- **Context**: Judges and first-time users should be able to try ZameenGuard quickly without mandatory account creation while preserving per-user case isolation, and raw documents/PII must stay behind server-side validation and CNIC masking.
- **Decision**: Support **Google** and **Anonymous** Firebase Authentication providers (accepting anonymous tokens). Clients never access Firestore or Cloud Storage directly; all reads/writes pass through the FastAPI backend using Firebase Admin SDK / ADC, enforced by deny-all `firestore.rules` and `storage.rules`.
- **Consequences**: Zero direct client-side database exposure; all upload limits, CNIC redaction, ownership checks, and cascading deletions are enforced in one place.

## ADR-012: Environment-Configured Bucket & Deferred Valuation Verification
- **Date**: 2026-11-30
- **Status**: Accepted
- **Context**: Cloud credits and provisioned GCS buckets are not active during initial local backend foundation work, and Punjab DC/valuation tables need careful source verification.
- **Decision**: Configure the Cloud Storage bucket via `GCS_BUCKET` (populated during the cloud setup phase), run Milestone 1 completely against in-memory repository/blob fakes and auth mocks, and keep Punjab as the active Province Pack (`PROVINCE_PACK=punjab`) with valuation table verification scheduled in Milestone 3.
- **Consequences**: Local backend and Flutter development proceed immediately without cloud dependencies while preserving exact Firestore/GCS production interfaces.




