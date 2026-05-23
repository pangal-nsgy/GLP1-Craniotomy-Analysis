# Data Dictionary — Craniotomy GLP-1 Cosmos Cohort

This document is the authoritative description of the analytic dataset that
backs `run_analysis.py`. Every number reported in `output/` is derived from
the seven files described here.

> Companion files: `data/README.md` (operational instructions for unzipping
> the archive) and `data/MANIFEST.txt` (machine-readable file listing). For
> the analysis logic that consumes this data, see `../METHODS.md`.

---

## 1. Provenance

| Field | Value |
|---|---|
| Source platform | Epic Cosmos federated EHR (>300M patient records) |
| Population base | All Patients |
| Cohort filter | Billed Procedures: SL Craniotomy General **OR** SL Craniotomy Skull Base |
| Session date range | 2023-01-01 to 2026-01-01 |
| Date of export | 2026-05-09 |
| Export user | Simon Levinson |
| Cosmos session IDs | 2820721 and adjacent (one per outcome) |

All raw exports were pulled with Cosmos' "Number of Patients by BMI Range and
GLP-1 Use" session template. Each export answers a single question of the
form *"How many craniotomy patients with outcome X had GLP-1 RA exposure
versus not, broken out by BMI bucket and T2DM status?"*

---

## 2. Cohort definitions

### 2.1 Inclusion

A patient enters the cohort if their Cosmos billed-procedure tags include
either:

- **SL Craniotomy General** — general supra- or infratentorial craniotomy,
- **SL Craniotomy Skull Base** — skull-base approach/definitive craniotomy,

within the session date range. There is no minimum follow-up requirement
imposed at the export layer — outcomes are recorded if they appear in
Cosmos at any time after the index procedure (Cosmos enforces its own
outcome-window logic per outcome template, e.g. *Death within 90 days*).

### 2.2 Exposure (GLP-1 status)

Cosmos splits the cohort into two mutually-exclusive arms by the
"Anti-Obesity / GLP1" indicator:

- **GLP-1 group (Anti-Obesity)** — n = **917**
- **Non-GLP-1 group (No GLP1)** — n = **64,817**
- **Total craniotomy cohort** — n = **65,734**

The two arm sizes are **identical across all 7 outcome files** (sanity
check: the cohort denominator does not vary by which outcome is being
measured).

### 2.3 Stratifiers

Each export is further sliced by two patient-level attributes:

**BMI category (Cosmos-defined):**

| Key in code | Cosmos label | Range |
|---|---|---|
| `underweight` | "Less than 18.5" | BMI < 18.5 |
| `normal` | "≥ 18.5 and < 25.0" | 18.5 ≤ BMI < 25.0 |
| `overweight` | "≥ 25.0 and < 30.0" | 25.0 ≤ BMI < 30.0 |
| `obese` | "30.0 or more" | BMI ≥ 30.0 |
| `missing` | "No value" | BMI not recorded |

**Type-2 diabetes (T2DM):**

| Key in code | Cosmos label | Meaning |
|---|---|---|
| `t2dm_yes` | "+T2DM" | Patient carries a T2DM diagnosis |
| `t2dm_no` | "No T2DM" | Patient does not carry a T2DM diagnosis |

The T2DM split is what lets us separate "GLP-1 prescribed for diabetes" from
"GLP-1 prescribed primarily for weight loss."

### 2.4 Cohort sizes by stratum

These denominators are constant across all 7 outcome files. They are derived
directly from `OutcomeData.by_bmi` by `src/data_loader.build_bmi_baseline`
(no hardcoding in the report layer).

| Stratum | GLP-1 (n) | Non-GLP-1 (n) | Total |
|---|---|---|---|
| Underweight (BMI < 18.5) | ≤10* | 4,620 | 4,625 |
| Normal (18.5–24.9) | 119 | 29,181 | 29,300 |
| Overweight (25.0–29.9) | 400 | 36,703 | 37,103 |
| Obese (≥ 30.0) | 832 | 32,300 | 33,132 |
| Missing BMI | ≤10* | 222 | 222 |
| **All BMI** | **917** | **64,817** | **65,734** |

| Stratum | GLP-1 (n) | Non-GLP-1 (n) |
|---|---|---|
| +T2DM | 173 | 17,267 |
| No T2DM | 744 | 47,550 |

\* The Underweight and Missing-BMI GLP-1 cells are suppressed (≤10) in the
raw export — see §4.

Note: Cosmos permits a single patient to fall into more than one BMI bucket
(a patient with multiple BMI measurements across the study period contributes
to each bucket their BMI ever occupied). As a result the per-bucket counts
may sum to more than the grand total — the grand total is the unique-patient
count, while bucket counts are "patient-ever-in-this-bucket" counts. This is
the same convention used in the cervical-spine analysis.

---

## 3. Outcomes

Seven files, one outcome each. The `Code key` is the dictionary key the
loader uses (`OUTCOME_FILE_MAP` in `src/data_loader.py`). Event counts are
**as parsed** from the encrypted exports with the suppression convention
in §4 applied.

| # | Outcome (publication name) | Source file | Code key | GLP-1 events | Non-GLP-1 events |
|---|---|---|---|---|---|
| 1 | Death within 90 days | `GLP Crani Death.xlsx` | `Death within 90 days` | 15 / 917 | 4,446 / 64,817 |
| 2 | Venous Thromboembolism (VTE) | `GLP Crani VTE.xlsx` | `Venous Thromboembolism (VTE)` | 61 / 917 | 6,055 / 64,817 |
| 3 | Sepsis | `GLP Crani Sepsis.xlsx` | `Sepsis` | 14 / 917 | 3,666 / 64,817 |
| 4 | Wound Infection / CSF Leak | `GLP Crani Wound&#x3a;CSF Leak.xlsx` | `Wound Infection / CSF Leak` | 24 / 917 | 1,943 / 64,817 |
| 5 | Pneumonia / Atelectasis | `GLP Crani PNA.xlsx` | `Pneumonia/Atelectasis` | 30 / 917 | 5,704 / 64,817 |
| 6 | Catheter-Associated UTI (CAUTI) | `GLP Crani CAUTI.xlsx` | `Catheter-Associated UTI (CAUTI)` | ≤10 / 917 | 289 / 64,817 |
| 7 | Bowel Obstruction | `GLP Crani Bowel.xlsx` | `Bowel Obstruction` | ≤10 / 917 | 117 / 64,817 |

The filename `GLP Crani Wound&#x3a;CSF Leak.xlsx` is HTML-encoded because
Cosmos URL-encodes the colon character (`:` → `&#x3a;`); the loader maps
both encoded and decoded variants to the same outcome.

### Outcomes inherited from the cervical pipeline but **not** present here

The cervical-spine Cosmos session included four additional outcomes that do
not exist in the craniotomy export:

- **MI or Stroke** — not exported for this cohort.
- **Urinary Tract Infection (UTI)** — not exported; CAUTI is the only urinary
  outcome captured here.
- **Pseudoarthrosis** — fusion-specific; not clinically applicable to
  craniotomy.
- **Return to OR (Revision)** — not exported for this cohort.

If a future Cosmos session includes any of these for craniotomy patients,
adding the filename to `OUTCOME_FILE_MAP` in `src/data_loader.py` is the
only change required — the rest of the pipeline (statistics, figures,
reports) is outcome-name-driven and will pick them up automatically.

---

## 4. Suppression convention (HIPAA cell-suppression)

Cosmos suppresses any cell with **≤ 10 patients** to protect re-identification.
In the raw export these cells appear as the literal string `"10 or fewer"`.

`src/data_loader.py::_safe_int` substitutes the **midpoint of the suppressed
range, 5**, for any such cell. Implications:

- A reported count of `5` in a small stratum is a placeholder, not an exact
  count.
- Group totals reported by Cosmos directly (the "Total" rows used as
  `glp1_total` / `non_glp1_total`) are unaffected, so the headline odds
  ratios are not biased by suppression.
- Stratified estimates in tiny cells (e.g. GLP-1 × Underweight × Bowel
  Obstruction) carry meaningful uncertainty beyond what the confidence
  interval reflects, because the event count itself is censored.

This is documented again at the call site of `_safe_int` in
`src/data_loader.py` and surfaced in `../METHODS.md §3 (Suppression
handling)`.

---

## 5. Raw file layout (per export)

The export layout is **identical** to the cervical-spine Cosmos session.
After decryption with `msoffcrypto` and read with
`pandas.read_excel(header=None)` each file has 67 rows and 5–6 columns:

| Row range | Content |
|---|---|
| 0–8 | **Metadata** — Session Title, Session ID, Data Model, Population Base, Cohort filter, Session Date Range, Measure, Export User, Date of Export |
| 9–10 | Blank |
| 11 | **Header row** — `BMI Range \| GLP-1 \| T2DM \| <event> \| <no-event>* \| Total` |
| 13–30 | **GLP-1 group block** — 5 BMI buckets × 3 sub-rows (+T2DM, No T2DM, bucket Total), plus the across-BMI grand total |
| 31–48 | **No-GLP-1 group block** — same structure |
| 49–66 | **Combined-total block** (both groups) — currently unused |

\* Most files have 6 columns (event / no-event / total). If a file has 5
columns (no "no-event"), `_detect_columns` handles it; in the craniotomy
session all seven files have the 6-column shape.

Within a single group block, each BMI bucket is encoded as **three adjacent
rows** in this exact order:

```
+T2DM       <count>   <count>   <count>
No T2DM     <count>   <count>   <count>
Total: ...  <count>   <count>   <count>     ← bucket grand total
```

The BMI label appears only on the **+T2DM** sub-row; the No-T2DM and Total
sub-rows have a blank BMI cell. The parser uses this to track which BMI
bucket each total belongs to. The very last row of the group block is the
"Total* bucket" row holding the **across-BMI** grand total for the group; it
is excluded from the per-BMI table by an explicit `'Total*' not in col2`
check in `_find_bmi_total_rows`.

---

## 6. CSV archive (`craniotomy_glp1_cosmos.zip`)

The encrypted zip in `data/` contains the same seven exports but **flattened
to CSV** (no headers; first 9 rows are metadata; everything else matches the
row layout in §5). The archive is AES-256-encrypted with the original Cosmos
password.

To reproduce from the raw xlsx files (e.g. when a fresh export drops):

```bash
GLP1_DATA_PATH="/path/to/GLP-1 Craniotomy" \
GLP1_DATA_PASSWORD='<request password from corresponding author>' \
python3 scripts/build_data_archive.py
```

This rewrites both `craniotomy_glp1_cosmos.zip` and `MANIFEST.txt`.

---

## 7. Variables produced by the loader

After `load_all_outcomes(...)`, each outcome becomes an `OutcomeData`
dataclass (see `src/data_loader.py`):

| Attribute | Type | Source |
|---|---|---|
| `name` | `str` | `OUTCOME_FILE_MAP[filename]` |
| `filename` | `str` | original `.xlsx` filename |
| `glp1_events` | `int` | row "Total: ... Anti-Obesity bucket", event column |
| `glp1_total` | `int` | row "Total: ... Anti-Obesity bucket", total column |
| `non_glp1_events` | `int` | row "Total: ... No GLP1 bucket", event column |
| `non_glp1_total` | `int` | row "Total: ... No GLP1 bucket", total column |
| `by_bmi[bmi_key]` | `dict` | per-BMI bucket events/totals for both arms |
| `by_t2dm[stratum]` | `dict` | per-T2DM-stratum events/totals for both arms |
| `metadata` | `dict` | rows 0–8 (Session ID, dates, etc.) |

These attributes are the only data the statistics module sees — every number
in `output/` ultimately traces back to one of them.

---

## 8. Known caveats

1. **Cell suppression in small strata.** Any GLP-1 × outcome × stratum cell
   with ≤10 patients is reported as 5. The Underweight and Missing-BMI
   GLP-1 strata are entirely suppressed; their stratified ORs are
   approximate at best. The overall (unstratified) ORs are not affected by
   suppression.
2. **No patient-level data.** Every cell is an aggregate count. Adjusted /
   regression analyses cannot be run from this archive — only
   contingency-table methods.
3. **Procedure granularity.** "SL Craniotomy General" and "SL Craniotomy
   Skull Base" are pooled. Procedure-level subgroup analyses would require
   re-pulling the Cosmos session with the procedure variable as a
   stratifier.
4. **Time-to-event.** Cosmos returns event flags only (yes/no within its
   default outcome window), not days-to-event. Survival analysis is not
   possible from this export.
5. **Indication for GLP-1.** Cosmos labels the exposure arm "Anti-Obesity"
   regardless of whether the prescription was for diabetes or weight loss.
   The T2DM stratification is the only proxy we have for indication.
6. **Outcome set is smaller than cervical.** Four outcomes from the
   cervical-spine pipeline (MI/Stroke, plain UTI, Pseudoarthrosis, Return
   to OR) are not in the craniotomy session and are therefore absent from
   every report.
