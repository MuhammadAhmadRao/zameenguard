---
name: cloudrun-deploy
description: >-
  Runbook for containerizing the ZameenGuard FastAPI backend, deploying to
  Google Cloud Run, configuring required environment variables, verifying
  /health, and rolling back revisions. Use when building infra/ scripts or
  deploying to Cloud Run.
---

# Google Cloud Run Deployment Runbook

Use this skill when packaging `backend/` and deploying or rolling back the ZameenGuard API on Google Cloud Run.

## 1. Containerization (`backend/Dockerfile`)
- Base image: `python:3.12-slim` (matching verified local CPython `3.12`).
- Install pinned dependencies from `backend/requirements.txt`.
- Run as a non-root user and bind `uvicorn` to `0.0.0.0:${PORT:-8080}`:
  ```dockerfile
  CMD ["sh", "-c", "uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
  ```
- Never copy `.env`, service-account JSONs, or `.venv/` into the container image (enforce via `.dockerignore`).

## 2. Required Environment Variables & Secrets
Ensure Cloud Run configuration matches `.env.example`:
- **Non-secret env vars** (`--set-env-vars`):
  - `APP_NAME=ZameenGuard`
  - `APP_ENV=production`
  - `LOG_LEVEL=INFO`
  - `GOOGLE_GENAI_USE_VERTEXAI` (`true` for Vertex AI on Cloud Run, or `false` if using Secret Manager Gemini API key)
  - `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`
  - `GEMINI_MODEL_ORCHESTRATOR`, `GEMINI_MODEL_VISION`, `GEMINI_MODEL_REASONING`, `GEMINI_MODEL_REPORT` (verified official model IDs)
  - `GCS_BUCKET_NAME`, `FIRESTORE_DATABASE`, `FIREBASE_PROJECT_ID`
- **Secrets** (`--set-secrets` via Google Secret Manager, never plain env flags in committed scripts):
  - `GEMINI_API_KEY` (if `GOOGLE_GENAI_USE_VERTEXAI=false`)

## 3. Deploy Procedure
1. Run full backend tests locally before deploying:
   ```bash
   backend/.venv/bin/pytest
   ```
2. Build and deploy from the repository root (confirm target GCP project and region first):
   ```bash
   gcloud run deploy zameenguard-api \
     --source . \
     --region "${GOOGLE_CLOUD_LOCATION}" \
     --platform managed \
     --allow-unauthenticated
   ```
   *(Update `--allow-unauthenticated` vs authenticated ingress per phase requirements; Firebase Auth still protects user endpoints at the API layer.)*

## 4. Post-Deploy Verification (`/health`)
Fetch the deployed service URL and verify HTTP `200` and `{"status":"ok"}`:
```bash
SERVICE_URL=$(gcloud run services describe zameenguard-api --region "${GOOGLE_CLOUD_LOCATION}" --format 'value(status.url)')
curl -fsS "${SERVICE_URL}/health"
```
Confirm Cloud Run logs (`gcloud run services logs read zameenguard-api`) show clean startup with zero PII or secrets logged.

## 5. Rollback Procedure
If `/health` fails or regressions appear:
1. List recent revisions:
   ```bash
   gcloud run revisions list --service zameenguard-api --region "${GOOGLE_CLOUD_LOCATION}"
   ```
2. Route 100% of traffic back to the last known healthy revision:
   ```bash
   gcloud run services update-traffic zameenguard-api \
     --region "${GOOGLE_CLOUD_LOCATION}" \
     --to-revisions="<LAST_GOOD_REVISION>=100"
   ```
3. Re-verify `curl -fsS "${SERVICE_URL}/health"` after rollback.

