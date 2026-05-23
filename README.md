# GLP-1 Agonists and Craniotomy Outcomes Analysis

A comprehensive statistical analysis examining the association between GLP-1
receptor agonist use and postoperative outcomes in patients undergoing
craniotomy (general or skull base).

> **Pathway note.** This pipeline is a direct port of the published
> [GLP-1 Cervical Spine Analysis](https://github.com/pangal-nsgy/GLP1-Cervical-Spine-Analysis).
> The data loader, statistics, figure code, and report scaffolding are
> intentionally **identical** — only the Cosmos cohort filter and the outcome
> set differ. The goal is to make the methodology a transferable "pathway"
> that can be applied to any surgical subspecialty served by Epic Cosmos,
> so that effects observed in one population can be tested for consistency
> in others without re-engineering the analytic substrate.

## Study Overview

**Research Question:** Do GLP-1 receptor agonists (used for diabetes/obesity
management) affect postoperative outcomes following craniotomy?

**Data Source:** Epic Cosmos federated EHR database (multi-institutional,
>300 million patient records).

**Study Period:** January 1, 2023 – January 1, 2026.

**Population:** Adults undergoing craniotomy — Cosmos cohort groupers
*SL Craniotomy General* and *SL Craniotomy Skull Base*.

**Cohort sizes** (this run, derived directly from the Cosmos exports):

| Stratum | GLP-1 | Non-GLP-1 | Total |
|---|---|---|---|
| Underweight (BMI < 18.5) | ≤10* | 4,620 | 4,625 |
| Normal (18.5–24.9) | 119 | 29,181 | 29,300 |
| Overweight (25.0–29.9) | 400 | 36,703 | 37,103 |
| Obese (≥ 30.0) | 832 | 32,300 | 33,132 |
| Missing BMI | ≤10* | 222 | 222 |
| **+T2DM** | **173** | **17,267** | **17,440** |
| **No T2DM** | **744** | **47,550** | **48,294** |
| **All patients** | **917** | **64,817** | **65,734** |

\* Suppressed cells (≤10 patients) are imputed at the midpoint 5 — see
`data/DATA.md §4`.

## Outcomes Analyzed

Seven Cosmos exports, one per outcome:

| Category | Outcome |
|---|---|
| Mortality | Death within 90 days |
| Cardiovascular | Venous Thromboembolism (VTE) |
| Infectious | Sepsis · Wound Infection / CSF Leak · Pneumonia/Atelectasis · Catheter-Associated UTI (CAUTI) |
| Gastrointestinal | Bowel Obstruction |

The cervical-spine analysis additionally reported MI/Stroke, plain UTI,
Pseudoarthrosis, and Return to OR (Revision). Those exports are not available
in the craniotomy Cosmos session; if they are added later, the same loader
will pick them up automatically once their filenames are mapped in
`src/data_loader.py::OUTCOME_FILE_MAP`.

## Project Structure

```
GLP1_Craniotomy_Analysis/
├── README.md                 # This file
├── METHODS.md                # Step-by-step methods walkthrough
├── requirements.txt          # Python dependencies
├── run_analysis.py           # Main script to generate all reports
├── src/
│   ├── __init__.py
│   ├── data_loader.py        # Decrypt + parse Cosmos exports
│   ├── statistics.py         # Statistical analysis (scipy + statsmodels)
│   ├── report_generator.py   # Legacy HTML report
│   ├── methods_generator.py  # Methods supplement (HTML)
│   ├── publication_report.py # JNS-format HTML + DOCX
│   ├── comprehensive_report.py # Comprehensive HTML + DOCX with figures
│   ├── full_findings_report.py # Cross-strata Full Findings HTML
│   ├── figure_generator.py   # All publication figures (plotly + kaleido)
│   └── cns_abstract.py       # CNS 2026 abstract DOCX
├── data/                     # Encrypted source data + manifest
├── scripts/                  # Helper scripts (data archive, abstract docx)
└── output/                   # Generated reports — one timestamped subfolder per run
```

## Output Documents (per run)

Each invocation of `run_analysis.py` produces a single self-contained folder
`output/run_<YYYYMMDD_HHMMSS>/` containing:

| File | Content |
|---|---|
| `analysis_report.html` | Interactive HTML (legacy quick-look) |
| `methods_document.html` | Methods supplement |
| `Full_Findings_Report.html` | Cross-strata view of every finding |
| `Comprehensive_Analysis.html` | JNS-format comprehensive HTML |
| `Comprehensive_Analysis.docx` | JNS-format comprehensive DOCX |
| `GLP1_JNS_Analysis.html` | JNS publication HTML |
| `GLP1_JNS_Analysis.docx` | JNS publication DOCX |
| `Methods_Section_JNS.docx` | JNS-format methods section |
| `CNS_2026_Abstract.docx` | CNS 2026 abstract (≤300 words) |
| `figures/` | All publication figures (PNG + interactive HTML) |

## Installation

```bash
git clone https://github.com/pangal-nsgy/GLP1-Craniotomy-Analysis.git
cd GLP1-Craniotomy-Analysis

python3 -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

The analysis expects the seven AES-encrypted Cosmos xlsx exports plus the
password to decrypt them. Set the path and password via environment
variables:

```bash
export GLP1_DATA_PATH="/path/to/GLP-1 Craniotomy"
export GLP1_DATA_PASSWORD="..."   # request from corresponding author
python3 run_analysis.py --verbose
```

…or pass them on the command line:

```bash
python3 run_analysis.py \
    --data-path "/path/to/GLP-1 Craniotomy" \
    --password "..." \
    --verbose
```

See `METHODS.md` for the complete step-by-step walkthrough (decrypt → load →
statistics → reports), with every numeric result traced back to its source
library function (`scipy.stats.chi2_contingency`,
`statsmodels.stats.contingency_tables.Table2x2`,
`statsmodels.stats.proportion.confint_proportions_2indep`).

## Headline Results (this run)

| Outcome | GLP-1 events / N | Non-GLP-1 events / N | OR (95% CI) | p |
|---|---|---|---|---|
| Death within 90 days | 15 / 917 | 4,446 / 64,817 | **0.23** | <0.0001 |
| Pneumonia / Atelectasis | 30 / 917 | 5,704 / 64,817 | **0.35** | <0.0001 |
| Sepsis | 14 / 917 | 3,666 / 64,817 | **0.26** | <0.0001 |
| Venous Thromboembolism (VTE) | 61 / 917 | 6,055 / 64,817 | **0.69** | 0.005 |
| Bowel Obstruction | 5 / 917 | 117 / 64,817 | **3.03** | 0.029 |
| Wound Infection / CSF Leak | 24 / 917 | 1,943 / 64,817 | 0.87 | NS |
| Catheter-Associated UTI (CAUTI) | ≤10 / 917 | 289 / 64,817 | — | NS |

Full point estimates, 95% CIs, BMI-stratified breakdowns, T2DM-stratified
breakdowns, and Mantel-Haenszel pooled effects are in the timestamped
`output/run_*` folder.

## Statistical Methods

### Primary 2×2 analysis (every outcome)

| Statistic | Library function |
|---|---|
| Pearson chi-square (no Yates) | `scipy.stats.chi2_contingency(correction=False)` |
| Fisher's exact (small cells) | `scipy.stats.fisher_exact` |
| Odds ratio + 95% CI | `statsmodels.stats.contingency_tables.Table2x2.oddsratio[_confint]` |
| Relative risk + 95% CI | `Table2x2.riskratio[_confint]` |
| Risk difference + 95% CI | `statsmodels.stats.proportion.confint_proportions_2indep(method='wald')` |
| Mantel-Haenszel pooled OR + heterogeneity test (T2DM-stratified) | `statsmodels.stats.contingency_tables.StratifiedTable` |

NNT (number needed to treat / harm) is the only locally-defined quantity:
`1 / |risk_difference|`, sign-flipped when the effect is harmful.

### Stratified analyses

Every outcome is re-analyzed within each BMI bucket (`underweight`, `normal`,
`overweight`, `obese`) and within each T2DM stratum (`+T2DM`, `No T2DM`). The
within-stratum comparison is the key falsification test for BMI- and
T2DM-driven confounding — any effect that disappears within strata is
explained by case-mix.

## Data

The seven craniotomy-cohort Cosmos exports are bundled into a single
AES-256-encrypted zip and committed at `data/craniotomy_glp1_cosmos.zip`. The
password is the same as the original Cosmos export and is **not** committed
anywhere in this repo — request it from the corresponding author. See
`data/README.md` for extraction instructions and
`scripts/build_data_archive.py` to regenerate the archive from fresh Cosmos
exports.

- All data is de-identified per Cosmos / HIPAA requirements.
- Raw `.xlsx` exports are excluded from git via `.gitignore`.

## Requirements

- Python 3.9+
- See `requirements.txt` for package dependencies.

## Authors

- Dhiraj Pangal, MD
- Stanford University School of Medicine

## License

This project is for academic research purposes. Please contact the authors
for collaboration or data access requests.

## Changelog

### v0.1.0 (2026-05-22)

- Initial craniotomy port of the cervical-spine pipeline.
- Updated `OUTCOME_FILE_MAP` for the seven craniotomy Cosmos exports.
- Generalized BMI-baseline computation to derive cohort denominators from
  the loaded outcomes (no hardcoded cervical values).
- Cleared cervical-specific narrative from report templates; key-findings
  narrative is now generated from results at runtime.
