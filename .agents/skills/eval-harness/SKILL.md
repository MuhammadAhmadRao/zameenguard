---
name: eval-harness
description: >-
  Guidelines for generating synthetic property due-diligence test cases,
  defining ground-truth fraud labels, and computing per-check detection rate
  and false-positive rate in /eval. Use when creating eval cases or running the
  evaluation harness.
---

# Evaluation Harness (`eval/`)

Use this skill when authoring synthetic test cases under `eval/cases/` or modifying/running the runner under `eval/harness/`.

## 1. Synthetic Case Generation Rules
- **Synthetic Data Only**: Every case MUST be 100% synthetic (fictional names, fictional *mauza*/*khasra* IDs, masked CNICs like `*****-****123-4` or clearly synthetic dummy ranges like `00000-0000001-1` masked before storage). Never use real documents or real people's records.
- **Two Case Categories**:
  1. **Clean cases** (`expected_fraud: false`): All 5 (or subset) documents are internally consistent, with realistic noise (minor transliteration differences like `Muhammad` vs `Mohammed`, whitespace differences) to test that the Skeptic/normalizer avoids false positives.
  2. **Single-planted-fraud cases** (`expected_fraud: true`): Start from a clean baseline case and inject **exactly one** planted fraud defect corresponding to one check ID (`FOR-001` through `FOR-007`) so per-check detection rates are unambiguous.

## 2. Case Folder & Ground-Truth Label Format
```text
eval/cases/
├── case_clean_001/
│   ├── documents/               # Synthetic JSON extractions or synthetic images/PDFs
│   └── label.json               # Ground truth
└── case_for005_001/
    ├── documents/
    └── label.json
```

### `label.json` Schema
```json
{
  "case_id": "case_for005_001",
  "expected_fraud": true,
  "planted_check_id": "FOR-005",
  "expected_severity": "CRITICAL",
  "expected_evidence_fields": ["registry_deed.execution_date", "stamp_paper.issue_date"],
  "description": "Registry deed execution_date predates stamp_paper.issue_date by 14 days."
}
```
For clean cases, set `"expected_fraud": false`, `"planted_check_id": null`, `"expected_severity": null`, and `"expected_evidence_fields": []`.

## 3. Metrics & Computation
Run the harness across all cases in `eval/cases/` and compute:

1. **Overall Detection Rate (Recall / TPR)** on fraudulent cases:
   - A fraudulent case counts as **True Positive (TP)** only if the pipeline flags `planted_check_id` with non-zero confidence and cites matching document/field evidence.
   - `detection_rate = TP / (TP + FN)`
2. **Per-Check Detection Rate**:
   - Compute `TP_check / total_cases_for_check` individually for `FOR-001` through `FOR-007`.
3. **False-Positive Rate (FPR)** on clean cases:
   - A clean case counts as **False Positive (FP)** if any `MEDIUM`, `HIGH`, or `CRITICAL` fraud flag survives the Skeptic gate.
   - `false_positive_rate = FP / (FP + TN)`

## 4. Reporting Output
The harness must output both machine-readable JSON (`eval_report.json`) and a concise markdown summary table showing total cases, overall detection rate, overall false-positive rate, and per-check breakdown.

