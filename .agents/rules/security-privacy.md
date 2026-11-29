---
trigger: always_on
---

# Security & Privacy Guardrails

These guardrails are mandatory across all code, tests, evaluations, and deployments:

1. **Synthetic Data Only**: Never upload, commit, or test with real people's property documents, CNICs, or personal records. All fixtures under `backend/tests/` and `eval/cases/` must be 100% synthetic.
2. **Mask CNIC Numbers (Last 4 Digits Max)**: Immediately redact Pakistani CNICs (`XXXXX-XXXXXXX-X`) upon extraction so at most the last 4 digits are preserved (e.g., `*****-****123-4`). Never persist or return full 13-digit CNICs.
3. **No PII in Logs**: Never log unmasked CNICs, full personal names, addresses, phone numbers, raw document text, or auth tokens. Log only IDs (`case_id`, `document_id`), check IDs, timings, and sanitized error types.
4. **Secrets & Model IDs via Environment Only**: Never hardcode API keys, service-account JSON, bucket names, or Gemini model IDs in source code. Load everything via environment variables (`backend/api/config.py`) and document keys in `.env.example`.
5. **Strict Upload Validation**: Restrict uploaded files to approved image/PDF formats (`image/jpeg`, `image/png`, `image/webp`, `application/pdf`) verified by content-type/magic bytes, and enforce an explicit maximum file size limit (e.g., 10 MB per file).
6. **Case Deletion Required**: Provide and maintain a `DELETE /cases/{case_id}` endpoint (authenticated to the owning user) that deletes both the Firestore case/extractions/findings/audit records and the associated Cloud Storage objects.
7. **Mandatory Non-Legal-Advice Disclaimer**: Every user-facing report, summary, and UI screen displaying findings must state clearly that ZameenGuard is NOT legal advice.

