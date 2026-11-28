# ZameenGuard — Project Constitution (`AGENTS.md`)

> **Disclaimer**: ZameenGuard is an automated property due-diligence assistant for Pakistan. **It is NOT legal advice** and does not replace verification by a qualified property lawyer, patwari, or sub-registrar. Every user-facing output and report MUST prominently display this disclaimer.

## 1. Product Overview
**ZameenGuard** is a multi-agent property due-diligence assistant built for **Google DevFest Pakistan 2026 Buildathon** (theme: *"Agents of Change"*).

A prospective property buyer uploads photos or PDFs of Pakistani property documents:
- *Fard* (record of rights)
- Registry deed (*Bai Nama* / sale deed)
- Stamp paper
- Sale agreement (*Iqrar Nama*)
- Screenshot of the official online verification record (e.g., PLRA / Arazi record)

The agent team extracts structured fields, cross-checks documents against each other for fraud indicators, explains findings in **Urdu or English**, and produces:
1. A structured **risk report** (PDF + UI view) with evidence and confidence per finding
2. A plain-language **Urdu / English summary**
3. An actionable **verification checklist** specifying what to verify with the relevant authority

---

## 2. Agent Team (Google ADK, Python)
1. **Orchestrator**: Plans the case, routes uploaded documents, manages the session, and coordinates pipeline stages.
2. **Document Intelligence Agent**: Uses a Gemini vision model to extract document fields into strict JSON schemas with per-field confidence scores. **Masks CNIC numbers** (never store/log unmasked full CNICs).
3. **Forensics Agent**: Combines **deterministic rule checks** (Python code tools — never LLM arithmetic/guesses) with LLM reasoning. Checks include:
   - Name / spelling mismatches across documents
   - *Khasra* / *Khewat* / *Khatooni* number mismatches
   - *Kanal* / *Marla* / sq-ft area conversions
   - Stamp duty value vs. declared transaction value
   - Date logic (e.g., sale deed before stamp issuance, chronological inconsistencies)
   - Chain-of-ownership gaps
   - Duplicate-sale indicators
4. **Legal Knowledge Agent**: Performs RAG over a small, curated set of public Pakistani property-law summaries, always citing the exact section/source used.
5. **Skeptic Agent**: Challenges every flagged red flag (e.g., could this be an OCR error? is the evidence weak?) and downgrades or annotates low-confidence findings.
6. **Report Agent**: Builds the final risk report (PDF), an Urdu/English summary, and the authority verification checklist with the mandatory non-legal-advice disclaimer.

*Stretch goal*: Voice Q&A via the **Gemini Live API**.

---

## 3. Fixed Tech Stack (Do Not Change Without Asking)
- **Backend**: Python 3.11+, Google ADK (`google-adk`), FastAPI, deployed on **Google Cloud Run**
- **Models**: Gemini via the Gemini API / Vertex AI. **Do NOT hardcode model IDs** in source code; load them from config/environment variables and verify current model IDs from official Google documentation before using them.
- **Data & Auth**:
  - **Firestore** (cases, extractions, findings, audit trail)
  - **Cloud Storage** (uploaded documents)
  - **Firebase Auth** (user authentication)
- **Frontend**: **Flutter** (web first, mobile-capable)
- **Evaluation**: A harness under `/eval` that runs synthetic cases with planted fraud and reports **detection rate** and **false-positive rate**

---

## 4. Monorepo Folder Map
```text
zameenguard/
├── AGENTS.md                 # Project constitution & working agreements
├── README.md                 # Repo overview & quickstart
├── .gitignore                # Git ignore rules
├── .env.example              # Environment variable template (never commit .env)
├── .agents/
│   ├── rules/                # Workspace agent rules
│   ├── skills/               # Workspace agent skills
│   └── workflows/            # Workspace agent workflows
├── docs/
│   ├── ARCHITECTURE.md       # System & multi-agent architecture
│   └── DECISIONS.md          # Architecture Decision Records (ADRs)
├── backend/
│   ├── requirements.txt      # Pinned Python dependencies
│   ├── agents/               # Google ADK agent definitions
│   ├── tools/                # Deterministic forensics & helper tools
│   ├── api/                  # FastAPI application & config
│   └── tests/                # Unit and integration tests
├── app/                      # Flutter application (web-first, mobile-capable)
├── eval/
│   ├── cases/                # Synthetic test cases with planted fraud
│   └── harness/              # Evaluation runner (detection & false-positive rates)
└── infra/                    # Deployment & Cloud Run scripts
```

---

## 5. Working Agreements
1. **Plan before code; small, focused commits with clear messages.**
2. **Every agent/tool gets tests; run them before declaring done.**
3. **Never commit secrets; all config via env vars; keep `.env.example` current.**
4. **Synthetic data ONLY. Never use real people's documents. Never log full CNIC numbers.**
5. **Every user-facing finding must show evidence (which document, which field) and a confidence level.**
6. **Record each non-obvious decision in `docs/DECISIONS.md`.**
7. **If something is ambiguous, ask the user; do not guess.**

