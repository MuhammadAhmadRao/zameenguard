# ZameenGuard — Agent Contracts (`AGENT_CONTRACTS.md`)

All agents are built with `google-adk==2.15.1` (`LlmAgent` / `SequentialAgent`), load Gemini model IDs from `Settings` (environment variables only), store prompts in versioned files under `backend/agents/prompts/`, and enforce strict Pydantic `output_schema` models.

---

## 1. Document Intelligence Agent (`DocumentIntelAgent`)
- **Purpose**: Classify each uploaded file (`fard`, `registry_deed`, `stamp_paper`, `sale_agreement`, `online_verification`), extract structured fields via Gemini Vision with per-field confidence and `source_region`, and immediately mask CNIC numbers (`*****-****123-4`).
- **Inputs**: `{case_id, document_id, storage_uri, mime_type, document_type_hint}` + image/PDF bytes loaded from GCS.
- **Tools**:
  - `mask_cnic_in_extraction(payload)` (`FunctionTool` / mandatory post-processor): Regex/pattern scrubber guaranteeing no 13-digit CNIC survives in `fields` or `raw_excerpt`.
  - `normalize_land_units_preview(area)` (`FunctionTool`): Parses *kanal*/*marla*/*sq_ft* cleanly without guessing `marla_basis`.
- **Output Schema**: `DocumentExtraction` (see `DATA_MODEL.md` & `.agents/skills/document-extraction-schema/SKILL.md`).
- **Prompt Outline (`doc_intel_v1.md`)**:
  - Read Urdu and English text accurately; return `null` instead of guessing illegible fields.
  - Assign honest `confidence` (`0.0–1.0`) and `source_region` (`page`, normalized `bbox`).
  - Never alter or compute derived currency/area figures beyond extracting explicit units.
- **Failure Modes**: Blurry image / non-property photo (`overall_confidence < 0.35` → `UNREADABLE`), model timeout (`retry_config`), JSON schema mismatch.
- **Testing**: Unit test CNIC masking regex on hyphenated/unhyphenated/Urdu-digit edge cases; mocked Vision response tests validating `DocumentExtraction` schema rejection of unmasked CNICs.

---

## 2. Orchestrator Agent (`OrchestratorAgent`)
- **Purpose**: Runs at the start of Stage 2 (after HITL confirmation) to inspect the confirmed document inventory, load the active `ProvincePack` (`punjab`), identify missing documents, and output an explicit `CasePlan` into `Session.state["case_plan"]` before the `SequentialAgent` pipeline runs.
- **Inputs**: `case_context`, `confirmed_extractions`, `province_id`.
- **Tools**:
  - `inspect_case_inventory(extractions, province_id)` (`FunctionTool`): Deterministically maps present document types to eligible check IDs (`FOR-001`..`FOR-008`) and required legal topics.
- **Output Schema**: `CasePlan` (`present_document_types`, `missing_document_types`, `applicable_check_ids`, `legal_topics_needed`, `warnings`).
- **Prompt Outline (`orchestrator_v1.md`)**:
  - Plan only from verified `confirmed_extractions`; do not fabricate missing documents.
  - Flag partial-bundle limitations clearly when fewer than 5 documents are provided.
- **Failure Modes**: Empty confirmed bundle (`INVALID_CASE_STATE`), unknown `province_id` (fail fast).
- **Testing**: Unit tests for `inspect_case_inventory` across 1-doc, 3-doc, and 5-doc bundles; mocked ADK runner test verifying `state["case_plan"]` population.

---

## 3. Forensics Agent (`ForensicsAgent`)
- **Purpose**: Cross-check confirmed documents for property fraud indicators by invoking deterministic Python rule tools first (`FOR-001`..`FOR-008`) and adding concise, evidence-linked explanations. Never performs LLM mental math.
- **Inputs**: `Session.state["case_plan"]`, `Session.state["confirmed_extractions"]`, active `ProvincePack`.
- **Tools (Deterministic `FunctionTool`s in `backend/tools/forensics_tools.py`)**:
  - `check_name_mismatch` (**`FOR-001`**): Normalized party & father/husband name + masked CNIC suffix comparison.
  - `check_parcel_ids` (**`FOR-002`**): *Khasra* / *Khewat* / *Khatooni* / *Mauza* exact & subset comparison.
  - `check_area_consistency` (**`FOR-003`**): *Kanal* / *Marla* / sq-ft conversion checking `225` vs `272.25` sq-ft bases (`1%` rounding tolerance).
  - `check_stamp_vs_declared` (**`FOR-004`**): Physical/e-stamp duty value vs. deed `stamp_duty_paid_pkr`, online verified value, and `ProvincePack` statutory duty rules.
  - `check_date_order` (**`FOR-005`**): Chronological consistency (stamp issue date ≤ execution date ≤ registration date; no future dates).
  - `check_ownership_chain` (**`FOR-006`**): Deed/agreement seller verified against `fard.recorded_owners` and `online_verification.recorded_owner_names`.
  - `check_duplicate_sale` (**`FOR-007`**): Failed/mismatched online verification, *fard* stay/encumbrance notes, or conflicting buyers/serials.
  - `check_under_declaration` (**`FOR-008`** — *New Extension*):
    - **Inputs**: `registry_deed.declared_consideration_pkr` (or `sale_agreement.total_price_pkr`), normalized area, property locality/tehsil, and `ProvincePack.valuation_tables`.
    - **Deterministic Logic**: Look up matching DC/valuation benchmark for the locality/unit; compute `estimated_dc_value = area_units * rate_pkr`. Flag if `declared_consideration_pkr < estimated_dc_value * (1 - tolerance)` (default tolerance `0.05`).
    - **Provenance**: Attach `source_url` and `verified: bool` from the matched `ValuationEntry`; if `verified == false` or locality entry is missing, emit `uses_unverified_rate: true` and cap initial severity at `MEDIUM` (never `CRITICAL` on unverified numbers).
    - **Required Evidence**: `document_id`, `declared_consideration_pkr`, matched `valuation_table` entry, computed benchmark value, and `verified` flag.
- **Output Schema**: `ForensicsOutput` (`findings: list[CandidateFinding]`, `skipped_checks`, `execution_notes`), saved to `state["forensics_findings"]`.
- **Prompt Outline (`forensics_v1.md`)**:
  - Call all applicable deterministic tools in `case_plan.applicable_check_ids`.
  - Never alter numeric deltas or invent findings lacking a tool output or explicit document-field citation.
- **Failure Modes**: Missing locality in DC valuation table (skip `FOR-008` with note), incomplete document pairs (skip cleanly).
- **Testing**: Exhaustive `pytest` unit tests for all 8 deterministic functions (`FOR-001`..`FOR-008`) including `verified: false` behavior on `FOR-008`.

---

## 4. Legal Knowledge Agent (`LegalKnowledgeAgent`)
- **Purpose**: Retrieve relevant Pakistani property-law provisions for the checks triggered by Forensics and the document types present, always citing exact statute names, sections, `source_url`, and `verified` status.
- **Inputs**: `Session.state["case_plan"]`, `Session.state["forensics_findings"]`.
- **Tools**:
  - `search_legal_corpus(topics, check_ids, province)` (`FunctionTool`): Deterministic keyword/tag + section lookup over `backend/knowledge/law/*.json|md` and `ProvincePack`.
- **Output Schema**: `LegalKnowledgeOutput` (`citations: list[LegalCitation]`, `unverified_references: list[str]`), saved to `state["legal_citations"]`.
- **Prompt Outline (`legal_knowledge_v1.md`)**:
  - Only quote or cite sections returned by `search_legal_corpus`.
  - Explicitly state informational context only; never issue legal advice or predict court outcomes.
- **Failure Modes**: Topic with no matching corpus entry (return empty citation + note `"No curated statutory summary matched"` rather than hallucinating a section).
- **Testing**: Deterministic unit tests for `search_legal_corpus` mapping `FOR-001..FOR-008` to exact statutory sections; contract test verifying zero uncited sections.

---

## 5. Skeptic Agent (`SkepticAgent`)
- **Purpose**: Adversarial quality gate that challenges every candidate finding from `ForensicsAgent` before it reaches the buyer—preventing OCR errors, transliteration variants, or unverified valuation benchmarks from causing false positives.
- **Inputs**: `Session.state["forensics_findings"]`, `Session.state["confirmed_extractions"]`, `Session.state["legal_citations"]`.
- **Tools**:
  - `score_evidence_quality(finding, extractions)` (`FunctionTool`): Deterministic helper computing base evidence quality from source field OCR confidences, number of corroborating documents, and whether any referenced rate is `verified: false`.
- **Output Schema**: `SkepticOutput` containing `reviewed_findings: list[ReviewedFinding]`. For **each** finding, Skeptic MUST output:
  - `verdict`: `"confirmed"` | `"downgraded"` | `"dismissed"`
  - `reason`: Specific justification referencing OCR confidence, corroboration, or ambiguity.
  - `evidence_quality_score`: Float `0.0–1.0`.
  - `final_severity`: Adjusted severity (`CRITICAL` | `HIGH` | `MEDIUM` | `LOW` | `DISMISSED`).
- **Prompt Outline (`skeptic_v1.md`)**:
  - Challenge weak evidence: Could a `FOR-001` flag be a phonetic Urdu-English transliteration? Could `FOR-003` stem from an unspecified `225` vs `272.25` *marla* basis? Is `FOR-008` based on an unverified rate?
  - Never dismiss a deterministic `CRITICAL` date violation (`FOR-005`) or disjoint *khasra* (`FOR-002`) when extraction confidence is high (`>= 0.85`) and user-confirmed.
- **Failure Modes**: Over-dismissing real fraud (caught by `/eval` recall threshold `>= 90%`) or rubber-stamping noise (caught by `/eval` FPR threshold `<= 10%`).
- **Testing**: Fixture-based tests pairing noisy-clean vs. planted-fraud `ForensicsOutput` inputs with mocked/eval assertions on `verdict`, `reason`, and `evidence_quality_score`.

---

## 6. Report Agent (`ReportAgent`)
- **Purpose**: Synthesize `skeptic_review` and `legal_citations` into a user-friendly risk report (JSON + PDF), bilingual Urdu and English plain-language summaries, an actionable authority verification checklist, unverified-rate disclosures, and the mandatory non-legal-advice disclaimer.
- **Inputs**: `Session.state["case_context"]`, `Session.state["skeptic_review"]`, `Session.state["legal_citations"]`, `Session.state["forensics_findings"].skipped_checks`.
- **Tools**:
  - `render_report_pdf(report_payload)` (`FunctionTool`): Deterministic PDF builder (`WeasyPrint` or `ReportLab` with embedded Noto Nastaliq/Naskh Urdu font) saving to Cloud Storage and returning `pdf_storage_uri`.
- **Output Schema**: `FinalReport` (`disclaimer`, `overall_risk_level`, `executive_summary_en`, `executive_summary_ur`, `findings_section`, `verification_checklist`, `unverified_notices`, `pdf_storage_uri`).
- **Prompt Outline (`report_v1.md`)**:
  - Write calm, clear English and natural plain-language Urdu (`ur`) understandable by a non-lawyer.
  - Every finding listed must retain its evidence citations, confidence score, and Skeptic status.
  - Surface every `verified: false` notice prominently and include the exact mandatory disclaimer.
- **Failure Modes**: Urdu font rendering fallback in PDF, empty findings (`CLEAR` report must still include checklist of manual official steps at PLRA/ARC and e-Stamp).
- **Testing**: PDF generation test verifying non-empty valid PDF bytes, mandatory disclaimer string presence, Urdu UTF-8 text inclusion, and zero unmasked CNICs.

