# ZameenGuard — UX & Design Specification (`UX_SPEC.md`)

> **Mandatory Disclaimer Banner**: Every screen displaying case data, extractions, findings, or reports MUST render a persistent banner: *"ZameenGuard is an automated property due-diligence assistant. It is NOT legal advice. Always verify records with PLRA / Arazi Record Center, Sub-Registrar, or a qualified property lawyer."*

---

## 1. Visual & Brand Direction
- **Tone**: Calm, transparent, trustworthy civic-legal assistant—never alarmist or cluttered.
- **Color Palette**:
  - Primary Brand: **Deep Civic Emerald** (`#0F5132`) — trust, verification, land-record clarity.
  - Primary Ink / Headers: **Slate Navy** (`#0F172A`), Secondary Text: `#475569`.
  - Background Canvas: **Warm Off-White** (`#F8FAFC`), Card Surface: `#FFFFFF` with `#E2E8F0` 1px borders.
  - Semantic Severity Pills:
    - `CRITICAL`: `#B91C1C` (bg `#FEE2E2`)
    - `HIGH`: `#C2410C` (bg `#FFEDD5`)
    - `MEDIUM` / `Unverified Rate`: `#B45309` (bg `#FEF3C7`)
    - `LOW` / `Downgraded`: `#0369A1` (bg `#E0F2FE`)
    - `CLEAR` / `Confirmed Clean`: `#15803D` (bg `#DCFCE7`)
- **Typography**:
  - **English**: `Plus Jakarta Sans` (headings) + `Inter` (body/tables, minimum `16px` body size).
  - **Urdu**: `Noto Naskh Arabic` / `Noto Nastaliq Urdu` (bundled/Google Fonts) with generous line-height (`1.8`) for crisp readability on web and mobile.

---

## 2. Screen Flow & States

```text
Landing / Sign-In ──▶ Cases Dashboard ──▶ New Case & Upload
                                                │
                                        [Extract Docs]
                                                ▼
Case Deleted ◀── [Delete Case] ── Findings & Report ◀── Live Agent Timeline ◀── HITL Extraction Review
```

### Screen 1: Landing & Firebase Sign-In
- **Content**: Value proposition, 3-step visual summary (*Upload → Review → Verify*), mandatory non-legal-advice card, and Google / Email Sign-In via Firebase Auth.
- **States**: Loading spinner during auth; inline error banner if auth fails.

### Screen 2: Cases Dashboard (Empty / Populated)
- **Content**: List of user's cases with status chip (`REVIEW_REQUIRED`, `ANALYZING`, `COMPLETED`), risk badge, **New Case** CTA, and quick **Urdu / English** language toggle in top app bar.
- **Empty State**: Clean card inviting user to start their first due-diligence check with synthetic sample guide.
- **Error State**: Retry button if `GET /cases` fails.

### Screen 3: New Case & Document Upload
- **Content**: Case title input, Jurisdiction selector (`Punjab` active; `ICT` marked *Coming Soon*), Preferred Language (`English` / `اردو`), and up to 5–10 upload slots (*Fard*, *Registry Deed*, *Stamp Paper*, *Sale Agreement*, *Online Verification Screenshot*).
- **Upload Controls**: File picker (`JPEG`, `PNG`, `WEBP`, `PDF`, max `10 MB`) + Camera capture option on mobile/responsive web.
- **States**: Per-file upload progress bar; clear validation error (`"File exceeds 10 MB"` or `"Unsupported format"`).

### Screen 4: Extraction Review & Correction (Human-in-the-Loop)
- **Content**: Split desktop layout (document preview on left, extracted fields form on right; stacked on mobile).
- **Confidence & Privacy Cues**:
  - Masked CNICs displayed read-only as `*****-****123-4` (with helper note explaining CNICs are masked for privacy).
  - Fields with `confidence < 0.75` highlighted in soft amber (`#FEF3C7`) with *"Please verify"* chip.
  - `UNREADABLE` documents flagged with a direct **Re-upload** button.
- **Primary CTA**: **Confirm & Run Analysis** (`POST /cases/{case_id}/analyze`).

### Screen 5: Live Agent Activity Timeline (SSE)
- **Content**: Vertical stepper fed in real time by `GET /cases/{case_id}/events`:
  1. `OrchestratorAgent` — Case inventory & check plan
  2. `ForensicsAgent` — Individual tool calls (`FOR-001`..`FOR-008`)
  3. `LegalKnowledgeAgent` — Statutory sections retrieved
  4. `SkepticAgent` — Challenges, downgrades, or confirmations
  5. `ReportAgent` — Risk summary & PDF built
- **Error / Reconnect State**: Auto-reconnects with `Last-Event-ID`; shows manual **Retry Analysis** if `pipeline_failed` arrives.

### Screen 6: Findings Dashboard & Report View
- **Content**:
  - Top **Overall Risk Card** + Urdu/English executive summary + Language Toggle (`English` ↔ `اردو`).
  - **Findings List**: Filterable by severity; each card shows:
    - Severity pill + Skeptic Verdict badge (`Confirmed`, `Downgraded`, `Dismissed`) + Evidence Quality & Confidence score.
    - **Evidence Table**: Exact `document_id`, `field`, `observed` vs. `expected`.
    - **Legal Reference**: Act + Section + link (`source_url`).
    - **Unverified Warning**: Amber badge whenever `uses_unverified_rate == true` (*"Reference rate unverified — confirm with e-Stamp / Sub-Registrar"*).
  - **Verification Checklist**: Actionable checkboxes grouped by authority (PLRA / Arazi Record Center, Punjab e-Stamp, Sub-Registrar).
  - **Actions**: **Download PDF Report**, **Delete Case** (with destructive confirmation modal explaining permanent Firestore + Cloud Storage removal), and *(Stretch)* **Ask via Voice (Urdu/English)**.

---

## 3. Accessibility & Localization Guidelines
- **RTL Support**: Toggling to `اردو` sets Flutter `Directionality(textDirection: TextDirection.rtl)`, switches all navigation labels, summaries, severity labels, and checklists to plain, everyday Urdu (avoiding dense Persianized legal jargon where plain Urdu works better).
- **Readable Sizing**: Minimum `16sp` body font (`18sp` for Urdu Nastaliq/Naskh), `48x48dp` minimum touch targets, and non-color-only severity indicators (icon + text label + color).

