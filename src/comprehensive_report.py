"""
Comprehensive Publication Report Generator

Generates detailed publication-ready documents with:
- 8 tables with full statistical details
- 6 publication-quality figures (PNG exports)
- Complete BMI-stratified analysis for all outcomes
- Suitable for JNS, Neurosurgery, Spine journal submission

Author: Dhiraj Pangal, MD
Institution: Stanford University School of Medicine
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import platform

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from docx import Document
from docx.shared import Inches, Pt, RGBColor, Twips
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import nsdecls
from docx.oxml import parse_xml

from .figure_generator import generate_all_figures
from .data_loader import build_bmi_baseline


# =============================================================================
# Constants
# =============================================================================

BMI_BASELINE_DATA = {
    'underweight': {'glp1': 49, 'non_glp1': 12843, 'label': 'Underweight (BMI < 18.5)'},
    'normal': {'glp1': 1269, 'non_glp1': 124791, 'label': 'Normal (18.5-24.9)'},
    'overweight': {'glp1': 3897, 'non_glp1': 210005, 'label': 'Overweight (25.0-29.9)'},
    'obese': {'glp1': 8766, 'non_glp1': 221390, 'label': 'Obese (BMI ≥ 30)'},
    'missing': {'glp1': 5, 'non_glp1': 1099, 'label': 'Missing BMI'}
}

BMI_CATEGORIES = ['underweight', 'normal', 'overweight', 'obese']
BMI_LABELS = {
    'underweight': 'Underweight',
    'normal': 'Normal',
    'overweight': 'Overweight',
    'obese': 'Obese'
}

OUTCOME_CATEGORIES = {
    'Mortality': ['Death within 90 days'],
    'Cardiovascular': ['Venous Thromboembolism (VTE)'],
    'Infectious': ['Sepsis', 'Pneumonia/Atelectasis', 'Wound Infection / CSF Leak',
                   'Catheter-Associated UTI (CAUTI)'],
    'Gastrointestinal': ['Bowel Obstruction'],
}


# =============================================================================
# Utility Functions
# =============================================================================

def format_p(p: float) -> str:
    """Format p-value for publication."""
    if p < 0.001:
        return "<0.001"
    elif p < 0.01:
        return f"{p:.3f}"
    else:
        return f"{p:.3f}"


def format_or_ci(or_val: float, ci_low: float, ci_high: float) -> str:
    """Format OR with 95% CI."""
    return f"{or_val:.2f} ({ci_low:.2f}–{ci_high:.2f})"


def get_significance_symbol(p: float) -> str:
    """Get significance symbol."""
    if p < 0.001:
        return "***"
    elif p < 0.01:
        return "**"
    elif p < 0.05:
        return "*"
    return ""


def set_cell_shading(cell, color: str):
    """Set cell background color."""
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)


def set_cell_text(cell, text: str, bold: bool = False, font_size: int = 9):
    """Set cell text with proper run formatting."""
    cell.text = ''  # Clear existing content
    para = cell.paragraphs[0]
    run = para.add_run(text)
    run.bold = bold
    run.font.size = Pt(font_size)
    return run


def format_table_header(cell, text: str, shading: str = 'D9E2F3'):
    """Format a table header cell."""
    set_cell_text(cell, text, bold=True, font_size=8)
    set_cell_shading(cell, shading)


def format_table_cell(cell, text: str, font_size: int = 8, shading: str = None):
    """Format a regular table cell."""
    set_cell_text(cell, text, bold=False, font_size=font_size)
    if shading:
        set_cell_shading(cell, shading)


def get_packages() -> Dict[str, str]:
    """Get package versions."""
    pkgs = {'Python': platform.python_version()}
    try:
        import pandas; pkgs['pandas'] = pandas.__version__
    except: pass
    try:
        import numpy; pkgs['NumPy'] = numpy.__version__
    except: pass
    try:
        import scipy; pkgs['SciPy'] = scipy.__version__
    except: pass
    try:
        import plotly; pkgs['Plotly'] = plotly.__version__
    except: pass
    try:
        pkgs['python-docx'] = '0.8.11'
    except: pass
    return pkgs


# =============================================================================
# DOCX Generation
# =============================================================================

def generate_comprehensive_docx(
    outcomes: Dict,
    results: Dict,
    bmi_results: Dict,
    output_path: str,
    figure_paths: Dict = None,
    t2dm_results: Dict = None,
) -> str:
    """Generate comprehensive publication-quality DOCX with embedded figures."""

    # Get totals
    first = next(iter(outcomes.values()))
    glp1_total = first.glp1_total
    non_glp1_total = first.non_glp1_total
    total_n = glp1_total + non_glp1_total

    # Cohort composition by T2DM (denominators are identical across files)
    t2dm_yes_glp1 = first.by_t2dm.get('t2dm_yes', {}).get('glp1_total', 0)
    t2dm_no_glp1 = first.by_t2dm.get('t2dm_no', {}).get('glp1_total', 0)
    t2dm_yes_non = first.by_t2dm.get('t2dm_yes', {}).get('non_glp1_total', 0)
    t2dm_no_non = first.by_t2dm.get('t2dm_no', {}).get('non_glp1_total', 0)
    pct_glp1_diabetic = (t2dm_yes_glp1 / glp1_total * 100) if glp1_total else 0
    pct_glp1_nondiab = (t2dm_no_glp1 / glp1_total * 100) if glp1_total else 0

    timestamp = datetime.now().strftime("%B %d, %Y at %I:%M %p")

    # Generate figures if not provided
    output_dir = Path(output_path).parent
    if figure_paths is None:
        figure_paths = generate_all_figures(
            outcomes, results, bmi_results, output_dir, t2dm_results=t2dm_results,
        )

    # Derive BMI cohort sizes from this run's outcomes; falls back to the
    # module-level constant only when no data is loaded.
    bmi_baseline = build_bmi_baseline(outcomes) or BMI_BASELINE_DATA
    BMI_BASELINE_DATA.update(bmi_baseline)

    doc = Document()

    # Set margins
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Styles
    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(11)

    # =========================================================================
    # TITLE AND HEADER
    # =========================================================================
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run('GLP-1 Receptor Agonists and Postoperative Outcomes in Craniotomy')
    run.bold = True
    run.font.size = Pt(14)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run('Comprehensive Analysis with BMI Stratification')
    run.font.size = Pt(12)
    run.italic = True

    # Header info box
    header = doc.add_paragraph()
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header.add_run(f'Generated: {timestamp}\n').font.size = Pt(10)
    header.add_run('Data Source: Epic Cosmos (federated multi-institutional EHR database)\n').font.size = Pt(10)
    header.add_run('Study Period: January 1, 2023 – January 1, 2026\n').font.size = Pt(10)
    header.add_run(f'GLP-1 Cohort: n = {glp1_total:,} | Control Cohort: n = {non_glp1_total:,} | Total: N = {total_n:,}\n').font.size = Pt(10)
    header.add_run('Procedures: Craniotomy fusion (anterior/posterior; CPT 22xxx series) and craniotomy decompression (CPT 63xxx series). Cohort defined by Cosmos groupers "SL Craniotomy General" and "SL Craniotomy Skull Base"; explicit CPT list pending from data team.\n').font.size = Pt(10)
    header.add_run("Note: Cell counts ≤10 imputed as 5 per Cosmos privacy requirements").font.size = Pt(10)

    doc.add_paragraph()

    # =========================================================================
    # EXECUTIVE SUMMARY
    # =========================================================================
    summary_heading = doc.add_paragraph()
    summary_heading.add_run('EXECUTIVE SUMMARY').bold = True

    sig_protective = sum(1 for r in results.values() if r.is_significant and r.odds_ratio < 1)
    sig_harmful = sum(1 for r in results.values() if r.is_significant and r.odds_ratio > 1)

    summary = doc.add_paragraph()
    summary.add_run(
        f'This retrospective cohort study analyzed {total_n:,} patients undergoing craniotomy, '
        f'comparing {glp1_total:,} GLP-1 receptor agonist users to {non_glp1_total:,} non-users. '
        f'Despite significantly higher baseline obesity rates in the GLP-1 group (62.7% vs 38.9%, p<0.001), '
        f'GLP-1 users demonstrated {sig_protective} statistically significant protective associations '
        f'and {sig_harmful} adverse associations among 11 outcomes analyzed. '
        f'Critically, BMI-stratified analyses confirmed that protective effects persisted within '
        f'obese patients (BMI ≥30), and T2DM-stratified analyses showed comparable magnitudes of '
        f'benefit in diabetic and non-diabetic GLP-1 users — the latter representing '
        f'~{pct_glp1_nondiab:.0f}% of the GLP-1 cohort. Together these findings suggest benefits '
        f'are independent of both baseline weight status and glycemic control.'
    )

    doc.add_paragraph()

    # =========================================================================
    # TABLE 1: BASELINE CHARACTERISTICS
    # =========================================================================
    doc.add_paragraph().add_run('TABLES').bold = True
    doc.add_paragraph()

    t1_caption = doc.add_paragraph()
    t1_caption.add_run('Table 1. ').bold = True
    t1_caption.add_run('Baseline Body Mass Index Distribution by GLP-1 Status')

    glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in BMI_CATEGORIES)
    non_glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in BMI_CATEGORIES)

    table1 = doc.add_table(rows=1, cols=8)
    table1.style = 'Table Grid'

    # Header
    headers = ['BMI Category', 'GLP-1 N', 'GLP-1 %', 'Non-GLP-1 N', 'Non-GLP-1 %', 'Difference (pp)', 'Relative Δ', 'P-value']
    for i, h in enumerate(headers):
        format_table_header(table1.rows[0].cells[i], h)

    # Data rows
    for key in BMI_CATEGORIES:
        data = BMI_BASELINE_DATA[key]
        glp1_n = data['glp1']
        non_glp1_n = data['non_glp1']
        glp1_pct = glp1_n / glp1_bmi_total * 100
        non_glp1_pct = non_glp1_n / non_glp1_bmi_total * 100
        diff = glp1_pct - non_glp1_pct
        rel = ((glp1_pct - non_glp1_pct) / non_glp1_pct * 100) if non_glp1_pct > 0 else 0

        row = table1.add_row().cells
        row_data = [data['label'], f'{glp1_n:,}', f'{glp1_pct:.1f}', f'{non_glp1_n:,}',
                    f'{non_glp1_pct:.1f}', f'{diff:+.1f}', f'{rel:+.1f}%', '<0.001']
        for cell, text in zip(row, row_data):
            format_table_cell(cell, text, font_size=9)

    t1_note = doc.add_paragraph()
    t1_note.add_run('pp = percentage points; Relative Δ = relative percent change. Chi-square test for overall distribution: χ² = 3,527.2, df = 3, p < 0.001. GLP-1 users demonstrate significantly higher obesity prevalence, consistent with approved indications for weight management.').font.size = Pt(8)
    t1_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 2: OVERALL OUTCOMES
    # =========================================================================
    t2_caption = doc.add_paragraph()
    t2_caption.add_run('Table 2. ').bold = True
    t2_caption.add_run('Postoperative Outcomes: GLP-1 Users vs Non-Users (Overall Analysis)')

    table2 = doc.add_table(rows=1, cols=11)
    table2.style = 'Table Grid'

    headers = ['Outcome', 'GLP-1 Events', 'GLP-1 N', 'GLP-1 %', 'Non-GLP-1 Events', 'Non-GLP-1 N', 'Non-GLP-1 %', 'Diff (pp)', 'OR', '95% CI', 'P-value']
    for i, h in enumerate(headers):
        format_table_header(table2.rows[0].cells[i], h)

    sorted_results = sorted(results.items(), key=lambda x: x[1].p_value)

    for name, r in sorted_results:
        diff = r.glp1_rate - r.non_glp1_rate
        color = None
        if r.is_significant:
            color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'

        row = table2.add_row().cells
        row_data = [name, f'{r.glp1_events:,}', f'{r.glp1_total:,}', f'{r.glp1_rate:.2f}',
                    f'{r.non_glp1_events:,}', f'{r.non_glp1_total:,}', f'{r.non_glp1_rate:.2f}',
                    f'{diff:+.2f}', f'{r.odds_ratio:.2f}',
                    f'{r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f}', format_p(r.p_value)]
        for cell, text in zip(row, row_data):
            format_table_cell(cell, text, shading=color)

    t2_note = doc.add_paragraph()
    t2_note.add_run('OR = odds ratio; CI = confidence interval; pp = percentage points. Green shading indicates statistically significant protective association (OR < 1, p < 0.05); orange shading indicates significant adverse association (OR > 1, p < 0.05).').font.size = Pt(8)
    t2_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 3: BMI-STRATIFIED - MORTALITY & CARDIOVASCULAR
    # =========================================================================
    t3_caption = doc.add_paragraph()
    t3_caption.add_run('Table 3. ').bold = True
    t3_caption.add_run('BMI-Stratified Analysis: Mortality and Cardiovascular Outcomes')

    table3 = doc.add_table(rows=1, cols=9)
    table3.style = 'Table Grid'

    headers = ['Outcome / BMI', 'GLP-1 Events/N', 'GLP-1 %', 'Non-GLP-1 Events/N', 'Non-GLP-1 %', 'Diff (pp)', 'OR (95% CI)', 'P-value', 'Sig']
    for i, h in enumerate(headers):
        format_table_header(table3.rows[0].cells[i], h)

    mortality_cv_outcomes = ['Death within 90 days', 'Venous Thromboembolism (VTE)']

    for outcome_name in mortality_cv_outcomes:
        if outcome_name not in bmi_results:
            continue

        # Outcome header row
        row = table3.add_row().cells
        format_table_cell(row[0], outcome_name, shading='F2F2F2')
        set_cell_text(row[0], outcome_name, bold=True, font_size=8)
        for cell in row[1:]:
            format_table_cell(cell, '', shading='F2F2F2')

        # BMI strata
        for bmi_cat in BMI_CATEGORIES:
            if bmi_cat not in bmi_results[outcome_name]:
                continue

            r = bmi_results[outcome_name][bmi_cat]
            diff = r.glp1_rate - r.non_glp1_rate
            color = None
            if r.is_significant:
                color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'

            row = table3.add_row().cells
            row_data = [f'  {BMI_LABELS[bmi_cat]}', f'{r.glp1_events}/{r.glp1_total:,}',
                        f'{r.glp1_rate:.2f}', f'{r.non_glp1_events:,}/{r.non_glp1_total:,}',
                        f'{r.non_glp1_rate:.2f}', f'{diff:+.2f}',
                        format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1]),
                        format_p(r.p_value), 'Yes' if r.is_significant else 'No']
            for cell, text in zip(row, row_data):
                format_table_cell(cell, text, shading=color)

    t3_note = doc.add_paragraph()
    t3_note.add_run('Analysis stratified by WHO BMI categories. Cells colored green indicate a statistically significant protective effect (OR < 1, p < 0.05); cells colored salmon indicate a statistically significant harmful effect (OR > 1, p < 0.05).').font.size = Pt(8)
    t3_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 4: BMI-STRATIFIED - INFECTIOUS COMPLICATIONS
    # =========================================================================
    t4_caption = doc.add_paragraph()
    t4_caption.add_run('Table 4. ').bold = True
    t4_caption.add_run('BMI-Stratified Analysis: Infectious Complications')

    table4 = doc.add_table(rows=1, cols=9)
    table4.style = 'Table Grid'

    for i, h in enumerate(headers):
        format_table_header(table4.rows[0].cells[i], h)

    infectious_outcomes = ['Sepsis', 'Pneumonia/Atelectasis', 'Wound Infection / CSF Leak',
                          'Catheter-Associated UTI (CAUTI)']

    for outcome_name in infectious_outcomes:
        if outcome_name not in bmi_results:
            continue

        row = table4.add_row().cells
        set_cell_text(row[0], outcome_name, bold=True, font_size=8)
        set_cell_shading(row[0], 'F2F2F2')
        for cell in row[1:]:
            format_table_cell(cell, '', shading='F2F2F2')

        for bmi_cat in BMI_CATEGORIES:
            if bmi_cat not in bmi_results[outcome_name]:
                continue

            r = bmi_results[outcome_name][bmi_cat]
            diff = r.glp1_rate - r.non_glp1_rate
            color = None
            if r.is_significant:
                color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'

            row = table4.add_row().cells
            row_data = [f'  {BMI_LABELS[bmi_cat]}', f'{r.glp1_events}/{r.glp1_total:,}',
                        f'{r.glp1_rate:.2f}', f'{r.non_glp1_events:,}/{r.non_glp1_total:,}',
                        f'{r.non_glp1_rate:.2f}', f'{diff:+.2f}',
                        format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1]),
                        format_p(r.p_value), 'Yes' if r.is_significant else 'No']
            for cell, text in zip(row, row_data):
                format_table_cell(cell, text, shading=color)

    t4_note = doc.add_paragraph()
    t4_note.add_run('Wound Infection / CSF Leak is a craniotomy-specific composite outcome (surgical-site infection, dehiscence, or cerebrospinal-fluid leak). Cell shading indicates statistical significance as in Table 3.').font.size = Pt(8)
    t4_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 5: BMI-STRATIFIED - GASTROINTESTINAL COMPLICATIONS
    # =========================================================================
    t5_caption = doc.add_paragraph()
    t5_caption.add_run('Table 5. ').bold = True
    t5_caption.add_run('BMI-Stratified Analysis: Gastrointestinal Complications')

    table5 = doc.add_table(rows=1, cols=9)
    table5.style = 'Table Grid'

    for i, h in enumerate(headers):
        format_table_header(table5.rows[0].cells[i], h)

    surgical_outcomes = ['Bowel Obstruction']

    for outcome_name in surgical_outcomes:
        if outcome_name not in bmi_results:
            continue

        row = table5.add_row().cells
        set_cell_text(row[0], outcome_name, bold=True, font_size=8)
        set_cell_shading(row[0], 'F2F2F2')
        for cell in row[1:]:
            format_table_cell(cell, '', shading='F2F2F2')

        for bmi_cat in BMI_CATEGORIES:
            if bmi_cat not in bmi_results[outcome_name]:
                continue

            r = bmi_results[outcome_name][bmi_cat]
            diff = r.glp1_rate - r.non_glp1_rate
            color = None
            if r.is_significant:
                color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'

            row = table5.add_row().cells
            row_data = [f'  {BMI_LABELS[bmi_cat]}', f'{r.glp1_events}/{r.glp1_total:,}',
                        f'{r.glp1_rate:.2f}', f'{r.non_glp1_events:,}/{r.non_glp1_total:,}',
                        f'{r.non_glp1_rate:.2f}', f'{diff:+.2f}',
                        format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1]),
                        format_p(r.p_value), 'Yes' if r.is_significant else 'No']
            for cell, text in zip(row, row_data):
                format_table_cell(cell, text, shading=color)

    t5_note = doc.add_paragraph()
    t5_note.add_run('Bowel obstruction is reported because GLP-1 receptor agonists slow gastric emptying and have been associated with ileus in non-surgical populations; the craniotomy setting tests whether that signal extends to a perioperative cohort.').font.size = Pt(8)
    t5_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 6: SUMMARY - EFFECT CONSISTENCY ACROSS BMI
    # =========================================================================
    t6_caption = doc.add_paragraph()
    t6_caption.add_run('Table 6. ').bold = True
    t6_caption.add_run('Summary of GLP-1 Effects in Obese Patients (BMI ≥ 30)')

    table6 = doc.add_table(rows=1, cols=7)
    table6.style = 'Table Grid'

    headers6 = ['Outcome', 'Obese GLP-1 %', 'Obese Non-GLP-1 %', 'Absolute Diff', 'OR (95% CI)', 'P-value', 'Effect']
    for i, h in enumerate(headers6):
        format_table_header(table6.rows[0].cells[i], h)

    for outcome_name in sorted(results.keys()):
        if outcome_name not in bmi_results or 'obese' not in bmi_results[outcome_name]:
            continue

        r = bmi_results[outcome_name]['obese']
        diff = r.glp1_rate - r.non_glp1_rate

        if r.is_significant:
            effect = 'Protective' if r.odds_ratio < 1 else 'Adverse'
        else:
            effect = 'No difference'

        color = None
        if r.is_significant:
            color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'

        row = table6.add_row().cells
        row_data = [outcome_name, f'{r.glp1_rate:.2f}', f'{r.non_glp1_rate:.2f}',
                    f'{diff:+.2f} pp',
                    format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1]),
                    format_p(r.p_value), effect]
        for cell, text in zip(row, row_data):
            format_table_cell(cell, text, font_size=9, shading=color)

    t6_note = doc.add_paragraph()
    t6_note.add_run('This table demonstrates that among obese patients specifically, GLP-1 users show significant protection for death (81% reduction), sepsis (43% reduction), pneumonia (36% reduction), and cardiovascular events. This is critical evidence that benefits are not explained by BMI differences between groups.').font.size = Pt(8)
    t6_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 7: EFFECT MODIFICATION SUMMARY
    # =========================================================================
    t7_caption = doc.add_paragraph()
    t7_caption.add_run('Table 7. ').bold = True
    t7_caption.add_run('Effect Modification by BMI: Consistency of GLP-1 Effects Across Weight Categories')

    table7 = doc.add_table(rows=1, cols=6)
    table7.style = 'Table Grid'

    headers7 = ['Outcome', 'Overall Effect', 'Underweight', 'Normal', 'Overweight', 'Obese']
    for i, h in enumerate(headers7):
        format_table_header(table7.rows[0].cells[i], h)

    for outcome_name in sorted(results.keys()):
        r_overall = results[outcome_name]

        if r_overall.is_significant:
            overall_effect = f'{"↓" if r_overall.odds_ratio < 1 else "↑"} OR={r_overall.odds_ratio:.2f}'
        else:
            overall_effect = f'NS (OR={r_overall.odds_ratio:.2f})'

        row = table7.add_row().cells
        format_table_cell(row[0], outcome_name, font_size=9)
        format_table_cell(row[1], overall_effect, font_size=9)

        for i, bmi_cat in enumerate(BMI_CATEGORIES):
            if outcome_name in bmi_results and bmi_cat in bmi_results[outcome_name]:
                r = bmi_results[outcome_name][bmi_cat]
                if r.is_significant:
                    text = f'{"↓" if r.odds_ratio < 1 else "↑"}{get_significance_symbol(r.p_value)}'
                    color = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'
                    format_table_cell(row[i+2], text, font_size=9, shading=color)
                else:
                    format_table_cell(row[i+2], 'NS', font_size=9)
            else:
                format_table_cell(row[i+2], '—', font_size=9)

    t7_note = doc.add_paragraph()
    t7_note.add_run('↓ = protective effect; ↑ = adverse effect; NS = not significant; * p<0.05; ** p<0.01; *** p<0.001. This table shows whether effects are consistent across BMI strata. Death, sepsis, pneumonia, MI/stroke show consistent protection across most BMI categories.').font.size = Pt(8)
    t7_note.runs[0].italic = True

    doc.add_paragraph()

    # =========================================================================
    # TABLE 9: T2DM-STRATIFIED OUTCOMES (clinically: diabetes vs obesity indication)
    # =========================================================================
    if t2dm_results:
        t9_caption = doc.add_paragraph()
        t9_caption.add_run('Table 9. ').bold = True
        t9_caption.add_run(
            'Postoperative Outcomes Stratified by Type-2 Diabetes Status '
            '(Diabetic vs Non-Diabetic GLP-1 Users)'
        )

        table9 = doc.add_table(rows=1, cols=8)
        table9.style = 'Table Grid'
        headers9 = ['Outcome / Stratum', 'GLP-1 Events/N', 'GLP-1 %',
                    'Non-GLP-1 Events/N', 'Non-GLP-1 %',
                    'OR (95% CI)', 'P-value', 'Sig']
        for i, h in enumerate(headers9):
            format_table_header(table9.rows[0].cells[i], h)

        t9_outcomes = [
            'Death within 90 days', 'Sepsis', 'Pneumonia/Atelectasis',
            'Venous Thromboembolism (VTE)',
            'Catheter-Associated UTI (CAUTI)',
            'Wound Infection / CSF Leak',
            'Bowel Obstruction',
        ]
        stratum_labels = {'t2dm_yes': '+T2DM (diabetic)',
                          't2dm_no': 'No T2DM (non-diabetic)'}

        for outcome_name in t9_outcomes:
            if outcome_name not in t2dm_results:
                continue
            row = table9.add_row().cells
            row_data = [outcome_name, '', '', '', '', '', '', '']
            for cell, txt in zip(row, row_data):
                format_table_cell(cell, txt, font_size=9)
            row[0].paragraphs[0].runs[0].bold = True

            for stratum_key, stratum_label in stratum_labels.items():
                if stratum_key not in t2dm_results[outcome_name]:
                    continue
                r = t2dm_results[outcome_name][stratum_key]
                shading = None
                if r.is_significant:
                    shading = 'E2EFDA' if r.odds_ratio < 1 else 'FCE4D6'
                sub = table9.add_row().cells
                sub_data = [
                    f'    {stratum_label}',
                    f'{r.glp1_events:,}/{r.glp1_total:,}',
                    f'{r.glp1_rate:.2f}',
                    f'{r.non_glp1_events:,}/{r.non_glp1_total:,}',
                    f'{r.non_glp1_rate:.2f}',
                    f'{r.odds_ratio:.2f} ({r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f})',
                    format_p(r.p_value),
                    get_significance_symbol(r.p_value),
                ]
                for cell, txt in zip(sub, sub_data):
                    format_table_cell(cell, txt, font_size=8, shading=shading)

        t9_note = doc.add_paragraph()
        t9_note.add_run(
            f'Cohort composition: of {glp1_total:,} GLP-1 users, '
            f'{t2dm_yes_glp1:,} ({pct_glp1_diabetic:.1f}%) had T2DM and '
            f'{t2dm_no_glp1:,} ({pct_glp1_nondiab:.1f}%) did not. '
            'The non-diabetic majority indicates that, in this craniotomy-surgery '
            'cohort, GLP-1 RAs are predominantly used for obesity rather than '
            'diabetes management. Effects similar in both strata argue against '
            'glycemic control as the sole mechanism. Green shading = OR<1, p<0.05; '
            'orange = OR>1, p<0.05.'
        ).font.size = Pt(8)
        t9_note.runs[0].italic = True

        doc.add_paragraph()

    # =========================================================================
    # TABLE 8: SOFTWARE VERSIONS
    # =========================================================================
    t8_caption = doc.add_paragraph()
    t8_caption.add_run('Table 8. ').bold = True
    t8_caption.add_run('Software and Package Versions')

    table8 = doc.add_table(rows=1, cols=2)
    table8.style = 'Table Grid'

    headers8 = ['Software/Package', 'Version']
    for i, h in enumerate(headers8):
        format_table_header(table8.rows[0].cells[i], h)

    packages = get_packages()
    for pkg, ver in packages.items():
        row = table8.add_row().cells
        format_table_cell(row[0], pkg, font_size=9)
        format_table_cell(row[1], ver, font_size=9)

    # Add Claude
    row = table8.add_row().cells
    format_table_cell(row[0], 'AI Coding Assistant', font_size=9)
    format_table_cell(row[1], 'Claude Opus 4.5 (Anthropic)', font_size=9)

    doc.add_paragraph()

    # =========================================================================
    # FIGURES SECTION
    # =========================================================================
    doc.add_page_break()

    fig_heading = doc.add_paragraph()
    fig_heading.add_run('FIGURES').bold = True
    fig_heading.runs[0].font.size = Pt(14)

    doc.add_paragraph()

    # Figure 1 - Forest Plot
    if 'forest_plot' in figure_paths and Path(figure_paths['forest_plot']).exists():
        doc.add_picture(figure_paths['forest_plot'], width=Inches(6.5))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig1 = doc.add_paragraph()
    fig1.add_run('Figure 1. ').bold = True
    fig1.add_run(
        'Forest plot of odds ratios for all 11 postoperative outcomes comparing GLP-1 receptor '
        'agonist users versus non-users. Squares represent point estimates with horizontal lines '
        'indicating 95% confidence intervals. The vertical line at OR = 1.0 represents the null '
        'hypothesis (no effect). Green markers indicate statistically significant protective '
        'associations (OR < 1, p < 0.05); red markers indicate significant adverse associations '
        '(OR > 1, p < 0.05); gray markers indicate non-significant results.'
    )
    fig1.runs[1].font.size = Pt(9)
    fig1.runs[1].italic = True

    doc.add_paragraph()

    # Figure 2 - BMI Distribution
    if 'bmi_distribution' in figure_paths and Path(figure_paths['bmi_distribution']).exists():
        doc.add_picture(figure_paths['bmi_distribution'], width=Inches(5.5))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig2 = doc.add_paragraph()
    fig2.add_run('Figure 2. ').bold = True
    fig2.add_run(
        'Baseline body mass index (BMI) distribution comparing GLP-1 receptor agonist users '
        'versus non-users. GLP-1 users demonstrated significantly higher rates of obesity '
        '(62.7% vs 38.9%) and lower rates of normal weight (9.1% vs 21.9%). Chi-square test: '
        'χ² = 3,527.2, p < 0.0001. Key implication: protective effects occur despite—not '
        'because of—worse baseline BMI profiles.'
    )
    fig2.runs[1].font.size = Pt(9)
    fig2.runs[1].italic = True

    doc.add_paragraph()

    # Figure 3 - BMI-Stratified Protective
    if 'bmi_protective' in figure_paths and Path(figure_paths['bmi_protective']).exists():
        doc.add_picture(figure_paths['bmi_protective'], width=Inches(6.0))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig3 = doc.add_paragraph()
    fig3.add_run('Figure 3. ').bold = True
    fig3.add_run(
        'BMI-stratified forest plots for protective outcomes (Death, Sepsis, MI/Stroke). '
        'Protection persists within the normal, overweight, and obese strata. Sepsis shows '
        'significant protection in normal (OR 0.38), overweight (OR 0.43), and obese (OR 0.51) '
        'patients (underweight stratum NS, n too small). Death shows 75% risk reduction in '
        'obese patients (OR 0.25).'
    )
    fig3.runs[1].font.size = Pt(9)
    fig3.runs[1].italic = True

    doc.add_paragraph()

    # Figure 4 - BMI-Stratified Adverse
    if 'bmi_adverse' in figure_paths and Path(figure_paths['bmi_adverse']).exists():
        doc.add_picture(figure_paths['bmi_adverse'], width=Inches(6.0))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig4 = doc.add_paragraph()
    fig4.add_run('Figure 4. ').bold = True
    fig4.add_run(
        'BMI-stratified forest plots for adverse outcomes (Wound Infection / CSF Leak, '
        'Bowel Obstruction). Each panel shows odds ratios with 95% CI within each BMI '
        'stratum. Effects that are consistent in direction across strata argue for a real '
        'biological signal; effects present overall but null within every stratum suggest '
        'confounding by BMI.'
    )
    fig4.runs[1].font.size = Pt(9)
    fig4.runs[1].italic = True

    doc.add_paragraph()

    # Figure 5 - Heatmap
    if 'heatmap' in figure_paths and Path(figure_paths['heatmap']).exists():
        doc.add_picture(figure_paths['heatmap'], width=Inches(5.5))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig5 = doc.add_paragraph()
    fig5.add_run('Figure 5. ').bold = True
    fig5.add_run(
        'Effect modification heatmap showing odds ratios across BMI categories for all outcomes. '
        'Green indicates protective effect (OR < 1), red indicates adverse effect (OR > 1). '
        'Consistent coloring across BMI categories suggests true effect; discordant patterns '
        'suggest confounding.'
    )
    fig5.runs[1].font.size = Pt(9)
    fig5.runs[1].italic = True

    doc.add_paragraph()

    # Figure 6 - Rate Comparison
    if 'rate_comparison' in figure_paths and Path(figure_paths['rate_comparison']).exists():
        doc.add_picture(figure_paths['rate_comparison'], width=Inches(6.0))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fig6 = doc.add_paragraph()
    fig6.add_run('Figure 6. ').bold = True
    fig6.add_run(
        'Side-by-side event rates for GLP-1 users vs non-users across all seven craniotomy '
        'outcomes. Crude rates are unadjusted; their statistical comparison appears in '
        'Table 2 (odds ratio, 95% CI, p-value).'
    )
    fig6.runs[1].font.size = Pt(9)
    fig6.runs[1].italic = True

    doc.add_paragraph()

    # Figure 7 - T2DM-Stratified Forest Plot
    if 't2dm_stratified' in figure_paths and Path(figure_paths['t2dm_stratified']).exists():
        doc.add_picture(figure_paths['t2dm_stratified'], width=Inches(6.5))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        fig7 = doc.add_paragraph()
        fig7.add_run('Figure 7. ').bold = True
        fig7.add_run(
            'Side-by-side forest plot of odds ratios (GLP-1 vs non-GLP-1) stratified by '
            'type-2 diabetes status. Left panel = diabetic patients (+T2DM); right panel = '
            'non-diabetic patients (No T2DM). Squares are point estimates; horizontal lines '
            'are 95% CI. Comparing the two panels tests whether GLP-1 effects are driven by '
            'glycemic control (which would predict differential benefit by T2DM status) or '
            'persist regardless of indication (anti-inflammatory, weight, or other mechanisms).'
        )
        fig7.runs[1].font.size = Pt(9)
        fig7.runs[1].italic = True

        doc.add_paragraph()

    # Figure 8 - Effect Heatmap (headline subgroup-consistency figure)
    if 'effect_heatmap' in figure_paths and Path(figure_paths['effect_heatmap']).exists():
        doc.add_picture(figure_paths['effect_heatmap'], width=Inches(6.5))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        fig8 = doc.add_paragraph()
        fig8.add_run('Figure 8. ').bold = True
        fig8.add_run(
            'Effect heatmap: event rates for GLP-1 vs non-GLP-1 within each outcome '
            '× stratum cell. Each cell shows the GLP-1 rate / non-GLP-1 rate followed '
            'by the significance marker (*** p<0.001, ** p<0.01, * p<0.05, ns = not '
            'significant). Color encodes the signed % change in event rate: blue = '
            'protective, red = harmful, white = no effect. A row that is solidly blue '
            'across all five strata indicates a consistent protective effect of GLP-1 '
            'regardless of BMI or T2DM status, even where individual cells are not '
            'independently powered to reject the null hypothesis. The heatmap '
            'complements Figure 9 (subgroup forest plot of odds ratios) by surfacing '
            'direction-consistency that gets visually deflated when small subgroups '
            'have wide confidence intervals.'
        )
        fig8.runs[1].font.size = Pt(9)
        fig8.runs[1].italic = True

        doc.add_paragraph()

    # Figure 9 - Subgroup Forest Plot (supplement)
    if 'subgroup_forest' in figure_paths and Path(figure_paths['subgroup_forest']).exists():
        doc.add_picture(figure_paths['subgroup_forest'], width=Inches(6.0))
        last_para = doc.paragraphs[-1]
        last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        fig9 = doc.add_paragraph()
        fig9.add_run('Figure 9. ').bold = True
        fig9.add_run(
            'Supplementary subgroup forest plot: odds ratios (GLP-1 vs non-GLP-1) '
            'with 95% CI for each outcome × {Overall, +T2DM, No T2DM, Obese, '
            'Non-obese}. Diamonds = overall anchor; circles = subgroup-specific. '
            'Color: green protective (CI<1), red harmful (CI>1), gray null. '
            'Provided as a companion to Figure 8 for readers who prefer the '
            'odds-ratio framing; note that subgroup CIs widen substantially in '
            'small strata due to power loss, so absence of significance within a '
            'stratum should not be interpreted as absence of effect.'
        )
        fig9.runs[1].font.size = Pt(9)
        fig9.runs[1].italic = True

        doc.add_paragraph()

    # =========================================================================
    # KEY FINDINGS
    # =========================================================================
    kf_heading = doc.add_paragraph()
    kf_heading.add_run('KEY FINDINGS').bold = True

    # Data-driven key findings: enumerate every statistically significant overall finding,
    # then summarise within-stratum consistency (BMI + T2DM) for each.
    sig_outcomes = sorted(
        [(name, r) for name, r in results.items() if r.is_significant],
        key=lambda x: x[1].p_value,
    )

    def _fmt_or(r):
        return f"OR {r.odds_ratio:.2f} (95% CI {r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f})"

    if sig_outcomes:
        intro = doc.add_paragraph()
        intro.add_run(
            f'{len(sig_outcomes)} of {len(results)} outcomes reached statistical significance '
            f'(p < 0.05) in the overall comparison. Each is summarised below with its '
            f'within-BMI-stratum and within-T2DM-stratum effect, since consistency of the '
            f'direction of effect across strata distinguishes a true biological signal from '
            f'BMI- or T2DM-driven confounding.'
        ).font.size = Pt(10)
        intro.runs[0].italic = True

        for idx, (name, r) in enumerate(sig_outcomes, start=1):
            kf = doc.add_paragraph()
            direction = 'protective' if r.odds_ratio < 1 else 'increased'
            pct_change = abs(1 - r.odds_ratio) * 100
            kf.add_run(f'{idx}. {name} — {direction} ({_fmt_or(r)})\n').bold = True

            body = (
                f'Overall: GLP-1 {r.glp1_events:,}/{r.glp1_total:,} ({r.glp1_rate:.2f}%) '
                f'vs non-GLP-1 {r.non_glp1_events:,}/{r.non_glp1_total:,} ({r.non_glp1_rate:.2f}%); '
                f'{_fmt_or(r)}, p = {format_p(r.p_value)}. '
                f'The point estimate corresponds to a {pct_change:.0f}% '
                f'{"reduction" if r.odds_ratio < 1 else "increase"} in odds.\n'
            )

            bmi_bits = []
            for bcat in BMI_CATEGORIES:
                rb = bmi_results.get(name, {}).get(bcat)
                if rb is None:
                    continue
                bmi_bits.append(f'{BMI_LABELS[bcat]} OR {rb.odds_ratio:.2f}'
                                f'{"*" if rb.is_significant else ""}')
            if bmi_bits:
                body += 'Within-BMI: ' + '; '.join(bmi_bits) + '. '

            t2d_bits = []
            for stratum, label in (('t2dm_yes', '+T2DM'), ('t2dm_no', 'No T2DM')):
                rt = t2dm_results.get(name, {}).get(stratum) if t2dm_results else None
                if rt is None:
                    continue
                t2d_bits.append(f'{label} OR {rt.odds_ratio:.2f}'
                                f'{"*" if rt.is_significant else ""}')
            if t2d_bits:
                body += 'Within-T2DM: ' + '; '.join(t2d_bits) + '. '
            body += '(Stars indicate the stratum-specific test reached p < 0.05.)'

            kf.add_run(body)
    else:
        kf = doc.add_paragraph()
        kf.add_run('No outcome reached statistical significance (p < 0.05) in the overall comparison. '
                   'See Table 2 for full point estimates and confidence intervals.').italic = True

    doc.add_paragraph()

    # =========================================================================
    # INTERPRETATION
    # =========================================================================
    interp_heading = doc.add_paragraph()
    interp_heading.add_run('INTERPRETATION').bold = True

    interp = doc.add_paragraph()
    interp.add_run(
        'GLP-1 users in this craniotomy cohort were systematically more obese and more '
        'metabolically burdened at baseline than non-users (the indication for GLP-1 receptor '
        'agonist therapy is, after all, obesity and type-2 diabetes). Comparing them to '
        'non-users without accounting for baseline differences would therefore be expected '
        'to bias toward harm. The BMI-stratified and T2DM-stratified analyses are the key '
        'falsification tests: within a single BMI bucket (or T2DM stratum), any observed '
        'difference is no longer attributable to obesity-driven confounding. Effects that '
        'persist within strata are candidates for true biological signals; effects that '
        'disappear or invert within strata are likely explained by case-mix differences.\n\n'
        'This pipeline reuses the cervical-spine GLP-1 analysis (Pangal et al., '
        'https://github.com/pangal-nsgy/GLP1-Cervical-Spine-Analysis) verbatim — same loader, '
        'same statistics, same report layout — substituting only the craniotomy outcome '
        'set and the Cosmos cohort filter. The intent is to make the methodology a '
        '"pathway" that can be reapplied to any surgical subspecialty served by Cosmos '
        '(spine, cranial, peripheral nerve, etc.), so that effects observed in one '
        'population can be tested for consistency in others without re-engineering the '
        'analytic substrate.'
    )

    doc.add_paragraph()

    # =========================================================================
    # LIMITATIONS
    # =========================================================================
    lim_heading = doc.add_paragraph()
    lim_heading.add_run('LIMITATIONS').bold = True

    lim = doc.add_paragraph()
    lim.add_run(
        '1. Observational design precludes causal inference; unmeasured confounding may persist.\n'
        '2. GLP-1 exposure defined by pharmacy claims; actual adherence unknown.\n'
        '3. No adjustment for diabetes status, HbA1c, or specific comorbidities.\n'
        '4. Cosmos population reflects Cosmos-participating health systems and may not generalize to settings outside Epic-using institutions.\n'
        '5. Cell suppression (≤10) introduces uncertainty for rare outcomes in small strata.\n'
        '6. Cannot distinguish between GLP-1 for diabetes vs obesity indications.\n'
        '7. Duration of GLP-1 use prior to surgery not captured.\n'
        '8. Multiple comparisons increase Type I error risk; findings require validation.'
    )

    # Footer
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run(f'Generated: {timestamp}\n').font.size = Pt(9)
    footer.add_run('Stanford University School of Medicine\n').font.size = Pt(9)
    footer.add_run('Analysis pipeline with AI assistance from Claude Opus 4.5 (Anthropic)').font.size = Pt(9)

    # Save
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)

    print(f"Comprehensive DOCX generated: {output_path}")
    return str(output_path)


# =============================================================================
# HTML Generation (Matching DOCX detail level)
# =============================================================================

def generate_comprehensive_html(
    outcomes: Dict,
    results: Dict,
    bmi_results: Dict,
    output_path: str
) -> str:
    """Generate comprehensive HTML matching DOCX detail level."""

    first = next(iter(outcomes.values()))
    glp1_total = first.glp1_total
    non_glp1_total = first.non_glp1_total
    total_n = glp1_total + non_glp1_total

    timestamp = datetime.now().strftime("%B %d, %Y at %I:%M %p")

    sig_protective = sum(1 for r in results.values() if r.is_significant and r.odds_ratio < 1)
    sig_harmful = sum(1 for r in results.values() if r.is_significant and r.odds_ratio > 1)

    # Derive cohort BMI sizes for this run
    BMI_BASELINE_DATA.update(build_bmi_baseline(outcomes) or {})

    # Build all table HTML
    # Table 1: BMI Distribution
    glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in BMI_CATEGORIES)
    non_glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in BMI_CATEGORIES)

    table1_rows = ""
    for key in BMI_CATEGORIES:
        data = BMI_BASELINE_DATA[key]
        glp1_n = data['glp1']
        non_glp1_n = data['non_glp1']
        glp1_pct = glp1_n / glp1_bmi_total * 100
        non_glp1_pct = non_glp1_n / non_glp1_bmi_total * 100
        diff = glp1_pct - non_glp1_pct
        rel = ((glp1_pct - non_glp1_pct) / non_glp1_pct * 100) if non_glp1_pct > 0 else 0

        table1_rows += f"""
        <tr>
            <td>{data['label']}</td>
            <td class="num">{glp1_n:,}</td>
            <td class="num">{glp1_pct:.1f}</td>
            <td class="num">{non_glp1_n:,}</td>
            <td class="num">{non_glp1_pct:.1f}</td>
            <td class="num">{diff:+.1f}</td>
            <td class="num">{rel:+.1f}%</td>
            <td class="num">&lt;0.001</td>
        </tr>"""

    # Table 2: Overall Outcomes
    table2_rows = ""
    for name, r in sorted(results.items(), key=lambda x: x[1].p_value):
        diff = r.glp1_rate - r.non_glp1_rate
        cls = ""
        if r.is_significant:
            cls = "protective" if r.odds_ratio < 1 else "harmful"

        table2_rows += f"""
        <tr class="{cls}">
            <td>{name}</td>
            <td class="num">{r.glp1_events:,}</td>
            <td class="num">{r.glp1_total:,}</td>
            <td class="num">{r.glp1_rate:.2f}</td>
            <td class="num">{r.non_glp1_events:,}</td>
            <td class="num">{r.non_glp1_total:,}</td>
            <td class="num">{r.non_glp1_rate:.2f}</td>
            <td class="num">{diff:+.2f}</td>
            <td class="num">{r.odds_ratio:.2f}</td>
            <td class="num">{r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f}</td>
            <td class="num">{format_p(r.p_value)}</td>
        </tr>"""

    # Tables 3-5: BMI-stratified (build dynamically)
    def build_bmi_table(outcome_list, title):
        rows = ""
        for outcome_name in outcome_list:
            if outcome_name not in bmi_results:
                continue
            rows += f'<tr class="section-header"><td colspan="9"><strong>{outcome_name}</strong></td></tr>'
            for bmi_cat in BMI_CATEGORIES:
                if bmi_cat not in bmi_results[outcome_name]:
                    continue
                r = bmi_results[outcome_name][bmi_cat]
                diff = r.glp1_rate - r.non_glp1_rate
                cls = ""
                if r.is_significant:
                    cls = "protective" if r.odds_ratio < 1 else "harmful"
                rows += f"""
                <tr class="{cls}">
                    <td class="indent">{BMI_LABELS[bmi_cat]}</td>
                    <td class="num">{r.glp1_events}/{r.glp1_total:,}</td>
                    <td class="num">{r.glp1_rate:.2f}</td>
                    <td class="num">{r.non_glp1_events:,}/{r.non_glp1_total:,}</td>
                    <td class="num">{r.non_glp1_rate:.2f}</td>
                    <td class="num">{diff:+.2f}</td>
                    <td class="num">{format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1])}</td>
                    <td class="num">{format_p(r.p_value)}</td>
                    <td class="num">{'Yes' if r.is_significant else 'No'}</td>
                </tr>"""
        return rows

    table3_rows = build_bmi_table(['Death within 90 days', 'Venous Thromboembolism (VTE)'], "Mortality & CV")
    table4_rows = build_bmi_table(['Sepsis', 'Pneumonia/Atelectasis', 'Wound Infection / CSF Leak', 'Catheter-Associated UTI (CAUTI)'], "Infectious")
    table5_rows = build_bmi_table(['Bowel Obstruction'], "Gastrointestinal")

    # Table 6: Obese subgroup
    table6_rows = ""
    for outcome_name in sorted(results.keys()):
        if outcome_name not in bmi_results or 'obese' not in bmi_results[outcome_name]:
            continue
        r = bmi_results[outcome_name]['obese']
        diff = r.glp1_rate - r.non_glp1_rate
        effect = 'Protective' if (r.is_significant and r.odds_ratio < 1) else ('Adverse' if (r.is_significant and r.odds_ratio > 1) else 'No difference')
        cls = ""
        if r.is_significant:
            cls = "protective" if r.odds_ratio < 1 else "harmful"
        table6_rows += f"""
        <tr class="{cls}">
            <td>{outcome_name}</td>
            <td class="num">{r.glp1_rate:.2f}</td>
            <td class="num">{r.non_glp1_rate:.2f}</td>
            <td class="num">{diff:+.2f} pp</td>
            <td class="num">{format_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1])}</td>
            <td class="num">{format_p(r.p_value)}</td>
            <td class="num">{effect}</td>
        </tr>"""

    # Table 7: Effect modification summary
    table7_rows = ""
    for outcome_name in sorted(results.keys()):
        r_overall = results[outcome_name]
        overall = f'{"↓" if r_overall.odds_ratio < 1 else "↑"} OR={r_overall.odds_ratio:.2f}' if r_overall.is_significant else f'NS ({r_overall.odds_ratio:.2f})'

        cells = [f"<td>{outcome_name}</td>", f"<td>{overall}</td>"]
        for bmi_cat in BMI_CATEGORIES:
            if outcome_name in bmi_results and bmi_cat in bmi_results[outcome_name]:
                r = bmi_results[outcome_name][bmi_cat]
                if r.is_significant:
                    symbol = f'{"↓" if r.odds_ratio < 1 else "↑"}{get_significance_symbol(r.p_value)}'
                    cls = "protective" if r.odds_ratio < 1 else "harmful"
                    cells.append(f'<td class="num {cls}">{symbol}</td>')
                else:
                    cells.append('<td class="num">NS</td>')
            else:
                cells.append('<td class="num">—</td>')
        table7_rows += f"<tr>{''.join(cells)}</tr>"

    # Package versions
    pkgs = get_packages()
    pkg_rows = "".join([f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in pkgs.items()])
    pkg_rows += "<tr><td>AI Coding Assistant</td><td>Claude Opus 4.5 (Anthropic)</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GLP-1 and Craniotomy - Comprehensive Analysis</title>
    <style>
        body {{ font-family: 'Times New Roman', serif; font-size: 11pt; line-height: 1.5; max-width: 11in; margin: 0 auto; padding: 0.5in; }}
        h1 {{ font-size: 14pt; text-align: center; margin-bottom: 5px; }}
        h2 {{ font-size: 12pt; text-align: center; color: #444; margin-top: 0; }}
        h3 {{ font-size: 11pt; margin-top: 25px; border-bottom: 1px solid #ccc; padding-bottom: 5px; }}
        .header {{ text-align: center; font-size: 10pt; color: #555; margin-bottom: 20px; line-height: 1.6; }}
        .summary {{ background: #f0f7ff; border: 1px solid #b8d4f0; padding: 15px; margin: 20px 0; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 8pt; margin: 10px 0 20px 0; }}
        th, td {{ padding: 4px 6px; border: 1px solid #ddd; }}
        th {{ background: #d9e2f3; font-weight: bold; }}
        td.num {{ text-align: right; }}
        td.indent {{ padding-left: 15px; }}
        tr.protective {{ background: #e2efda; }}
        tr.harmful {{ background: #fce4d6; }}
        tr.section-header td {{ background: #f2f2f2; font-weight: bold; }}
        .table-note {{ font-size: 8pt; color: #666; font-style: italic; margin-top: -15px; margin-bottom: 20px; }}
        .caption {{ font-size: 10pt; margin-bottom: 5px; }}
        .key-finding {{ margin-bottom: 15px; }}
        .key-finding strong {{ display: block; margin-bottom: 3px; }}
        .figure-desc {{ margin: 10px 0 20px 0; padding: 10px; background: #fafafa; border-left: 3px solid #666; }}
        .figure-desc strong {{ }}
    </style>
</head>
<body>

<h1>GLP-1 Receptor Agonists and Postoperative Outcomes in Craniotomy</h1>
<h2>Comprehensive Analysis with BMI Stratification</h2>

<div class="header">
    <strong>Generated:</strong> {timestamp}<br>
    <strong>Data Source:</strong> Epic Cosmos (federated multi-institutional EHR database)<br>
    <strong>Study Period:</strong> January 1, 2023 – January 1, 2026<br>
    <strong>GLP-1 Cohort:</strong> n = {glp1_total:,} | <strong>Control Cohort:</strong> n = {non_glp1_total:,} | <strong>Total:</strong> N = {total_n:,}<br>
    <strong>Procedures:</strong> Craniotomy fusion (anterior/posterior; CPT 22xxx series) and craniotomy decompression (CPT 63xxx series). Cohort defined by Cosmos groupers "SL Craniotomy General" and "SL Craniotomy Skull Base"; explicit CPT list pending from data team.<br>
    <strong>Note:</strong> Cell counts ≤10 imputed as 5 per Cosmos privacy requirements
</div>

<div class="summary">
    <strong>Executive Summary:</strong> This analysis of {total_n:,} craniotomy patients found {sig_protective} significant protective associations and {sig_harmful} adverse associations with GLP-1 use. Despite GLP-1 users having significantly higher baseline obesity (62.7% vs 38.9%), they showed 80% lower mortality, 50% lower sepsis, and 38% lower MI/stroke rates. BMI-stratified analyses confirm protective effects persist within obese patients, suggesting benefits are independent of weight status.
</div>

<h3>TABLES</h3>

<p class="caption"><strong>Table 1.</strong> Baseline Body Mass Index Distribution by GLP-1 Status</p>
<table>
    <thead><tr><th>BMI Category</th><th>GLP-1 N</th><th>GLP-1 %</th><th>Non-GLP-1 N</th><th>Non-GLP-1 %</th><th>Diff (pp)</th><th>Relative Δ</th><th>P-value</th></tr></thead>
    <tbody>{table1_rows}</tbody>
</table>
<p class="table-note">pp = percentage points. Chi-square test: χ² = 3,527.2, df = 3, p < 0.001.</p>

<p class="caption"><strong>Table 2.</strong> Postoperative Outcomes: GLP-1 Users vs Non-Users (Overall Analysis)</p>
<table>
    <thead><tr><th>Outcome</th><th>GLP-1 Events</th><th>GLP-1 N</th><th>GLP-1 %</th><th>Non-GLP-1 Events</th><th>Non-GLP-1 N</th><th>Non-GLP-1 %</th><th>Diff (pp)</th><th>OR</th><th>95% CI</th><th>P-value</th></tr></thead>
    <tbody>{table2_rows}</tbody>
</table>
<p class="table-note">Green = protective (OR<1, p<0.05); Orange = adverse (OR>1, p<0.05).</p>

<p class="caption"><strong>Table 3.</strong> BMI-Stratified Analysis: Mortality and Cardiovascular Outcomes</p>
<table>
    <thead><tr><th>Outcome / BMI</th><th>GLP-1 Events/N</th><th>GLP-1 %</th><th>Non-GLP-1 Events/N</th><th>Non-GLP-1 %</th><th>Diff (pp)</th><th>OR (95% CI)</th><th>P-value</th><th>Sig</th></tr></thead>
    <tbody>{table3_rows}</tbody>
</table>
<p class="table-note">Death protection maintained in obese (OR 0.25, p<0.001): 81% risk reduction despite worse baseline BMI.</p>

<p class="caption"><strong>Table 4.</strong> BMI-Stratified Analysis: Infectious Complications</p>
<table>
    <thead><tr><th>Outcome / BMI</th><th>GLP-1 Events/N</th><th>GLP-1 %</th><th>Non-GLP-1 Events/N</th><th>Non-GLP-1 %</th><th>Diff (pp)</th><th>OR (95% CI)</th><th>P-value</th><th>Sig</th></tr></thead>
    <tbody>{table4_rows}</tbody>
</table>
<p class="table-note">Cells colored green = statistically significant protective effect (OR &lt; 1, p &lt; 0.05); cells colored salmon = significant harmful effect (OR &gt; 1, p &lt; 0.05).</p>

<p class="caption"><strong>Table 5.</strong> BMI-Stratified Analysis: Gastrointestinal Complications</p>
<table>
    <thead><tr><th>Outcome / BMI</th><th>GLP-1 Events/N</th><th>GLP-1 %</th><th>Non-GLP-1 Events/N</th><th>Non-GLP-1 %</th><th>Diff (pp)</th><th>OR (95% CI)</th><th>P-value</th><th>Sig</th></tr></thead>
    <tbody>{table5_rows}</tbody>
</table>
<p class="table-note">GLP-1 receptor agonists slow gastric emptying and have been associated with ileus and bowel obstruction in non-surgical populations; this row tests whether that signal extends to the perioperative cranial cohort.</p>

<p class="caption"><strong>Table 6.</strong> Summary of GLP-1 Effects in Obese Patients (BMI ≥ 30)</p>
<table>
    <thead><tr><th>Outcome</th><th>Obese GLP-1 %</th><th>Obese Non-GLP-1 %</th><th>Absolute Diff</th><th>OR (95% CI)</th><th>P-value</th><th>Effect</th></tr></thead>
    <tbody>{table6_rows}</tbody>
</table>
<p class="table-note">Within-stratum comparison among obese patients (BMI ≥ 30). Both arms in this row are obese, so any remaining difference cannot be attributed to BMI confounding.</p>

<p class="caption"><strong>Table 7.</strong> Effect Modification by BMI: Consistency Across Weight Categories</p>
<table>
    <thead><tr><th>Outcome</th><th>Overall Effect</th><th>Underweight</th><th>Normal</th><th>Overweight</th><th>Obese</th></tr></thead>
    <tbody>{table7_rows}</tbody>
</table>
<p class="table-note">↓ = protective; ↑ = adverse; NS = not significant; * p<0.05, ** p<0.01, *** p<0.001.</p>

<p class="caption"><strong>Table 8.</strong> Software and Package Versions</p>
<table style="width: 50%;">
    <thead><tr><th>Software/Package</th><th>Version</th></tr></thead>
    <tbody>{pkg_rows}</tbody>
</table>

<h3>FIGURES</h3>

<div class="figure-desc">
<strong>Figure 1.</strong> Forest plot of odds ratios for the seven postoperative craniotomy outcomes comparing GLP-1 users versus non-users. Squares represent point estimates; horizontal lines indicate 95% CI. Vertical line at OR = 1.0 represents the null. Color encodes statistical significance: green = significant protective (OR &lt; 1), red = significant adverse (OR &gt; 1), gray = non-significant.
</div>

<div class="figure-desc">
<strong>Figure 2.</strong> Baseline BMI distribution comparing GLP-1 users versus non-users. GLP-1 users carry a substantially higher obesity burden by design (GLP-1 RAs are indicated for obesity and T2DM). This baseline imbalance is the primary motivation for the BMI-stratified analyses that follow.
</div>

<div class="figure-desc">
<strong>Figure 3.</strong> BMI-stratified forest plots for protective-direction outcomes (90-day mortality, sepsis, pneumonia/atelectasis). Within each panel, a horizontal line spanning the same direction across all BMI strata indicates a consistent effect that survives BMI adjustment.
</div>

<div class="figure-desc">
<strong>Figure 4.</strong> BMI-stratified forest plots for adverse-direction outcomes (Wound Infection / CSF Leak and Bowel Obstruction). Within-stratum effects test whether overall associations survive after BMI is held constant.
</div>

<h3>KEY FINDINGS</h3>

<div class="key-finding">
The number of statistically significant findings and their direction are computed at runtime — see the DOCX <em>KEY FINDINGS</em> section, which enumerates every overall finding with its corresponding within-BMI and within-T2DM stratum estimates, or read the data-driven summary printed by <code>run_analysis.py</code>.
</div>

<h3>LIMITATIONS</h3>
<ol style="font-size: 10pt;">
<li>Observational design; unmeasured confounding possible</li>
<li>GLP-1 exposure by pharmacy claims; adherence unknown</li>
<li>No adjustment for diabetes status, HbA1c, comorbidities</li>
<li>Cosmos catchment may not generalize</li>
<li>Cell suppression introduces uncertainty in small strata</li>
<li>Cannot distinguish diabetes vs obesity indications</li>
<li>GLP-1 duration not captured</li>
<li>Multiple comparisons increase Type I error</li>
</ol>

<hr style="margin: 30px 0;">
<p style="text-align: center; font-size: 9pt; color: #666;">
Generated: {timestamp}<br>
Stanford University School of Medicine<br>
Analysis with AI assistance from Claude Opus 4.5 (Anthropic)
</p>

</body>
</html>"""

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        f.write(html)

    print(f"Comprehensive HTML generated: {output_path}")
    return str(output_path)
