---
name: forensics-rules
description: >-
  Catalogue of deterministic property fraud-indicator checks (FOR-001 through
  FOR-008) specifying inputs, Python rule logic, severity levels, and required
  evidence citations. Use when building Forensics tools, Forensics/Skeptic
  agents, or fraud test cases.
---

# Forensics Rules Catalogue

All checks in this catalogue MUST execute via **deterministic Python functions** in `backend/tools/`, never via LLM arithmetic or guesswork. Every triggered finding MUST cite concrete evidence (`document_id`, `field`, `expected`, `observed`, `confidence`).

---

## Severity & Evidence Contract
- **Severities**: `CRITICAL` | `HIGH` | `MEDIUM` | `LOW`
- **Required Evidence Object** (per finding):
  ```json
  {
    "check_id": "FOR-003",
    "title": "Area mismatch across documents",
    "severity": "HIGH",
    "confidence": 0.91,
    "evidence": [
      {"document_id": "doc_fard", "field": "total_area", "observed": "5 marla (1125 sq ft @ 225)"},
      {"document_id": "doc_deed", "field": "declared_area", "observed": "8 marla (1800 sq ft @ 225)"}
    ],
    "details": "Deterministic conversion difference exceeds tolerance."
  }
  ```

---

## Check Catalogue

### `FOR-001`: Name / Father-Name Mismatch
- **Inputs**: Seller/buyer/owner `{name, father_or_husband_name, relationship}` across `fard`, `registry_deed`, `sale_agreement`, `stamp_paper`, and `online_verification`.
- **Deterministic Logic**:
  1. Normalize names and separate `s/o`, `d/o`, `w/o` qualifiers per `document-extraction-schema`.
  2. Flag if primary names fail normalized token/fuzzy match, OR if primary names match (e.g., common name) while `father_or_husband_name` differs.
  3. Also flag masked CNIC last-4-digit mismatch when both documents carry a CNIC for the same role.
- **Severity**: `CRITICAL` (CNIC suffix or father-name mismatch) / `HIGH` (full name mismatch) / `LOW` (minor transliteration difference flagged for Skeptic review).
- **Required Evidence**: Both documents' `document_id`, party role field, `observed` normalized strings, and extraction `confidence`.

### `FOR-002`: Khasra / Khewat / Khatooni Number Mismatch
- **Inputs**: `khasra_numbers`, `khewat_number`, `khatooni_number`, and `mauza_or_chak` across `fard`, `registry_deed`, `sale_agreement`, and `online_verification`.
- **Deterministic Logic**:
  1. Normalize parcel identifiers (strip whitespace, standardize separators like `123/4`).
  2. Flag if `khewat_number`, `khatooni_number`, `mauza_or_chak`, or `khasra_numbers` set differs between any two property documents in the same case.
- **Severity**: `CRITICAL` (completely disjoint *khasra*/*khewat* across deed and *fard*) / `HIGH` (partial *khasra* subset discrepancy).
- **Required Evidence**: Both `document_id`s, identifier fields, `expected` vs `observed` values.

### `FOR-003`: Area & Land-Unit Conversion Inconsistency
- **Inputs**: `total_area` / `declared_area` / `agreed_area` / `verified_area` (`kanal`, `marla`, `sq_ft`, `marla_basis`).
- **Deterministic Logic**:
  1. Convert `(kanal * 20 + marla)` using explicit `marla_basis` (`225.0` or `272.25` sq ft/marla).
  2. If one document uses `sq_ft` and another uses `marla` with `marla_basis == "unknown"`, test both `225` and `272.25` before flagging; if it matches one basis, emit `LOW`/`MEDIUM` ambiguity warning rather than `HIGH` fraud; if it matches neither (beyond `1%` rounding tolerance), flag mismatch.
  3. Flag any area discrepancy `> 1%` across documents on the same basis.
- **Severity**: `HIGH` (area differs across both bases) / `MEDIUM` (ambiguous `marla_basis`).
- **Required Evidence**: `document_id`s, raw unit fields, computed `sq_ft` under stated basis, percentage delta.

### `FOR-004`: Stamp Paper Value vs. Declared Transaction Value
- **Inputs**: `stamp_paper.stamp_value_pkr`, `registry_deed.stamp_duty_paid_pkr`, `registry_deed.declared_consideration_pkr` (or `sale_agreement.total_price_pkr`), `online_verification.verified_stamp_value_pkr`, and configured provincial stamp duty rate table.
- **Deterministic Logic**:
  1. Check `stamp_paper.stamp_value_pkr` matches `registry_deed.stamp_duty_paid_pkr` and `online_verification.verified_stamp_value_pkr` (when present).
  2. Compare paid stamp value against expected minimum statutory range for `declared_consideration_pkr` (flagging severe under-stamping or zero/placeholder stamp paper used on a high-value deed).
- **Severity**: `CRITICAL` (online verification stamp value != physical stamp paper value) / `HIGH` (severe under-stamping or mismatched deed vs. stamp paper value).
- **Required Evidence**: `document_id`s, `stamp_value_pkr`, `declared_consideration_pkr`, expected vs. observed amounts.

### `FOR-005`: Date-Order & Chronological Violations
- **Inputs**: `stamp_paper.issue_date`, `sale_agreement.agreement_date`, `registry_deed.execution_date`, `registry_deed.registration_date`, `fard.issue_date`, `online_verification.verification_timestamp`.
- **Deterministic Logic**:
  1. `registry_deed.execution_date` MUST NOT precede `stamp_paper.issue_date` (for linked stamp serials).
  2. `registry_deed.registration_date` MUST NOT precede `registry_deed.execution_date`.
  3. `sale_agreement.agreement_date` using a linked stamp paper MUST NOT precede `stamp_paper.issue_date`.
  4. Flag any document date in the future relative to case submission date, or stale *fard* issued unusually far before the transaction without re-verification.
- **Severity**: `CRITICAL` (deed/agreement executed before stamp paper issued) / `HIGH` (registration before execution or future-dated document) / `MEDIUM` (stale *fard*).
- **Required Evidence**: `document_id`s, date fields, exact chronological comparison.

### `FOR-006`: Chain-of-Ownership Gap
- **Inputs**: `registry_deed.seller` / `sale_agreement.seller`, `fard.recorded_owners`, `online_verification.recorded_owner_names`.
- **Deterministic Logic**:
  1. Verify the `seller` selling the property appears in `fard.recorded_owners` and `online_verification.recorded_owner_names` (using normalized name + father-name + masked CNIC matching).
  2. If `fard` lists `share_fraction`, verify seller holds a non-zero share (or flag missing power-of-attorney / intermediate transfer documentation).
- **Severity**: `CRITICAL` (seller not present on *fard* or online verification record).
- **Required Evidence**: `registry_deed.seller` / `sale_agreement.seller` vs. `fard.recorded_owners` and `online_verification.recorded_owner_names`.

### `FOR-007`: Duplicate-Sale / Multiple-Claim Indicators
- **Inputs**: `stamp_paper.stamp_serial_number`, `registry_deed.registration_number`, `fard.encumbrance_or_stay_notes`, `online_verification.verification_status`, and multiple buyer/deed records within a case.
- **Deterministic Logic**:
  1. Flag if `online_verification.verification_status` is `mismatch` or `not_found`.
  2. Flag if `fard.encumbrance_or_stay_notes` contains stay-order, lien, mortgage, or prior transfer keywords.
  3. Flag if two distinct buyers or conflicting sale agreements/deeds reference the same *khasra*/plot or same stamp serial number within the case bundle.
- **Severity**: `CRITICAL` (conflicting buyer/deed or failed online verification) / `HIGH` (encumbrance/stay note present).
- **Required Evidence**: `document_id`s, conflicting serial/registration/status/note fields.

### `FOR-008`: Under-Declaration vs. Province Pack Valuation Table
- **Inputs**: `registry_deed.declared_consideration_pkr` (or `sale_agreement.total_price_pkr`), normalized area (`kanal`/`marla`/`sq_ft`), property locality/tehsil/district, and active `ProvincePack.valuation_tables`.
- **Deterministic Logic**:
  1. Look up the matching DC/valuation benchmark entry for the locality and area unit from the active Province Pack (`punjab` for MVP).
  2. Compute `estimated_dc_value = area_units * entry.rate_pkr`.
  3. Flag if `declared_consideration_pkr < estimated_dc_value * (1 - tolerance)` (default tolerance `0.05`).
  4. Attach `entry.source_url` and `entry.verified` to the finding; if `entry.verified == false`, set `uses_unverified_rate = true` and cap initial severity at `MEDIUM` (never `CRITICAL` on unverified rates).
- **Severity**: `HIGH` (verified rate and large under-declaration) / `MEDIUM` (unverified reference rate or moderate under-declaration).
- **Required Evidence**: `document_id`, `declared_consideration_pkr`, matched `valuation_table` locality/rate, computed benchmark value, `source_url`, and `verified` flag.

