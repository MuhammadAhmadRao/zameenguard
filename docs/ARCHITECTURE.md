# ZameenGuard — System Architecture

> **Disclaimer**: ZameenGuard is an automated property due-diligence assistant for Pakistan. **It is NOT legal advice.** All generated reports and summaries must surface this disclaimer prominently.

## 1. High-Level System Overview

ZameenGuard consists of a Flutter client (`app/`), a FastAPI + Google ADK backend deployed on Google Cloud Run (`backend/`), managed GCP persistence and auth services, and a synthetic evaluation suite (`eval/`).

- **Frontend (`app/`)**: Flutter application (web-first, mobile-capable) authenticated via **Firebase Auth**. Uploads document images/PDFs, lets the buyer choose English or Urdu explanations, and renders findings, evidence links, confidence badges, and the verification checklist.
- **API Layer (`backend/api/`)**: FastAPI service hosted on **Google Cloud Run**. Manages case creation, document upload coordination, session orchestration, and report retrieval.
- **Persistence & Storage**:
  - **Cloud Storage**: Stores uploaded property documents (synthetic/user-uploaded photos, PDFs, screenshots) and generated PDF risk reports.
  - **Firestore**: Stores case metadata, structured extractions, cross-document findings, Skeptic adjustments, and an immutable audit trail.
- **Multi-Agent Pipeline (`backend/agents/` & `backend/tools/`)**: Built with **Google ADK (Python)** calling Gemini models via Gemini API or Vertex AI. Model IDs are strictly loaded from environment configuration — never hardcoded.

---

## 2. Multi-Agent Flow

```mermaid
flowchart TD
    User["Buyer via Flutter Client (Firebase Auth)"] --> API["FastAPI API (Cloud Run)"]
    API --> Storage["Cloud Storage (Documents and Reports)"]
    API --> Orch["1. Orchestrator Agent (ADK Session & Routing)"]

    Orch --> DocInt["2. Document Intelligence Agent (Gemini Vision + CNIC Masking)"]
    DocInt -->|"Strict JSON + Per-Field Confidence"| StoreDB["Firestore (Cases, Extractions, Audit Trail)"]

    Orch --> Forensics["3. Forensics Agent (Deterministic Tools + LLM Reasoning)"]
    ForensicsTools["Deterministic Python Tools (Area, Stamp Duty, Dates, IDs)"] <--> Forensics
    StoreDB --> Forensics

    Orch --> Legal["4. Legal Knowledge Agent (Curated Pakistani Law RAG)"]
    LawKB["Curated Public Law Summaries (Cited Sections)"] --> Legal

    Forensics -->|"Candidate Red Flags + Evidence"| Skeptic["5. Skeptic Agent (Challenge & Downgrade Gate)"]
    Legal -->|"Cited Legal Context"| Skeptic

    Skeptic -->|"Verified Findings + Confidence"| Report["6. Report Agent (PDF, Urdu/English Summary, Checklist)"]
    Report -->|"Report + Non-Legal-Advice Disclaimer"| StoreDB
    Report --> API
    API --> User
```

*(Stretch goal: **Voice Q&A** connected via the Gemini Live API to explain report findings interactively in Urdu or English.)*

---

## 3. Agent & Tool Contracts

| Component | Responsibility | Key Constraints |
| :--- | :--- | :--- |
| **1. Orchestrator** | Plans the due-diligence case, routes uploaded documents (*fard*, registry deed, stamp paper, sale agreement, online verification screenshot), manages ADK session state. | Enforces step ordering and audit logging. |
| **2. Document Intelligence** | Extracts fields into strict JSON schemas with per-field confidence scores (`0.0–1.0`). | **Masks CNIC numbers** immediately upon extraction; full CNICs are never logged or stored in plaintext. |
| **3. Forensics** | Cross-checks documents using **deterministic Python tools** (`backend/tools/`) plus LLM reasoning for fuzzy explanations. | Tool-backed checks: name/spelling mismatch, *khasra*/*khewat* mismatch, *kanal*/*marla*/sq-ft conversion, stamp duty vs. declared value, date logic, ownership chain gaps, duplicate-sale indicators. |
| **4. Legal Knowledge** | Retrieves relevant provisions from a small curated corpus of public Pakistani property-law summaries. | **Always cites** the specific act/section used. Does not provide legal advice. |
| **5. Skeptic** | Adversarial reviewer that challenges every candidate red flag (OCR ambiguity, weak/single-source evidence, low extraction confidence). | Downgrades or marks low-confidence flags so false positives are minimized. |
| **6. Report** | Produces the structured risk report (PDF), Urdu/English summary, and authority verification checklist. | Every finding MUST include **evidence** (document + field) and **confidence level**, plus the **non-legal-advice disclaimer**. |

---

## 4. Security, Privacy & Evaluation Boundaries
- **Synthetic Data Only**: Development and `/eval` use synthetic documents exclusively. Real people's documents must never be committed or used in tests.
- **CNIC Redaction**: Masking happens before logging or Firestore persistence (e.g., `*****-*******-1`).
- **Configuration Hygiene**: All credentials, GCP project IDs, and Gemini model IDs are injected via environment variables (see `.env.example`).
- **Evaluation (`/eval`)**: Measures **fraud detection rate** and **false-positive rate** across synthetic cases with planted fraud scenarios.

