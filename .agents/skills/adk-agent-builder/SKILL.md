---
name: adk-agent-builder
description: >-
  Guide for building, structuring, and testing ZameenGuard agents and tools with
  Google ADK in Python. Use whenever creating or modifying agents under
  backend/agents/, deterministic tools under backend/tools/, agent schemas,
  prompts, or agent tests.
---

# ADK Agent Builder

Follow this guide whenever implementing or modifying any Google ADK agent or deterministic tool in ZameenGuard.

## 1. Mandatory Pre-Check: Read Official ADK Docs First
Before writing any agent, runner, session, or tool code:
- **Do NOT rely on memory** for `google-adk` APIs (`LlmAgent`, `SequentialAgent`, `ParallelAgent`, `Runner`, `InMemorySessionService`, `output_schema`, `FunctionTool`, etc.).
- Verify exact signatures against the pinned `google-adk` version in `backend/requirements.txt` and official Google ADK documentation (`https://google.github.io/adk-docs/` or inspecting the installed `google.adk` package in `backend/.venv`).
- Verify current Gemini model IDs from official Google documentation before placing them in `.env`—**never hardcode model IDs** in Python source; load them from `backend/api/config.py` (`Settings`).

## 2. Repository Layout for Agents & Tools
```text
backend/
├── agents/
│   ├── __init__.py
│   ├── prompts/                 # Versioned prompt files (e.g., doc_intel_v1.md)
│   ├── orchestrator.py          # Orchestrator & pipeline wiring
│   ├── document_intel.py        # Document Intelligence agent
│   ├── forensics.py             # Forensics agent (uses deterministic tools)
│   ├── legal_knowledge.py       # Legal Knowledge RAG agent
│   ├── skeptic.py               # Skeptic verification gate agent
│   └── report.py                # Report & checklist generator agent
├── tools/
│   ├── __init__.py
│   ├── schemas.py               # Shared Pydantic I/O models
│   ├── forensics_tools.py       # Deterministic Python rule checks
│   └── cnic_masking.py          # CNIC redaction helpers
└── tests/
    ├── test_tools_*.py          # Unit tests for deterministic tools
    └── test_agents_*.py         # Agent schema/prompt/mocked runner tests
```

## 3. Defining Deterministic Tools
1. Implement business logic, arithmetic, unit conversions, date checks, and string normalization as pure Python functions in `backend/tools/`.
2. Every tool function MUST have:
   - Full Python type hints on all parameters and return types.
   - A concise docstring explaining parameters, return schema, and side-effect-free behavior (ADK exposes this docstring to the LLM).
   - Pydantic v2 `BaseModel` return or strict JSON-serializable `dict` backed by a Pydantic schema.
3. Never call external LLMs inside deterministic Forensics tools, and never log unmasked CNICs or PII.

## 4. Structured Outputs via Pydantic
- Define strict Pydantic `BaseModel` classes for every agent's input and output contract (e.g., `DocumentExtraction`, `ForensicsFinding`, `SkepticReview`, `RiskReport`).
- Attach `output_schema=<PydanticModel>` where the ADK agent produces structured JSON so schema violations fail fast at the boundary.
- Every finding schema MUST include: `check_id`, `severity`, `confidence` (`0.0–1.0`), `evidence` (list of `{document_id, field, observed, expected}`), and `explanation`.

## 5. Versioned Prompt Files
- Store system instructions in versioned markdown files under `backend/agents/prompts/`, e.g. `forensics_v1.md`, `skeptic_v1.md`.
- Load prompts via a small helper (e.g., `load_prompt("forensics_v1.md")`) rather than embedding multi-paragraph prompt strings inside Python modules.
- Record prompt version bumps that change extraction/scoring behavior in `docs/DECISIONS.md` and verify against `/eval`.

## 6. Testing Agents and Tools
1. **Deterministic tools**: Test every normal case, edge case, and failure mode directly with `pytest` (no network or LLM calls needed).
2. **Agent contracts**: Validate prompt loading, Pydantic schema round-trips, CNIC masking invariants, and ADK agent instantiation (`pytest` without live API keys via mocked/stubbed runners where appropriate).
3. Run `backend/.venv/bin/pytest` and confirm all tests pass before committing.

