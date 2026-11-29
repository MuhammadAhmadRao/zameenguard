# ZameenGuard — Test & Synthetic Evaluation Strategy (`TEST_STRATEGY.md`)

> **Mandatory Rule**: All test fixtures and `/eval` cases MUST be **100% synthetic**. Never use real citizens' property documents, names, or CNICs.

---

## 1. Three-Layer Testing Pyramid

### Layer 1: Deterministic Tool Unit Tests (`backend/tests/test_tools_*.py`)
Every Python helper and ADK `FunctionTool` runs without LLM calls or network access:
- **CNIC Masking (`test_cnic_masking.py`)**: Tests hyphenated (`12345-1234567-1`), unhyphenated (`1234512345671`), embedded snippets, and Urdu/Arabic digits; asserts zero 13-digit sequences survive.
- **Name Normalization (`test_name_normalization.py`)**: Tests `Muhammad`/`Mohammed`/`Mohd`, `S/O` / `D/O` / `W/O` parsing, and distinct father-name separation.
- **Land Units (`test_area_conversion.py`)**: Tests `1 kanal = 20 marla`, `225` vs `272.25` sq-ft/marla, unknown-basis ambiguity detection, and `1%` rounding tolerance.
- **Forensics Rules `FOR-001`..`FOR-008` (`test_forensics_tools.py`)**: Tests positive trigger, clean pass, missing-document skip, and `FOR-008` `verified: false` severity capping for every check.
- **Province Pack & Legal Corpus (`test_knowledge.py`)**: Verifies every numeric duty/valuation entry has `source_url` and `verified` boolean, and `search_legal_corpus` returns exact statutory sections.
- **API & Upload Guardrails (`test_api_cases.py`)**: Verifies Firebase auth dependency override, magic-byte MIME check, `10 MB` cap rejection (`413`), HITL `PATCH` masking, and `DELETE /cases/{case_id}` cleanup.

### Layer 2: Mocked Agent Contract & Pipeline Tests (`backend/tests/test_agents_*.py`)
Runs in CI with zero live Vertex AI calls:
- Validates prompt files load cleanly from `backend/agents/prompts/`.
- Uses mocked/stubbed Gemini responses to test `DocumentExtraction`, `CasePlan`, `ForensicsOutput`, `LegalKnowledgeOutput`, `SkepticOutput` (`verdict`, `reason`, `evidence_quality_score`), and `FinalReport` Pydantic validation.
- Verifies ADK callbacks emit ordered SSE `AuditEvent`s without PII leaks in logs.

### Layer 3: End-to-End Evaluation Harness (`/eval`)
Runs the full analysis pipeline (`Orchestrator` → `Forensics` → `LegalKnowledge` → `Skeptic` → `Report`) against synthetic cases under `eval/cases/`:
- **Target Case Count (MVP)**: **22 synthetic cases**:
  - **6 Clean / Noisy Cases** (`expected_fraud: false`): Consistent documents containing intentional realistic noise (transliteration variants like `Mohammad` vs `Muhammad`, mild OCR typos on non-critical words, mixed `225`/`272.25` *marla* notation where basis clarifies match) to stress-test Skeptic false-positive suppression.
  - **16 Single-Planted-Fraud Cases** (`expected_fraud: true`): **2 cases per check** across `FOR-001` through `FOR-008`, each injecting **exactly one** planted defect from a clean baseline.
- **Target Thresholds**:
  - **Overall Detection Rate (Recall / TPR)**: **≥ 90%** (`≥ 15/16` fraudulent cases flagged with the matching `planted_check_id` and cited evidence).
  - **Overall False-Positive Rate (FPR)**: **≤ 10%** (`0/6` clean cases flagged with surviving `MEDIUM`/`HIGH`/`CRITICAL` alerts after Skeptic).

---

## 2. Synthetic Document Generator Plan (`eval/synth_gen/`)
To test Document Intelligence (Vision) end-to-end without real documents, we will build a deterministic Python generator producing realistic synthetic images/PDFs:

1. **Templates (HTML/CSS → Headless Chromium or ReportLab/Pillow)**:
   - **Fard (*PLRA Arazi Record* style)**: Tabular header with fictional Mauza/Tehsil/District, Khewat/Khatooni/Khasra columns, owner table with Urdu + English labels, and stamped watermark `"SYNTHETIC TEST FIXTURE - NOT REAL"`.
   - **Registry Deed (*Bai Nama*)**: Bilingual English/Urdu legal prose block, seller/buyer details, *khasra* & area, declared price, sub-registrar stamp block.
   - **Punjab e-Stamp Paper**: Green-tinted header banner, QR placeholder, serial number, issue date, purchaser, stamp value PKR.
   - **Sale Agreement (*Iqrar Nama*)**: Bilingual terms, *bayana* & total price, witness signature blocks.
   - **Online Verification Screenshot**: Simulated PLRA / e-Stamp verification web card showing reference ID, verified/mismatch status, owner names, and timestamp.
2. **Urdu/English Bilingual Rendering**: Use `Noto Naskh Arabic` / `Noto Nastaliq Urdu` fonts (via HTML/Chromium CSS `dir="rtl"` or `arabic-reshaper` + `python-bidi` in Pillow) so Urdu *Nastaliq/Naskh* renders cleanly without broken glyphs.
3. **Realistic Scan Artifacts**: Apply configurable mild rotation (`±1.5°`–`3°`), subtle paper grain/contrast jitter, mild Gaussian blur (`radius 0.4–0.8`), and JPEG compression (`quality 75–88`) so Gemini Vision faces realistic mobile-photo conditions.
4. **Fake Identities Only**: Use an explicit synthetic name/ID pool (e.g., `"Fictional Seller Tariq"`, synthetic dummy CNIC pattern `00000-0000101-1` masked in outputs).
5. **Automated Fraud Mutator + `label.json`**:
   - Generates a clean baseline bundle (`case_clean_001`) first, then clones it and mutates **one** field (e.g., shifting `stamp_paper.issue_date` after `registry_deed.execution_date` for `FOR-005`, or halving `declared_consideration_pkr` below the Punjab Province Pack table for `FOR-008`), re-renders only the mutated document, and emits ground-truth `label.json` automatically.

