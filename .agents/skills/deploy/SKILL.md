---
name: deploy
description: >-
  Slash-command workflow (/deploy) to run tests, deploy the backend to Google
  Cloud Run via the cloudrun-deploy skill, and verify /health on the deployed URL.
---

# `/deploy` — Test, Deploy to Cloud Run, and Verify Health

Follow this ordered release checklist:

1. **Run Test Suite**: Execute `backend/.venv/bin/pytest` (and `flutter test` if `app/` is active). Abort deployment if any test fails.
2. **Pre-Deploy Hygiene**: Verify `git status` is clean of `.env` or secret files and confirm target GCP project, region, and env vars/secrets match `.env.example`.
3. **Deploy via `cloudrun-deploy`**: Load and follow `.agents/skills/cloudrun-deploy/SKILL.md` to build and deploy `zameenguard-api` to Google Cloud Run.
4. **Verify Live `/health`**: Request `GET <SERVICE_URL>/health` and confirm HTTP `200` with `{"status":"ok"}`. If verification fails, execute the rollback procedure in `cloudrun-deploy` immediately.

