# ZameenGuard

Multi-agent property due-diligence assistant for Pakistan, built for the **Google DevFest Pakistan 2026 Buildathon** (*"Agents of Change"*).

> **Important Disclaimer**: ZameenGuard provides automated document cross-checking and informational summaries only. **It is NOT legal advice.** Always verify property records with the relevant authority (e.g., PLRA / Arazi Record Center, Sub-Registrar office, Patwari) and a qualified legal professional.

## Repository Structure
See [`AGENTS.md`](./AGENTS.md) for the full project constitution, agent roster, tech stack, and working agreements, and [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) for the system architecture.

- `backend/` — Python 3.11+, Google ADK, FastAPI service (`GET /health` in Phase 0)
- `app/` — Flutter frontend (placeholder in Phase 0)
- `eval/` — Synthetic fraud evaluation cases and harness (placeholder in Phase 0)
- `infra/` — Google Cloud Run deployment scripts (placeholder in Phase 0)
- `docs/` — Architecture documentation and Decision Records (`DECISIONS.md`)

## Phase 0 Quickstart (Backend Health Check)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run tests
pytest

# Run minimal FastAPI server
uvicorn backend.api.main:app --reload --port 8080
# or from repo root: uvicorn backend.api.main:app --reload
```

Verify the health endpoint:
```bash
curl http://localhost:8080/health
# Expected: {"status":"ok"}
```

