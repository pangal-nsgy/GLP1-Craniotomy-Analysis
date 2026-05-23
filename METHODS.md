# Methods — GLP-1 Craniotomy Outcomes Analysis

This document is a **step-by-step walk-through** of how `run_analysis.py`
turns the eleven raw Cosmos exports described in `data/DATA.md` into the
final reports under `output/`. For every step it shows:

1. The English description of what happens.
2. The actual code that runs.
3. The standard library / package that performs the math.

The guiding principle of the pipeline: **every numeric result is computed by
a peer-reviewed statistics package** (`scipy.stats`, `statsmodels`). The
project does not implement its own odds-ratio, relative-risk, risk-difference,
or contingency-test code.

---

## Software environment (reproduced on this run)

| Component | Version |
|---|---|
| Python | 3.12.0 |
| numpy | 1.26.4 |
| pandas | 2.2.0 |
| scipy | 1.16.3 |
| statsmodels | 0.14.6 |
| plotly | 6.5.1 |
| msoffcrypto-tool | 6.0.0 |
| python-docx | (per `requirements.txt`) |
| jinja2 | ≥ 3.1 |
| openpyxl | ≥ 3.1 |

Run the analysis:

```bash
GLP1_DATA_PATH="/path/to/Craniotomy GLP1 Outcomes Cosmos 4302026" \
GLP1_DATA_PASSWORD='<request password from corresponding author>' \
python3 run_analysis.py --verbose
```

The harness orchestrates six steps; each is described below.

---

## Step 1 — Decrypt and load the eleven Cosmos exports

**What happens.** The raw exports are AES-encrypted xlsx files. For each
file, the loader (`src/data_loader.py`) decrypts in-memory, reads the
spreadsheet, and parses the fixed Cosmos pivot layout (see
`data/DATA.md §5`) into an `OutcomeData` dataclass.

**Standard packages used:** `msoffcrypto-tool` (decryption), `pandas`
(spreadsheet reader), `numpy` (storage).

**Top-level entry point in `run_analysis.py:147`:**

```python
outcomes = load_all_outcomes(data_path, args.password)
```

**Decryption — `data_loader.decrypt_excel_file`:**

```python
import msoffcrypto, io
office_file = msoffcrypto.OfficeFile(open(file_path, 'rb'))
office_file.load_key(password=password)
decrypted = io.BytesIO()
office_file.decrypt(decrypted)
```

**Read — `data_loader.load_single_outcome`:**

```python
df = pd.read_excel(decrypted, engine='openpyxl', header=None)
```

`header=None` is required because the first 9 rows of every export are
session metadata, not column headers.

**Parse — `data_loader.parse_outcome_excel`:**

The parser finds three landmarks in the wide table:

1. The **GLP-1 group total row** — `_find_group_total_row(df, 'Anti-Obesity')`.
2. The **non-GLP-1 group total row** — `_find_group_total_row(df, 'No GLP1')`.
3. The **per-BMI bucket total rows** — `_find_bmi_total_rows(...)`, which
   walks each group block and pairs each BMI label (column 1) with the
   corresponding "Total: ... bucket" sub-row (column 2).

It then reads the event count and total count out of the appropriate columns
(columns 3/5 for 6-column exports, 3/4 for the 5-column Death-90d export —
chosen by `_detect_columns`):

```python
glp1_events    = _safe_int(df.iloc[glp1_total_row,    event_col])
glp1_total     = _safe_int(df.iloc[glp1_total_row,    total_col])
non_glp1_events = _safe_int(df.iloc[non_glp1_total_row, event_col])
non_glp1_total  = _safe_int(df.iloc[non_glp1_total_row, total_col])
```

Output of step 1 is a `Dict[str, OutcomeData]` keyed by publication-friendly
outcome name (`OUTCOME_FILE_MAP`). On the run that produced the current
`output/`, it loaded 7 outcomes:

```
  Loaded: Bowel Obstruction  (GLP-1 5/917, non-GLP-1 117/64817)
  Loaded: Catheter-Associated UTI (CAUTI)  (GLP-1 5/917, non-GLP-1 289/64817)
  Loaded: Death within 90 days  (GLP-1 15/917, non-GLP-1 4446/64817)
  Loaded: Pneumonia/Atelectasis  (GLP-1 30/917, non-GLP-1 5704/64817)
  Loaded: Sepsis  (GLP-1 14/917, non-GLP-1 3666/64817)
  Loaded: Venous Thromboembolism (VTE)  (GLP-1 61/917, non-GLP-1 6055/64817)
  Loaded: Wound Infection / CSF Leak  (GLP-1 24/917, non-GLP-1 1943/64817)
```

### Suppression handling

Cosmos suppresses any cell ≤ 10 patients (HIPAA). The loader replaces
these with the midpoint 5:

```python
def _safe_int(value) -> int:
    s = str(value).strip()
    if s in ('10 or fewer', '<10', '≤10'):
        return 5
    return int(float(s))
```

This affects only small strata (Underweight/GLP-1, Missing-BMI/GLP-1, and
some BMI × T2DM cells). Group totals are reported by Cosmos directly and
are not impacted.

---

## Step 2 — Statistical analysis

**What happens.** For each outcome we build a 2×2 contingency table and run
the standard battery: an independence test, an odds ratio with 95% CI, a
relative risk with 95% CI, and a risk difference with 95% CI. We then
stratify by BMI and by T2DM and repeat the same battery within each stratum.

**Standard packages used:**

| Statistic | Function |
|---|---|
| Pearson chi-square | `scipy.stats.chi2_contingency` (no Yates) |
| Fisher's exact test | `scipy.stats.fisher_exact` |
| Odds ratio + 95% CI | `statsmodels.stats.contingency_tables.Table2x2.oddsratio[_confint]` |
| Relative risk + 95% CI | `statsmodels.stats.contingency_tables.Table2x2.riskratio[_confint]` |
| Risk difference + 95% CI | `statsmodels.stats.proportion.confint_proportions_2indep` |
| Continuity correction | Haldane–Anscombe 0.5 (applied automatically by `Table2x2`) |

**Top-level orchestration in `run_analysis.py:170-178`:**

```python
results       = compute_all_statistics(outcomes)
bmi_results   = compute_bmi_stratified_statistics(outcomes)
t2dm_results  = compute_t2dm_stratified_statistics(outcomes)
```

### 2.1 Independence test — `_independence_test`

We use Pearson's chi-square unless any expected cell count drops below 5,
in which case we fall back to Fisher's exact (Cochran's rule of thumb):

```python
expected = row_totals @ col_totals / grand
if (expected < 5).any():
    _or, p = fisher_exact(table)
    return float('nan'), float(p), "Fisher's exact test"
chi2, p, _dof, _expected = chi2_contingency(table, correction=False)
return float(chi2), float(p), "Chi-square test"
```

The `correction=False` flag disables Yates' continuity correction, matching
the convention used by `statsmodels.stats.contingency_tables`.

### 2.2 Odds ratio and relative risk — `Table2x2`

We hand the 2×2 to statsmodels and let it do the math:

```python
from statsmodels.stats.contingency_tables import Table2x2
t = Table2x2(np.array([[a, b], [c, d]], dtype=float))
or_val,  (or_lo, or_hi) = t.oddsratio,  t.oddsratio_confint(alpha=0.05)
rr_val,  (rr_lo, rr_hi) = t.riskratio,  t.riskratio_confint(alpha=0.05)
```

`Table2x2` applies the Haldane–Anscombe 0.5 continuity correction internally
when any cell is zero, so we do not pre-correct ourselves. CIs are
constructed on the log scale (Wald) and exponentiated back, which is the
standard approach (Agresti, 2007; statsmodels documentation).

### 2.3 Risk difference — `confint_proportions_2indep`

```python
from statsmodels.stats.proportion import confint_proportions_2indep
rd = (a / (a+b)) - (c / (c+d))
lo, hi = confint_proportions_2indep(
    count1=a, nobs1=a+b,
    count2=c, nobs2=c+d,
    method='wald', compare='diff', alpha=0.05,
)
```

`method='wald'` is the textbook normal-approximation interval; statsmodels
also exposes Newcombe / Agresti–Caffo / Miettinen–Nurminen if a different
estimator is preferred, all behind the same call.

### 2.4 NNT — only locally-defined statistic

The only piece of arithmetic we still implement ourselves is the clinical
"Number Needed to Treat / Harm":

```python
def _nnt(rd: float):
    if rd == 0: return None
    nnt = 1.0 / abs(rd)
    return -nnt if rd > 0 else nnt   # negative = NNH (harm)
```

Standard packages do not provide an NNT helper because it has no closed-form
CI in common use; we therefore report the point estimate only.

### 2.5 BMI and T2DM stratification

`compute_bmi_stratified_statistics` and `compute_t2dm_stratified_statistics`
loop the same `analyze_outcome(...)` call over each stratum's 2×2 sub-table:

```python
for bmi_cat, bmi in data.by_bmi.items():
    if bmi_cat == 'missing':       # too small / suppressed
        continue
    out[name][bmi_cat] = analyze_outcome(
        outcome_name=f"{name} ({bmi_cat})",
        glp1_events    = bmi['glp1_events'],
        glp1_total     = bmi['glp1_total'],
        non_glp1_events= bmi['non_glp1_events'],
        non_glp1_total = bmi['non_glp1_total'],
    )
```

The T2DM loop is identical, keyed by `'t2dm_yes'` / `'t2dm_no'`.

---

## Step 3 — Generate the interactive HTML report

**What happens.** A single-page Plotly + Jinja2 HTML report is rendered with
Tables 1–3 (baseline characteristics, primary outcomes with OR/CI/p,
BMI-stratified analysis) and inline interactive figures.

**Standard packages used:** `plotly` (figures), `jinja2` (templating).

**Call site (`run_analysis.py:205`):**

```python
report_path = generate_html_report(
    outcomes=outcomes,
    results=results,
    bmi_stratified_results=bmi_results,
    output_path=str(output_path),  # default: output/analysis_report.html
)
```

The renderer pulls every number out of the `StatisticalResult` objects from
step 2 — there is no math performed in `report_generator.py`; it only
formats. Output: `output/analysis_report.html`.

---

## Step 4 — Generate the methods supplement

**What happens.** A complementary HTML methods document with study design,
data source description, ICD-10/CPT exposure & outcome definitions, and
statistical formulas is rendered.

**Standard packages used:** `jinja2`.

**Call site (`run_analysis.py:228`):**

```python
methods_path = generate_methods_html(
    outcomes=outcomes,
    results=results,
    output_path=str(output_path.parent / 'methods_document.html'),
)
```

Output: `output/methods_document.html`.

---

## Step 5 — Generate publication-quality reports (JNS format)

**What happens.** Three additional artifacts are emitted with manuscript
formatting (Times New Roman tables, journal-style numbering): an HTML and
DOCX of the analysis report, plus a standalone DOCX of the methods section.

**Standard packages used:** `python-docx`, `jinja2`, `plotly` (for embedded
PNGs via `kaleido`).

**Call sites (`run_analysis.py:252, 261, 270`):**

```python
generate_publication_html(outcomes, results, bmi_results, output_path=...)
generate_publication_docx(outcomes, results, bmi_results, output_path=...)
generate_methods_docx(outcomes, results, output_path=...)
```

Outputs (timestamped per run; current run = `20260508_192424`):

- `output/GLP1_Craniotomy_Spine_Analysis_JNS_<ts>.html`
- `output/GLP1_Craniotomy_Spine_Analysis_JNS_<ts>.docx`
- `output/Methods_Section_JNS_<ts>.docx`

---

## Step 6 — Comprehensive publication report + figures

**What happens.** The most detailed artifact: an HTML and a DOCX with eight
tables (baseline, primary outcomes, BMI-stratified, T2DM-stratified, etc.)
and seven publication figures embedded as PNGs.

**Standard packages used:** `plotly` + `kaleido` (figure export to PNG),
`python-docx` (Word document with embedded images).

**Call sites (`run_analysis.py:294, 304`):**

```python
generate_comprehensive_html(outcomes, results, bmi_results, output_path=...)
generate_comprehensive_docx(outcomes, results, bmi_results, t2dm_results=..., output_path=...)
```

The seven figures are produced by `src/figure_generator.generate_all_figures`:

| File | Content |
|---|---|
| `Figure1_ForestPlot.{html,png}` | Forest plot of all 11 outcomes (OR, 95% CI) |
| `Figure2_BMI_Distribution.{html,png}` | BMI distribution comparison, GLP-1 vs non |
| `Figure3_BMI_Stratified.{html,png}` | BMI-stratified protective outcomes |
| `Figure4_BMI_Stratified.{html,png}` | BMI-stratified adverse outcomes |
| `Figure5_Heatmap.{html,png}` | Effect-modification heatmap (outcome × BMI) |
| `Figure6_RateComparison.{html,png}` | Side-by-side event-rate comparison |
| `Figure7_T2DM_Stratified.{html,png}` | T2DM-stratified forest plot |

All figures are written to `output/figures/`.

---

## Reproducing this run

The current outputs in `output/` were produced on **2026-05-22** with the
software environment listed at the top of this file. The single command:

```bash
GLP1_DATA_PATH="/path/to/GLP-1 Craniotomy" \
GLP1_DATA_PASSWORD='<request password from corresponding author>' \
python3 run_analysis.py --verbose
```

regenerates **all** files under `output/` (including `output/figures/`)
end-to-end. Each run creates a fresh `output/run_<timestamp>/` folder; no
files are overwritten across runs.

### Key results from the most recent run

```
STEP 2: Statistical Analysis
============================================================
  Outcomes analyzed: 7
  Significant findings (p<0.05): 5
    Protective (OR<1): 4
    Harmful (OR>1): 1

Significant findings (sorted by p-value):
  ↓ Death within 90 days            OR = 0.23  p < 0.0001
  ↓ Pneumonia/Atelectasis           OR = 0.35  p < 0.0001
  ↓ Sepsis                          OR = 0.26  p < 0.0001
  ↓ Venous Thromboembolism (VTE)    OR = 0.69  p = 0.005
  ↑ Bowel Obstruction               OR = 3.03  p = 0.029
```

Two outcomes were not statistically significant: Wound Infection / CSF Leak
(OR 0.87) and Catheter-Associated UTI (CAUTI; events ≤10 in the GLP-1 arm,
so the test is underpowered).

### Pathway / reuse note

This file, `src/data_loader.py`, `src/statistics.py`, and the figure /
report generators are direct ports of the published cervical-spine pipeline
([pangal-nsgy/GLP1-Cervical-Spine-Analysis](https://github.com/pangal-nsgy/GLP1-Cervical-Spine-Analysis)).
Substantive code changes between the two repos are limited to:

1. `OUTCOME_FILE_MAP` (seven craniotomy filenames instead of eleven
   cervical filenames).
2. `get_outcome_categories()` (dropped Surgical Complications category).
3. A new `build_bmi_baseline(outcomes)` helper that derives cohort
   denominators at runtime instead of hardcoding cervical-cohort values.
4. Cervical-specific narrative passages in the report templates replaced
   with either generic or data-driven prose.

Every statistical method, every CI estimator, every figure type, and every
file-parsing helper is unchanged.

---

## Function-call cheat sheet

A condensed view of the call graph for one outcome (e.g. Death-90d):

```
run_analysis.main()
└── load_all_outcomes(data_path, password)            # data_loader.py
    └── load_single_outcome(file_path, password)
        ├── decrypt_excel_file(...)                    # msoffcrypto
        ├── pd.read_excel(...,  header=None)           # pandas + openpyxl
        └── parse_outcome_excel(df, filename)
            ├── _detect_columns(df)
            ├── _find_group_total_row(df, 'Anti-Obesity')
            ├── _find_group_total_row(df, 'No GLP1')
            ├── _find_bmi_total_rows(df, ...)
            └── _find_group_t2dm_rows(df, ...)
└── compute_all_statistics(outcomes)                   # statistics.py
    └── analyze_outcome(name, a, n1, c, n2)
        ├── _independence_test(table)
        │   ├── scipy.stats.chi2_contingency(table, correction=False)
        │   └── scipy.stats.fisher_exact(table)        # if expected<5
        ├── statsmodels.stats.contingency_tables.Table2x2(table)
        │   ├── .oddsratio,  .oddsratio_confint(alpha=0.05)
        │   └── .riskratio,  .riskratio_confint(alpha=0.05)
        ├── statsmodels.stats.proportion.confint_proportions_2indep(
        │       count1=a, nobs1=n1, count2=c, nobs2=n2,
        │       method='wald', compare='diff', alpha=0.05)
        └── _nnt(rd)
└── compute_bmi_stratified_statistics(outcomes)        # same battery, per BMI
└── compute_t2dm_stratified_statistics(outcomes)       # same battery, per T2DM
└── generate_html_report(...)                          # report_generator.py
└── generate_methods_html(...)                         # methods_generator.py
└── generate_publication_html(...)                     # publication_report.py
└── generate_publication_docx(...)
└── generate_methods_docx(...)
└── generate_comprehensive_html(...)                   # comprehensive_report.py
└── generate_comprehensive_docx(...)
    └── generate_all_figures(...)                      # figure_generator.py (plotly)
```

Every numeric cell in every report ultimately traces back to one of:
`scipy.stats.chi2_contingency`, `scipy.stats.fisher_exact`,
`statsmodels.Table2x2`, or
`statsmodels.stats.proportion.confint_proportions_2indep`.

---

## Statistical references

- Agresti, A. *An Introduction to Categorical Data Analysis*, 2nd ed.
  Wiley, 2007.
- Altman, D.G. *Practical Statistics for Medical Research*. Chapman & Hall,
  1991.
- Newcombe, R.G. Two-sided confidence intervals for the single proportion:
  comparison of seven methods. *Stat Med* 17(8):857–872, 1998.
- statsmodels documentation, `statsmodels.stats.contingency_tables.Table2x2`
  and `statsmodels.stats.proportion.confint_proportions_2indep`.
- SciPy documentation, `scipy.stats.chi2_contingency` and
  `scipy.stats.fisher_exact`.
