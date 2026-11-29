---
name: review
description: >-
  Slash-command workflow (/review) to review recent git changes against
  AGENTS.md and workspace rules, listing issues by severity.
---

# `/review` — Constitution & Rules Review

Review the latest uncommitted changes (or the most recent commit if the working tree is clean) against `AGENTS.md` and `.agents/rules/*.md`:

1. **Inspect Changes**: Run `git status` and `git diff` (or `git show HEAD` if clean) to inspect all modified files.
2. **Audit Against Checklist**:
   - **Constitution (`AGENTS.md`)**: Non-legal-advice disclaimer preserved? No hardcoded Gemini model IDs? Evidence + confidence included on every finding? Non-obvious decisions recorded in `docs/DECISIONS.md`?
   - **Python (`python-style.md`)**: Type hints, small functions, Pydantic I/O models, no bare `except:`, standard `logging` only?
   - **Flutter (`flutter-style.md`)**: Feature-first structure, sound null safety, simple state management, no business logic in widgets?
   - **Security & Privacy (`security-privacy.md`)**: Synthetic data only, CNIC masked (max 4 trailing digits), zero PII in logs, no secrets, upload type/size checks?
   - **Git & Tests (`git-workflow.md`)**: `.env` excluded, `.env.example` current, tests added and passing?
3. **Report by Severity**: Group findings strictly as `CRITICAL`, `HIGH`, `MEDIUM`, and `LOW`, citing exact `file:line` and concrete fixes. If no issues exist, state that explicitly along with what was verified.

