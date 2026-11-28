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

