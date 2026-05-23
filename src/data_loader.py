"""
Data Loader Module for GLP-1 Craniotomy Analysis

This module handles loading and parsing encrypted Excel files exported from
the Epic Cosmos platform for the cranial cohort.

Craniotomy-export layout (differs from prior lumbar export):
    - Rows 0-8: Metadata (session ID, data model, date range, cohort filter, etc.)
    - Row 11: Column headers — outcome event column, no-event column, total column
    - Rows 13-30: GLP-1 group (Anti-Obesity), broken down by BMI bucket × T2DM
        * Each BMI bucket has 3 sub-rows: +T2DM, No T2DM, bucket Total
        * BMI buckets: <18.5, 18.5-25, 25-30, 30+, "No value" (missing)
        * Rows 28-30 are GLP-1 grand totals (across BMI), still split by T2DM
    - Rows 31-48: No-GLP-1 group, identical structure
    - Rows 49-66: Combined total (both groups)

Counts column layout:
    - Most files have 6 columns (col 3=event, col 4=no-event, col 5=total)
    - Death-90d file has 5 columns (col 3=event, col 4=total) — no "no-event" col

Functions:
    load_single_outcome: Load and parse a single outcome Excel file
    load_all_outcomes:   Load all outcome files from a directory
"""

import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field

import msoffcrypto
import pandas as pd
import numpy as np


# =============================================================================
# Data Class
# =============================================================================

@dataclass
class OutcomeData:
    """Container for a single outcome's GLP-1 vs non-GLP-1 counts."""
    name: str
    filename: str
    glp1_events: int
    glp1_total: int
    non_glp1_events: int
    non_glp1_total: int
    by_bmi: Dict[str, Dict[str, int]]
    by_t2dm: Dict[str, Dict[str, int]] = field(default_factory=dict)
    metadata: Dict[str, str] = field(default_factory=dict)

    @property
    def glp1_rate(self) -> float:
        if self.glp1_total == 0:
            return 0.0
        return (self.glp1_events / self.glp1_total) * 100

    @property
    def non_glp1_rate(self) -> float:
        if self.non_glp1_total == 0:
            return 0.0
        return (self.non_glp1_events / self.non_glp1_total) * 100

    def get_contingency_table(self) -> np.ndarray:
        return np.array([
            [self.glp1_events, self.glp1_total - self.glp1_events],
            [self.non_glp1_events, self.non_glp1_total - self.non_glp1_events]
        ])


# =============================================================================
# BMI Categories
# =============================================================================

BMI_CATEGORIES = {
    'underweight': 'Less than 18.5',
    'normal': '≥ 18.5 and < 25.0',
    'overweight': '≥ 25.0 and < 30.0',
    'obese': '30.0 or more',
    'missing': 'No value',
}

BMI_LABEL_TO_KEY = {
    'Less than 18.5': 'underweight',
    '≥ 18.5 and < 25.0': 'normal',
    '≥ 25.0 and < 30.0': 'overweight',
    '30.0 or more': 'obese',
    'No value': 'missing',
}


# =============================================================================
# Outcome File Map (craniotomy filenames → publication-ready names)
# =============================================================================

OUTCOME_FILE_MAP = {
    'GLP Crani Death.xlsx': 'Death within 90 days',
    'GLP Crani VTE.xlsx': 'Venous Thromboembolism (VTE)',
    'GLP Crani Sepsis.xlsx': 'Sepsis',
    'GLP Crani Wound&#x3a;CSF Leak.xlsx': 'Wound Infection / CSF Leak',
    'GLP Crani Wound:CSF Leak.xlsx': 'Wound Infection / CSF Leak',
    'GLP Crani PNA.xlsx': 'Pneumonia/Atelectasis',
    'GLP Crani CAUTI.xlsx': 'Catheter-Associated UTI (CAUTI)',
    'GLP Crani Bowel.xlsx': 'Bowel Obstruction',
}


# =============================================================================
# Decryption
# =============================================================================

def decrypt_excel_file(file_path: Union[str, Path], password: str) -> io.BytesIO:
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    decrypted = io.BytesIO()
    with open(file_path, 'rb') as f:
        try:
            office_file = msoffcrypto.OfficeFile(f)
            office_file.load_key(password=password)
            office_file.decrypt(decrypted)
        except Exception as e:
            raise ValueError(f"Failed to decrypt {file_path.name}: {e}")
    decrypted.seek(0)
    return decrypted


# =============================================================================
# Parsing helpers
# =============================================================================

def _safe_int(value) -> int:
    """Convert cell value to int. Suppressed cells ('10 or fewer') → midpoint 5."""
    if pd.isna(value):
        return 0
    s = str(value).strip()
    if s in ('10 or fewer', '<10', '≤10'):
        return 5
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def _detect_columns(df: pd.DataFrame) -> Tuple[int, int]:
    """
    Detect which columns hold the event count and the total count.

    Most craniotomy files: 6 cols → event=3, total=5 (col 4 = no-event count).
    Death-90d file:      5 cols → event=3, total=4 (no "no-event" column).
    """
    n_cols = df.shape[1]
    if n_cols >= 6:
        return 3, 5
    elif n_cols == 5:
        return 3, 4
    else:
        raise ValueError(f"Unexpected column count {n_cols}; cannot locate event/total columns")


def _find_group_total_row(df: pd.DataFrame, group_label_substr: str) -> Optional[int]:
    """
    Find the row index that holds the across-BMI / across-T2DM grand total
    for a given group (GLP-1 or non-GLP-1).

    Cosmos layout (group_label_substr lives only on the +T2DM sub-row):
        row N:    col1 = "Total: ...<group_label>..."   col2 = "+T2DM"
        row N+1:  col1 = NaN                            col2 = "No T2DM"
        row N+2:  col1 = NaN                            col2 = "Total: ...Total* bucket..."  ← grand total
    """
    for idx in range(11, len(df)):
        col1 = str(df.iloc[idx, 1]) if pd.notna(df.iloc[idx, 1]) else ''
        if col1.startswith('Total:') and group_label_substr in col1:
            grand = idx + 2
            if grand < len(df):
                col2_grand = str(df.iloc[grand, 2]) if pd.notna(df.iloc[grand, 2]) else ''
                if col2_grand.startswith('Total:'):
                    return grand
    return None


def _find_bmi_total_rows(df: pd.DataFrame, group_start_row: int,
                         group_end_row: int) -> Dict[str, int]:
    """
    For a group's row block [group_start_row, group_end_row), return a map of
    BMI key → row index of that bucket's "Total" sub-row.

    Cosmos craniotomy layout:
        - Col 1 carries the BMI label only on the +T2DM sub-row of each bucket
          (e.g. "Less than 18.5"); on the No-T2DM and bucket-total rows col 1 is NaN.
        - Bucket-total rows have col 2 starting with "Total: ...<BMI label> bucket...".
        - The final group-total row has col 2 starting with "Total: ...Total* bucket..."
          and must NOT be treated as a BMI bucket — we exclude it explicitly.
    """
    bmi_rows: Dict[str, int] = {}
    current_bmi_key: Optional[str] = None
    for idx in range(group_start_row, min(group_end_row, len(df))):
        col1 = str(df.iloc[idx, 1]) if pd.notna(df.iloc[idx, 1]) else ''
        col2 = str(df.iloc[idx, 2]) if pd.notna(df.iloc[idx, 2]) else ''

        # New BMI bucket starts when col 1 carries an exact BMI label
        for label, key in BMI_LABEL_TO_KEY.items():
            if col1.strip() == label:
                current_bmi_key = key
                break

        # Bucket-total sub-row lives in col 2; reject the across-BMI grand total
        if (current_bmi_key
                and col2.startswith('Total:')
                and 'bucket' in col2
                and 'Total*' not in col2):
            bmi_rows[current_bmi_key] = idx
    return bmi_rows


def _find_group_t2dm_rows(df: pd.DataFrame, group_total_row: int) -> Dict[str, int]:
    """
    Given a group's grand-total row (which is the 'Total' inner sub-row),
    walk backwards 1 and 2 rows to find the +T2DM and No-T2DM sub-rows.

    Layout: ... | +T2DM (row-2) | No T2DM (row-1) | Total (row)
    """
    out: Dict[str, int] = {}
    if group_total_row - 2 >= 0:
        col2 = str(df.iloc[group_total_row - 2, 2]) if pd.notna(df.iloc[group_total_row - 2, 2]) else ''
        if col2.strip().startswith('+T2DM'):
            out['t2dm_yes'] = group_total_row - 2
    if group_total_row - 1 >= 0:
        col2 = str(df.iloc[group_total_row - 1, 2]) if pd.notna(df.iloc[group_total_row - 1, 2]) else ''
        if col2.strip().startswith('No T2DM'):
            out['t2dm_no'] = group_total_row - 1
    return out


# =============================================================================
# Core parser
# =============================================================================

def parse_outcome_excel(df: pd.DataFrame, filename: str) -> OutcomeData:
    """Parse a craniotomy-cohort Cosmos export into a structured OutcomeData."""

    metadata: Dict[str, str] = {}
    for idx in range(min(9, len(df))):
        key = str(df.iloc[idx, 0]) if pd.notna(df.iloc[idx, 0]) else ''
        val = str(df.iloc[idx, 1]) if df.shape[1] > 1 and pd.notna(df.iloc[idx, 1]) else ''
        if key and val and key != 'nan':
            metadata[key.strip()] = val.strip()

    outcome_name = OUTCOME_FILE_MAP.get(filename, filename.replace('.xlsx', ''))
    event_col, total_col = _detect_columns(df)

    glp1_total_row = _find_group_total_row(df, 'Anti-Obesity')
    non_glp1_total_row = _find_group_total_row(df, 'No GLP1')

    if glp1_total_row is None or non_glp1_total_row is None:
        raise ValueError(
            f"{filename}: could not locate group total rows "
            f"(glp1={glp1_total_row}, non_glp1={non_glp1_total_row})"
        )

    glp1_block = (13, glp1_total_row + 1)
    non_glp1_block = (glp1_total_row + 1, non_glp1_total_row + 1)

    glp1_events = _safe_int(df.iloc[glp1_total_row, event_col])
    glp1_total = _safe_int(df.iloc[glp1_total_row, total_col])
    non_glp1_events = _safe_int(df.iloc[non_glp1_total_row, event_col])
    non_glp1_total = _safe_int(df.iloc[non_glp1_total_row, total_col])

    glp1_bmi_rows = _find_bmi_total_rows(df, *glp1_block)
    non_glp1_bmi_rows = _find_bmi_total_rows(df, *non_glp1_block)

    by_bmi: Dict[str, Dict[str, int]] = {}
    for key in BMI_LABEL_TO_KEY.values():
        g_row = glp1_bmi_rows.get(key)
        ng_row = non_glp1_bmi_rows.get(key)
        by_bmi[key] = {
            'glp1_events': _safe_int(df.iloc[g_row, event_col]) if g_row is not None else 0,
            'glp1_total': _safe_int(df.iloc[g_row, total_col]) if g_row is not None else 0,
            'non_glp1_events': _safe_int(df.iloc[ng_row, event_col]) if ng_row is not None else 0,
            'non_glp1_total': _safe_int(df.iloc[ng_row, total_col]) if ng_row is not None else 0,
        }

    glp1_t2dm = _find_group_t2dm_rows(df, glp1_total_row)
    non_glp1_t2dm = _find_group_t2dm_rows(df, non_glp1_total_row)
    by_t2dm: Dict[str, Dict[str, int]] = {}
    for key in ('t2dm_yes', 't2dm_no'):
        g_row = glp1_t2dm.get(key)
        ng_row = non_glp1_t2dm.get(key)
        by_t2dm[key] = {
            'glp1_events': _safe_int(df.iloc[g_row, event_col]) if g_row is not None else 0,
            'glp1_total': _safe_int(df.iloc[g_row, total_col]) if g_row is not None else 0,
            'non_glp1_events': _safe_int(df.iloc[ng_row, event_col]) if ng_row is not None else 0,
            'non_glp1_total': _safe_int(df.iloc[ng_row, total_col]) if ng_row is not None else 0,
        }

    return OutcomeData(
        name=outcome_name,
        filename=filename,
        glp1_events=glp1_events,
        glp1_total=glp1_total,
        non_glp1_events=non_glp1_events,
        non_glp1_total=non_glp1_total,
        by_bmi=by_bmi,
        by_t2dm=by_t2dm,
        metadata=metadata,
    )


def load_single_outcome(file_path: Union[str, Path], password: str) -> OutcomeData:
    file_path = Path(file_path)
    decrypted = decrypt_excel_file(file_path, password)

    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = pd.read_excel(decrypted, engine='openpyxl', header=None)

    return parse_outcome_excel(df, file_path.name)


def load_all_outcomes(data_dir: Union[str, Path], password: str) -> Dict[str, OutcomeData]:
    data_dir = Path(data_dir)
    outcomes: Dict[str, OutcomeData] = {}

    files = sorted(data_dir.glob('*.xlsx'))
    for file_path in files:
        if file_path.name.startswith('~$'):
            continue
        try:
            data = load_single_outcome(file_path, password)
            outcomes[data.name] = data
            print(f"  Loaded: {data.name}  "
                  f"(GLP-1 {data.glp1_events}/{data.glp1_total}, "
                  f"non-GLP-1 {data.non_glp1_events}/{data.non_glp1_total})")
        except Exception as e:
            print(f"  Warning: Failed to load {file_path.name}: {e}")

    return outcomes


def get_outcome_categories() -> Dict[str, List[str]]:
    """Return outcomes grouped by clinical category for organized reporting."""
    return {
        'Mortality': ['Death within 90 days'],
        'Cardiovascular': ['Venous Thromboembolism (VTE)'],
        'Infectious': [
            'Sepsis',
            'Wound Infection / CSF Leak',
            'Pneumonia/Atelectasis',
            'Catheter-Associated UTI (CAUTI)',
        ],
        'Gastrointestinal': ['Bowel Obstruction'],
    }


def build_bmi_baseline(outcomes: Dict[str, 'OutcomeData']) -> Dict[str, Dict]:
    """
    Build the BMI baseline table from any loaded outcome (cohort denominators
    are identical across outcome files in a Cosmos session). Returned shape
    matches the legacy ``BMI_BASELINE_DATA`` constant in the report generators.
    """
    if not outcomes:
        return {}
    any_o = next(iter(outcomes.values()))
    labels = {
        'underweight': 'Underweight (BMI < 18.5)',
        'normal': 'Normal (18.5-24.9)',
        'overweight': 'Overweight (25.0-29.9)',
        'obese': 'Obese (BMI ≥ 30)',
        'missing': 'Missing BMI',
    }
    out: Dict[str, Dict] = {}
    for key, label in labels.items():
        bucket = any_o.by_bmi.get(key, {})
        out[key] = {
            'glp1': bucket.get('glp1_total', 0),
            'non_glp1': bucket.get('non_glp1_total', 0),
            'label': label,
        }
    return out


if __name__ == '__main__':
    import sys
    if len(sys.argv) < 3:
        print("Usage: python data_loader.py <data_dir> <password>")
        sys.exit(1)
    outs = load_all_outcomes(sys.argv[1], sys.argv[2])
    print(f"\nLoaded {len(outs)} outcomes")
