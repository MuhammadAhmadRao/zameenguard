---
name: eval
description: >-
  Slash-command workflow (/eval) to run the synthetic fraud-evaluation harness
  under eval/ and summarize detection rate and false-positive rate.
---

# `/eval` — Run Synthetic Evaluation Harness

Execute the ZameenGuard evaluation suite and summarize results:

1. **Load Guidance**: Read `.agents/skills/eval-harness/SKILL.md` to confirm case schema and metric definitions.
2. **Pre-Flight Privacy Check**: Verify all cases under `eval/cases/` are synthetic and contain no unmasked CNICs or real PII.
3. **Run Harness**: Execute the runner under `eval/harness/` using `backend/.venv/bin/python`.
4. **Summarize Metrics**: Present:
   - Total clean cases vs. single-planted-fraud cases evaluated.
   - **Overall Detection Rate** (`TP / (TP + FN)`) and **False-Positive Rate** (`FP / (FP + TN)`).
   - **Per-Check Breakdown** (`FOR-001` through `FOR-007`).
   - Any missed detections or false positives with the failing `case_id` and evidence gap.

