---
name: document-extraction-schema
description: >-
  Defines strict JSON extraction schemas, per-field confidence and source-region
  metadata, CNIC masking, Pakistani land-unit rules (kanal/marla/sq-ft), and
  name-matching normalization for the 5 Pakistani property document types. Use
  when implementing Document Intelligence extraction, Pydantic schemas, or
  synthetic test fixtures.
---

# Document Extraction Schema

Use this schema specification for all Document Intelligence outputs, Forensics tool inputs, and synthetic test fixtures.

## 1. Common Extraction Envelope
Every extracted document conforms to this JSON structure:

```json
{
  "document_id": "doc_001",
  "document_type": "fard | registry_deed | stamp_paper | sale_agreement | online_verification",
  "language_detected": "ur | en | mixed",
  "page_count": 1,
  "fields": {
    "<field_name>": {
      "value": "<typed value or null>",
      "confidence": 0.94,
      "source_region": {
        "page": 1,
        "bbox": [0.12, 0.08, 0.18, 0.62],
        "raw_excerpt": "optional short masked snippet"
      }
    }
  },
  "warnings": []
}
```

### Mandatory Field Metadata Rules
- **`value`**: Normalized value (ISO-8601 `YYYY-MM-DD` for dates, integer/float for currency in PKR and area numbers, string for identifiers/names). `null` if illegible or absent—never fabricate missing values.
- **`confidence`**: Float in `[0.0, 1.0]` reflecting visual/OCR certainty.
- **`source_region`**: `page` (1-indexed integer) and normalized `bbox` `[ymin, xmin, ymax, xmax]` in `[0.0, 1.0]` when available.
- **CNIC Masking**: Any CNIC extracted MUST be masked immediately as `*****-****123-4` (last 4 digits max) in `value` and `raw_excerpt`. Never store or log full 13-digit CNICs.

---

## 2. Per-Document Field Schemas

### A. `fard` (Record of Rights / Jamabandi / Fard Malkiyat)
- `fard_number` (`str`)
- `issue_date` (`YYYY-MM-DD`)
- `issuing_authority` (`str`, e.g., `PLRA` / `Arazi Record Center` / `Patwari`)
- `mauza_or_chak` (`str`), `tehsil` (`str`), `district` (`str`)
- `khewat_number` (`str`), `khatooni_number` (`str`), `khasra_numbers` (`list[str]`)
- `recorded_owners` (`list[{name, father_or_husband_name, relationship, cnic_masked, share_fraction}]`)
- `total_area` (`{kanal, marla, sarsai_or_sqft, marla_basis, normalized_sqft}`)
- `encumbrance_or_stay_notes` (`str | null`)

### B. `registry_deed` (Bai Nama / Registered Sale Deed)
- `registration_number` (`str`), `bahi_number` (`str | null`), `volume_number` (`str | null`)
- `execution_date` (`YYYY-MM-DD`), `registration_date` (`YYYY-MM-DD`)
- `sub_registrar_office` (`str`), `district` (`str`)
- `seller` (`{name, father_or_husband_name, relationship, cnic_masked}`)
- `buyer` (`{name, father_or_husband_name, relationship, cnic_masked}`)
- `property_identifiers` (`{mauza_or_chak, khasra_numbers, khewat_number, khatooni_number, plot_number}`)
- `declared_area` (`{kanal, marla, sq_ft, marla_basis, normalized_sqft}`)
- `declared_consideration_pkr` (`float`)
- `stamp_duty_paid_pkr` (`float | null`), `stamp_paper_serials` (`list[str]`)
- `witness_names` (`list[str]`)

### C. `stamp_paper` (Non-Judicial / e-Stamp Paper)
- `stamp_serial_number` (`str`), `is_estamp` (`bool`)
- `issue_date` (`YYYY-MM-DD`)
- `stamp_value_pkr` (`float`)
- `purchaser_name` (`str`), `purchaser_cnic_masked` (`str | null`)
- `purpose` (`str`, e.g., `Sale Deed` / `Agreement to Sell`)
- `issuing_vendor_or_bank` (`str | null`), `district` (`str | null`)

### D. `sale_agreement` (Iqrar Nama / Bayana Agreement)
- `agreement_date` (`YYYY-MM-DD`)
- `seller` (`{name, father_or_husband_name, relationship, cnic_masked}`)
- `buyer` (`{name, father_or_husband_name, relationship, cnic_masked}`)
- `property_identifiers` (`{mauza_or_chak, khasra_numbers, khewat_number, plot_number, society_or_scheme}`)
- `agreed_area` (`{kanal, marla, sq_ft, marla_basis, normalized_sqft}`)
- `total_price_pkr` (`float`), `bayana_paid_pkr` (`float | null`)
- `stamp_paper_serial` (`str | null`)
- `witness_names` (`list[str]`)

### E. `online_verification` (PLRA / Arazi / e-Stamp Verification Screenshot)
- `portal_source` (`str`, e.g., `PLRA`, `Punjab e-Stamp`, `Sindh BOR`)
- `verification_timestamp` (`YYYY-MM-DD` or ISO datetime)
- `reference_or_tracking_id` (`str`)
- `verification_status` (`verified | mismatch | not_found | unknown`)
- `recorded_owner_names` (`list[str]`)
- `property_identifiers` (`{mauza_or_chak, khasra_numbers, khewat_number, khatooni_number}`)
- `verified_area` (`{kanal, marla, sq_ft, marla_basis, normalized_sqft}`)
- `verified_stamp_value_pkr` (`float | null`)

---

## 3. Pakistani Land-Unit Rules
- **Canonical relationships**:
  - `1 kanal = 20 marla`
  - **Two active marla standards in Pakistan**:
    - `225_sqft`: `1 marla = 225 sq ft`, `1 kanal = 4,500 sq ft` (modern housing societies, LDA/CDA/urban residential schemes).
    - `272.25_sqft`: `1 marla = 272.25 sq ft`, `1 kanal = 5,445 sq ft` (traditional/revenue *fard* standard).
- **Schema rule**: Always record `marla_basis` as `"225_sqft"`, `"272.25_sqft"`, or `"unknown"`. Never silently assume one basis when comparing `marla`/`kanal` in one document against `sq_ft` in another; pass the explicit basis (or ambiguity) to Forensics (`FOR-003`).

---

## 4. Pakistani Name-Matching Normalization Rules
Apply deterministic normalization before comparing party names across Urdu/English documents:
1. **Case, whitespace & punctuation**: Lowercase, trim, collapse spaces, strip periods/hyphens.
2. **Common transliteration equivalences**:
   - `muhammad` / `mohammad` / `mohammed` / `mohd` / `m.` → canonical `muhammad`
   - `ahmad` / `ahmed` → `ahmad`
   - `chaudhry` / `choudhry` / `ch.` → `chaudhry`
   - `syed` / `sayyed` / `syeda` (keep gender prefix distinction `syed`/`syeda` when relevant)
   - `rehman` / `rahman`, `usman` / `osman`, `tariq` / `tarik`
3. **Patronymic / spousal markers**: Parse and separate relationship qualifiers rather than comparing raw strings:
   - `s/o`, `son of`, `wald`, `bin` → `son_of`
   - `d/o`, `daughter of`, `bint`, `bint-e` → `daughter_of`
   - `w/o`, `wife of`, `zoja` → `wife_of`
4. Compare both `(given_family_name)` and `(father_or_husband_name)` independently so transliteration noise does not trigger false positives, while distinct father names or swapped identities are caught.

