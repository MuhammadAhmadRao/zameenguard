# ZameenGuard — Product Specification (`SPEC.md`)

> **Mandatory Disclaimer**: ZameenGuard is an automated property due-diligence assistant for Pakistan. **It is NOT legal advice** and does not replace verification by a qualified property lawyer, patwari, Arazi Record Center, or sub-registrar.

---

## 1. Problem Statement & Product Goal
Real-estate buyers in Pakistan routinely face forged *fards*, mismatched *khasra*/*khewat* numbers, backdated stamp papers, under-declared sale values, and duplicate sales. Buyers—especially overseas Pakistanis and first-time buyers—often cannot cross-check Urdu/English revenue and registration documents before paying token money (*bayana*).

ZameenGuard uses a multi-agent Google ADK pipeline to extract structured data from up to five property documents (*fard*, registry deed / *bai nama*, stamp paper, sale agreement / *iqrar nama*, and online PLRA/e-Stamp verification screenshot), let the buyer review extracted fields, run deterministic + agentic cross-document fraud checks, challenge weak flags via a Skeptic agent, and produce a cited Urdu/English risk report and authority verification checklist.

---

## 2. Target Personas & User Journeys

### Persona 1: Bilal — Local First-Time Buyer (Lahore, Punjab)
- **Profile**: 32-year-old software engineer buying a 5-marla residential plot in Lahore. Reads English fluently and conversational Urdu; unfamiliar with *jamabandi*/*khewat* terminology.
- **Journey**:
  1. Signs in on Flutter web, creates a case (`Punjab`), and uploads photos/PDFs of the seller's *fard*, *iqrar nama*, e-stamp paper, and PLRA verification screenshot.
  2. Reviews extracted fields on the **Extraction Review** screen, fixes one OCR digit in the *khasra* number, and clicks **Confirm & Analyze**.
  3. Watches the **Live Agent Activity Timeline** as Forensics catches an area mismatch (`225` vs `272.25` sq-ft ambiguity downgraded by Skeptic) and a critical date-order violation (agreement predates e-stamp issuance).
  4. Downloads the PDF risk report and takes the generated **PLRA / e-Stamp verification checklist** to the Arazi Record Center before paying *bayana*.

### Persona 2: Ayesha — Overseas Pakistani Buying Remotely (UK / UAE)
- **Profile**: 41-year-old physician purchasing a house in Rawalpindi through a relative. Needs fast, high-trust evidence she can share with a Pakistani property lawyer before wiring funds.
- **Journey**:
  1. Uploads WhatsApp-forwarded scans (mild skew, low resolution) of a *registry deed*, *fard*, and *e-stamp* screenshot.
  2. Document Intelligence flags low confidence on the seller's father's name; Ayesha checks the highlighted source snippet or requests a clearer photo from her relative.
  3. After confirming fields, reviews the **Findings Dashboard** showing exact document-field evidence, confidence scores, and cited sections of the *Registration Act 1908* and *Stamp Act 1899*.
  4. Exports the English PDF report with evidence citations to email to her lawyer, then deletes the case afterward (`Delete Case`) for privacy.

### Persona 3: Haji Tariq & Family — Low-Literacy Buyer / Elder Co-Owner (Multan)
- **Profile**: 60-year-old retired shopkeeper reviewing documents with his daughter. Prefers large text and plain-language Urdu explanations (with optional spoken Urdu Q&A in stretch scope).
- **Journey**:
  1. Daughter uploads documents from mobile/web and toggles the UI to **Urdu (RTL)**.
  2. Sees a clear, plain-Urdu risk summary with large typography, severity badges, and specific questions to ask at the local Arazi Record Center / Sub-Registrar office.
  3. *(Stretch)* Uses the **Voice Q&A** button (Gemini Live API) to ask in spoken Urdu: *"Iss report mein stamp paper ka kya masla hai?"* and hears a plain-Urdu explanation grounded in the report.

---

## 3. MVP Scope vs. Stretch Scope

### MVP Scope (Must Ship & Demo End-to-End in ≤ 5 Minutes)
- **Auth & Case Lifecycle**: Firebase Auth sign-in, create case (`Punjab` province pack), upload 1–5 documents (`JPEG/PNG/WEBP/PDF`, ≤ 10 MB each), hard delete case (`DELETE /cases/{case_id}`).
- **Stage 1 Extraction + HITL Review**: Gemini Vision extraction into strict JSON with per-field confidence, immediate CNIC masking (`*****-****123-4`), and user editable review screen before analysis.
- **Stage 2 Multi-Agent Pipeline**:
  - **Orchestrator** planning & stage routing.
  - **Forensics** deterministic Python tools (`FOR-001`..`FOR-008`) + LLM reasoning.
  - **Legal Knowledge** curated local corpus search with exact act/section citations.
  - **Skeptic** adversarial verification (`confirmed` / `downgraded` / `dismissed` + evidence quality score).
  - **Report** structured JSON + downloadable PDF + Urdu/English plain summary + authority verification checklist + mandatory disclaimer.
- **Live Streaming UI**: SSE progress timeline showing real-time agent/tool steps in Flutter Web.
- **Evaluation Harness (`/eval`)**: Automated runner over synthetic clean and single-planted-fraud cases reporting detection rate and false-positive rate.

### Explicitly Deferred / Stretch Scope (Cut First If Time Runs Short)
1. **Voice Q&A via Gemini Live API** (stretch goal after core pipeline + UI + eval are rock solid).
2. **ICT (Islamabad) Province Pack** (architecture supports swappable packs; Punjab ships first).
3. **Mobile native builds (APK/IPA)** — Flutter web-first is the primary judging surface; mobile-responsive web covers handheld demoing.
4. **Live scraping of PLRA / e-Stamp government portals** — explicitly out of scope; buyers upload screenshots of official verification portals.

---

## 4. Success Metrics & 5-Minute Judge Demo Criteria

| Metric | Target | Measurement |
| :--- | :--- | :--- |
| **Eval Fraud Detection Rate (Recall)** | **≥ 90%** across `FOR-001..FOR-008` | Automated `/eval` harness on synthetic single-fraud cases |
| **Eval False-Positive Rate (FPR)** | **≤ 10%** on clean/noisy cases | Automated `/eval` harness on clean cases with transliteration/scan noise |
| **Upload-to-Extraction Latency** | **≤ 20 seconds** for 5 synthetic documents | Timed end-to-end API benchmark on Cloud Run |
| **Confirm-to-Report Latency** | **≤ 35 seconds** (total active wait ≤ 60s) | Timed SSE stream from `/analyze` to `report_ready` |
| **CNIC Privacy Compliance** | **0** unmasked 13-digit CNICs in logs/DB/UI | Unit tests + log/Firestore audit |

### What a Judge Sees in the 5-Minute Live Demo
1. **0:00–0:45**: Problem framing & disclaimer; create a new Punjab case and upload 5 synthetic property documents.
2. **0:45–1:45**: Extraction completes with masked CNICs (`*****-****123-4`) and per-field confidence; user corrects one low-confidence OCR field on the HITL review screen.
3. **1:45–3:00**: Live Agent Timeline streams Forensics tool calls (`FOR-003`, `FOR-005`, `FOR-008`), Legal Knowledge section citations, and Skeptic downgrading a noisy transliteration flag while confirming a critical backdated e-stamp defect.
4. **3:00–4:15**: Findings Dashboard + toggle to **Urdu (RTL)** + PDF Risk Report download + verification checklist (showing `verified: true/false` transparency on valuation/duty references).
5. **4:15–5:00**: Show `/eval` benchmark summary (detection rate & false-positive rate) and demonstrate `Delete Case` purging storage & Firestore.

---

## 5. Legal, Safety & Ethics Guardrails
- **Not Legal Advice**: Every screen displaying extractions/findings, every API report response, and the generated PDF header/footer prominently state that ZameenGuard is an informational due-diligence aid, **not legal advice**.
- **Privacy & Data Minimization**: Full 13-digit CNICs are masked (`*****-****123-4`) immediately upon extraction before Firestore persistence or logging. Development and evaluation use 100% synthetic data only.
- **User-Controlled Deletion**: `DELETE /cases/{case_id}` permanently deletes the case document, extractions, findings, reports, audit events in Firestore, and all uploaded/generated files in Cloud Storage.
- **Honest Uncertainty Communication**:
  - Low-confidence OCR fields (`< 0.75`) are visually highlighted for user confirmation.
  - Weak or ambiguous flags downgraded by the Skeptic remain inspectable with explicit rationale rather than hidden or overstated.
  - Any stamp duty or DC valuation reference with `verified: false` displays an explicit *"Reference value unverified — confirm current schedule with e-Stamp / Sub-Registrar"* badge.

