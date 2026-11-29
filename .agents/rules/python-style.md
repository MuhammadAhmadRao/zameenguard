---
trigger: always_on
---

# Python Coding Standards

Apply these rules to all Python code under `backend/` and `eval/`:

1. **Type Hints Everywhere**: Annotate all function parameters, return types, and class attributes (`from __future__ import annotations` where helpful). Avoid `Any` unless strictly required at dynamic boundaries.
2. **Small, Single-Purpose Functions**: Keep functions focused with shallow nesting and early returns. Extract shared logic into helpers rather than duplicating code across agents or tools.
3. **Pydantic Models for All Schemas**: Define strict `pydantic` v2 `BaseModel` classes for all agent inputs/outputs, tool inputs/outputs, document extraction payloads, findings, and FastAPI request/response bodies.
4. **No Bare `except:`**: Never use bare `except:` or silently swallow errors (`except Exception: pass`). Catch specific exceptions, log context safely (no PII), and raise or return structured error states.
5. **Standard `logging` Module Only**: Use `logging.getLogger(__name__)` for all runtime logging—never `print()`. Configure log levels via `Settings.log_level` from environment configuration.
6. **Deterministic Tools Over LLM Math**: All unit conversions, date comparisons, stamp duty calculations, and ID/name comparisons must run in deterministic Python tool functions with unit tests, never via LLM mental math.

