---
trigger: always_on
---

# Git Workflow Standards

Follow these rules for all repository changes:

1. **Conventional Commits**: Format commit messages as `<type>: <short imperative summary>` using standard types: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`, `ci`.
2. **Small, Focused Commits**: Keep each commit scoped to one logical change (one feature slice, one bug fix, or one doc/infra update). Do not mix unrelated edits.
3. **Never Commit Secrets**: Never stage or commit `.env`, `.env.*` (except `.env.example`), service-account JSONs, private keys, or `.venv/`. Always verify `git status` and `git diff --cached` before committing.
4. **Run Tests Before Every Commit**: Run the relevant test suite (`backend/.venv/bin/pytest` for backend/eval changes; `flutter test` for app changes) and confirm all tests pass before creating a commit.
5. **Update Docs & ADRs**: Keep `.env.example` up to date when adding config variables, and record non-obvious architectural or design decisions in `docs/DECISIONS.md`.

