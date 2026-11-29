---
name: plan
description: >-
  Slash-command workflow (/plan) to write a short feature specification and test
  plan and wait for user approval before writing any feature code.
---

# `/plan` — Feature Spec & Test Plan Gate

Before implementing any new feature, agent, tool, endpoint, or UI screen:

1. **Clarify Scope**: Check `AGENTS.md`, `docs/ARCHITECTURE.md`, and relevant `.agents/skills/` (e.g., `adk-agent-builder`, `forensics-rules`, `document-extraction-schema`). If any requirement or edge case is ambiguous, ask the user before planning assumptions.
2. **Draft Concise Spec & Test Plan**:
   - **Goal & User Impact**: 2–3 sentences describing the slice.
   - **Files to Create/Modify**: Exact paths and responsibilities.
   - **Data & Privacy Impact**: Pydantic schemas, CNIC masking, env vars (no hardcoded model IDs).
   - **Test Plan**: Exact unit/integration tests (`pytest` / `flutter test`) and pass criteria.
   - **ADRs**: Note any non-obvious decision to record in `docs/DECISIONS.md`.
3. **Wait for Approval**: Present the plan and **WAIT** for explicit user approval before editing code.

