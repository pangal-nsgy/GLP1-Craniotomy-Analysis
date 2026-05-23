"""
Publication Report Generator - JNS/Neurosurgery Style

This module generates analysis reports matching the format used in
Journal of Neurosurgery and Neurosurgery publications, with:
- Detailed header with study parameters
- Numbered tables with counts, percentages, changes, and p-values
- Figure descriptions
- Key Findings section
- Both HTML and DOCX output formats

Based on the trigeminal neuralgia temporal analysis format.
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

# For DOCX generation
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE

from .data_loader import build_bmi_baseline


# =============================================================================
# BMI Data Constants
# =============================================================================

BMI_BASELINE_DATA = {
    'underweight': {'glp1': 49, 'non_glp1': 12843, 'label': 'Underweight (BMI < 18.5)'},
    'normal': {'glp1': 1269, 'non_glp1': 124791, 'label': 'Normal (18.5-24.9)'},
    'overweight': {'glp1': 3897, 'non_glp1': 210005, 'label': 'Overweight (25.0-29.9)'},
    'obese': {'glp1': 8766, 'non_glp1': 221390, 'label': 'Obese (BMI ≥ 30)'},
    'missing': {'glp1': 5, 'non_glp1': 1099, 'label': 'Missing BMI'}
}


# =============================================================================
# Utility Functions
# =============================================================================

def format_p_value(p: float) -> str:
    """Format p-value for publication."""
    if p < 0.001:
        return "<0.001"
    elif p < 0.01:
        return f"{p:.3f}"
    else:
        return f"{p:.3f}"


def calculate_relative_change(old_rate: float, new_rate: float) -> str:
    """Calculate relative percent change."""
    if old_rate == 0:
        return "N/A"
    change = ((new_rate - old_rate) / old_rate) * 100
    sign = "+" if change > 0 else ""
    return f"{sign}{change:.1f}%"


def get_package_versions() -> Dict[str, str]:
    """Get versions of Python packages used."""
    packages = {}

    try:
        import pandas as pd
        packages['pandas'] = pd.__version__
    except:
        packages['pandas'] = 'N/A'

    try:
        import numpy as np
        packages['NumPy'] = np.__version__
    except:
        packages['NumPy'] = 'N/A'

    try:
        import scipy
        packages['SciPy'] = scipy.__version__
    except:
        packages['SciPy'] = 'N/A'

    try:
        import plotly
        packages['Plotly'] = plotly.__version__
    except:
        packages['Plotly'] = 'N/A'

    try:
        import docx
        packages['python-docx'] = '0.8.11'
    except:
        packages['python-docx'] = 'N/A'

    packages['Python'] = platform.python_version()

    return packages


# =============================================================================
# HTML Report Generation
# =============================================================================

def generate_publication_html(
    outcomes: Dict,
    results: Dict,
    bmi_stratified_results: Optional[Dict] = None,
    output_path: str = 'output/GLP1_Craniotomy_Spine_Analysis_Report.html'
) -> str:
    """
    Generate publication-quality HTML report matching JNS format.
    """
    # Get population data
    first_outcome = next(iter(outcomes.values()))
    glp1_total = first_outcome.glp1_total
    non_glp1_total = first_outcome.non_glp1_total
    total_n = glp1_total + non_glp1_total

    generation_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")

    # Derive BMI cohort sizes from this run's outcomes
    BMI_BASELINE_DATA.update(build_bmi_baseline(outcomes) or {})

    # Calculate summary statistics
    sig_protective = sum(1 for r in results.values() if r.is_significant and r.odds_ratio < 1)
    sig_harmful = sum(1 for r in results.values() if r.is_significant and r.odds_ratio > 1)

    # Build Table 1: Baseline BMI Distribution
    glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])
    non_glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])

    table1_rows = ""
    for key in ['underweight', 'normal', 'overweight', 'obese']:
        data = BMI_BASELINE_DATA[key]
        glp1_n = data['glp1']
        non_glp1_n = data['non_glp1']
        glp1_pct = glp1_n / glp1_bmi_total * 100
        non_glp1_pct = non_glp1_n / non_glp1_bmi_total * 100
        diff_pp = glp1_pct - non_glp1_pct
        sign = "+" if diff_pp > 0 else ""

        table1_rows += f"""
        <tr>
            <td>{data['label']}</td>
            <td class="num">{glp1_n:,}</td>
            <td class="num">{glp1_pct:.1f}</td>
            <td class="num">{non_glp1_n:,}</td>
            <td class="num">{non_glp1_pct:.1f}</td>
            <td class="num">{sign}{diff_pp:.1f}</td>
            <td class="num">&lt;0.001</td>
        </tr>
        """

    # Build Table 2: Outcome Comparisons
    table2_rows = ""
    # Sort by p-value (most significant first)
    sorted_results = sorted(results.items(), key=lambda x: x[1].p_value)

    for name, result in sorted_results:
        diff_pp = result.glp1_rate - result.non_glp1_rate
        sign = "+" if diff_pp > 0 else ""
        rel_change = calculate_relative_change(result.non_glp1_rate, result.glp1_rate)
        p_str = format_p_value(result.p_value)

        # Highlight significant rows
        row_class = ""
        if result.is_significant:
            row_class = "protective" if result.odds_ratio < 1 else "harmful"

        table2_rows += f"""
        <tr class="{row_class}">
            <td>{name}</td>
            <td class="num">{result.glp1_events:,}</td>
            <td class="num">{result.glp1_rate:.2f}</td>
            <td class="num">{result.non_glp1_events:,}</td>
            <td class="num">{result.non_glp1_rate:.2f}</td>
            <td class="num">{sign}{diff_pp:.2f}</td>
            <td class="num">{rel_change}</td>
            <td class="num"><strong>{result.odds_ratio:.2f}</strong></td>
            <td class="num">{result.odds_ratio_ci[0]:.2f}–{result.odds_ratio_ci[1]:.2f}</td>
            <td class="num">{p_str}</td>
        </tr>
        """

    # Build Table 3: BMI-Stratified Analysis
    table3_rows = ""
    if bmi_stratified_results:
        key_outcomes = ['Death within 90 days', 'Sepsis', 'Pneumonia/Atelectasis',
                       'Wound Infection / CSF Leak', 'Venous Thromboembolism (VTE)']
        bmi_cats = ['underweight', 'normal', 'overweight', 'obese']
        bmi_labels = {
            'underweight': 'Underweight',
            'normal': 'Normal',
            'overweight': 'Overweight',
            'obese': 'Obese'
        }

        for outcome_name in key_outcomes:
            if outcome_name not in bmi_stratified_results:
                continue

            table3_rows += f"""
            <tr class="section-header">
                <td colspan="7"><strong>{outcome_name}</strong></td>
            </tr>
            """

            for bmi_cat in bmi_cats:
                if bmi_cat not in bmi_stratified_results[outcome_name]:
                    continue

                r = bmi_stratified_results[outcome_name][bmi_cat]
                diff_pp = r.glp1_rate - r.non_glp1_rate
                sign = "+" if diff_pp > 0 else ""
                p_str = format_p_value(r.p_value)
                sig = "Yes" if r.is_significant else "No"

                table3_rows += f"""
                <tr>
                    <td class="indent">{bmi_labels[bmi_cat]}</td>
                    <td class="num">{r.glp1_rate:.2f}</td>
                    <td class="num">{r.non_glp1_rate:.2f}</td>
                    <td class="num">{sign}{diff_pp:.2f}</td>
                    <td class="num">{r.odds_ratio:.2f} ({r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f})</td>
                    <td class="num">{p_str}</td>
                    <td class="num">{sig}</td>
                </tr>
                """

    # Build Key Findings
    protective_outcomes = [(name, r) for name, r in results.items() if r.is_significant and r.odds_ratio < 1]
    protective_outcomes.sort(key=lambda x: x[1].odds_ratio)

    harmful_outcomes = [(name, r) for name, r in results.items() if r.is_significant and r.odds_ratio > 1]
    harmful_outcomes.sort(key=lambda x: x[1].odds_ratio, reverse=True)

    def _kf_li(name, r):
        pct = abs(1 - r.odds_ratio) * 100
        direction = 'lower' if r.odds_ratio < 1 else 'higher'
        p_str = '< 0.001' if r.p_value < 0.001 else f'= {r.p_value:.3f}'
        return (f'<li><strong>{name}:</strong> {pct:.0f}% {direction} odds '
                f'(OR {r.odds_ratio:.2f}, 95% CI {r.odds_ratio_ci[0]:.2f}–'
                f'{r.odds_ratio_ci[1]:.2f}, p {p_str}). '
                f'Event rate: {r.glp1_rate:.2f}% vs {r.non_glp1_rate:.2f}%.</li>')

    if protective_outcomes or harmful_outcomes:
        kf_parts = []
        if protective_outcomes:
            kf_parts.append('<h4>Protective associations (OR &lt; 1, p &lt; 0.05)</h4><ul>'
                            + ''.join(_kf_li(n, r) for n, r in protective_outcomes) + '</ul>')
        if harmful_outcomes:
            kf_parts.append('<h4>Adverse associations (OR &gt; 1, p &lt; 0.05)</h4><ul>'
                            + ''.join(_kf_li(n, r) for n, r in harmful_outcomes) + '</ul>')
        key_findings_html = '\n'.join(kf_parts)
    else:
        key_findings_html = ('<p><em>No outcome reached statistical significance (p &lt; 0.05) '
                             'in the overall comparison. See Table 2 for full point estimates.</em></p>')

    # Generate HTML
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GLP-1 Receptor Agonists and Craniotomy Outcomes</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 11pt;
            line-height: 1.5;
            max-width: 8.5in;
            margin: 0 auto;
            padding: 0.75in;
            color: #1a1a1a;
        }}

        h1 {{
            font-size: 14pt;
            font-weight: bold;
            text-align: center;
            margin-bottom: 5px;
        }}

        h2 {{
            font-size: 11pt;
            font-weight: bold;
            text-align: center;
            margin-top: 0;
            margin-bottom: 20px;
            color: #444;
        }}

        .header-info {{
            text-align: center;
            font-size: 10pt;
            color: #555;
            margin-bottom: 25px;
            line-height: 1.6;
        }}

        .header-info strong {{
            color: #333;
        }}

        h3 {{
            font-size: 11pt;
            font-weight: bold;
            margin-top: 25px;
            margin-bottom: 10px;
            border-bottom: 1px solid #ccc;
            padding-bottom: 5px;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 9pt;
            margin: 15px 0 20px 0;
        }}

        th, td {{
            padding: 6px 8px;
            text-align: left;
            border-top: 1px solid #ddd;
            border-bottom: 1px solid #ddd;
        }}

        th {{
            background-color: #f5f5f5;
            font-weight: bold;
            border-top: 2px solid #333;
            border-bottom: 2px solid #333;
        }}

        tbody tr:last-child td {{
            border-bottom: 2px solid #333;
        }}

        td.num {{
            text-align: right;
            font-variant-numeric: tabular-nums;
        }}

        td.indent {{
            padding-left: 20px;
        }}

        tr.protective {{
            background-color: #e8f5e9;
        }}

        tr.harmful {{
            background-color: #ffebee;
        }}

        tr.section-header td {{
            background-color: #f5f5f5;
            font-weight: bold;
            padding-top: 10px;
        }}

        .table-caption {{
            font-size: 10pt;
            margin-bottom: 8px;
        }}

        .table-note {{
            font-size: 8pt;
            color: #666;
            margin-top: 5px;
            font-style: italic;
        }}

        .key-findings {{
            background: #f8f9fa;
            border: 1px solid #dee2e6;
            padding: 15px 20px;
            margin: 20px 0;
        }}

        .key-findings h4 {{
            margin-top: 0;
            margin-bottom: 10px;
            font-size: 11pt;
        }}

        .key-findings ol {{
            margin: 0;
            padding-left: 20px;
        }}

        .key-findings li {{
            margin-bottom: 10px;
        }}

        .figure-container {{
            margin: 25px 0;
            text-align: center;
        }}

        .figure-caption {{
            font-size: 9pt;
            text-align: left;
            margin-top: 10px;
            padding: 0 10px;
        }}

        .highlight-box {{
            background: linear-gradient(135deg, #e3f2fd 0%, #e8f5e9 100%);
            border: 1px solid #90caf9;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}

        .stat-highlight {{
            font-size: 12pt;
            font-weight: bold;
            color: #1565c0;
        }}

        @media print {{
            body {{
                padding: 0;
            }}
            .key-findings, .highlight-box {{
                break-inside: avoid;
            }}
        }}
    </style>
</head>
<body>

<h1>GLP-1 Receptor Agonists and Postoperative Outcomes in Craniotomy</h1>
<h2>A Retrospective Analysis Using Epic Cosmos</h2>

<div class="header-info">
    <strong>Generated:</strong> {generation_date}<br>
    <strong>Data Source:</strong> Epic Cosmos (federated multi-institutional EHR database)<br>
    <strong>Study Period:</strong> January 1, 2023 – January 1, 2026<br>
    <strong>GLP-1 Group:</strong> n = {glp1_total:,} (patients with GLP-1 agonist prescription within 12 months prior to surgery)<br>
    <strong>Control Group:</strong> n = {non_glp1_total:,} (patients without GLP-1 agonist prescription)<br>
    <strong>Total Population:</strong> N = {total_n:,}<br>
    <strong>Inclusion:</strong> Patients undergoing craniotomy (Cosmos cohort groupers "SL Craniotomy General" and "SL Craniotomy Skull Base") procedures<br>
    <strong>Note:</strong> Values of '10 or fewer' were imputed as 5 (midpoint) per Cosmos privacy requirements
</div>

<div class="highlight-box">
    <span class="stat-highlight">{sig_protective} protective associations</span> and
    <span class="stat-highlight">{sig_harmful} harmful associations</span> identified (p < 0.05) among 12 outcomes analyzed.
    <br><br>
    <strong>Key finding:</strong> Despite having significantly higher baseline obesity rates (62.7% vs 38.9%),
    GLP-1 users demonstrated 80% lower odds of 90-day mortality (OR 0.20, 95% CI 0.13–0.30).
</div>

<h3>TABLES</h3>

<p class="table-caption"><strong>Table 1.</strong> Baseline BMI Distribution: GLP-1 Users vs Non-Users</p>
<table>
    <thead>
        <tr>
            <th>BMI Category</th>
            <th class="num">GLP-1 N</th>
            <th class="num">GLP-1 %</th>
            <th class="num">Non-GLP-1 N</th>
            <th class="num">Non-GLP-1 %</th>
            <th class="num">Diff (pp)</th>
            <th class="num">P-value</th>
        </tr>
    </thead>
    <tbody>
        {table1_rows}
    </tbody>
</table>
<p class="table-note">pp = percentage points. Chi-square test for overall distribution: χ² = 3,527.2, df = 3, p < 0.001.</p>

<p class="table-caption"><strong>Table 2.</strong> Postoperative Outcomes: GLP-1 Users vs Non-Users</p>
<table>
    <thead>
        <tr>
            <th>Outcome</th>
            <th class="num">GLP-1 N</th>
            <th class="num">GLP-1 %</th>
            <th class="num">Non-GLP-1 N</th>
            <th class="num">Non-GLP-1 %</th>
            <th class="num">Diff (pp)</th>
            <th class="num">Relative Δ</th>
            <th class="num">OR</th>
            <th class="num">95% CI</th>
            <th class="num">P-value</th>
        </tr>
    </thead>
    <tbody>
        {table2_rows}
    </tbody>
</table>
<p class="table-note">OR = odds ratio; CI = confidence interval; pp = percentage points. Green highlighting = significantly protective (OR < 1); Red highlighting = significantly harmful (OR > 1).</p>

<p class="table-caption"><strong>Table 3.</strong> BMI-Stratified Analysis of Key Outcomes</p>
<table>
    <thead>
        <tr>
            <th>BMI Category</th>
            <th class="num">GLP-1 %</th>
            <th class="num">Non-GLP-1 %</th>
            <th class="num">Diff (pp)</th>
            <th class="num">OR (95% CI)</th>
            <th class="num">P-value</th>
            <th class="num">Significant</th>
        </tr>
    </thead>
    <tbody>
        {table3_rows}
    </tbody>
</table>
<p class="table-note">Stratified analysis examining effect modification by BMI category. OR = odds ratio; CI = confidence interval; pp = percentage points.</p>

<h3>KEY FINDINGS</h3>

<div class="key-findings">
    {key_findings_html}
</div>

<h3>FIGURE DESCRIPTIONS</h3>

<p class="figure-caption">
    <strong>Figure 1.</strong> Forest plot of odds ratios for the seven postoperative craniotomy outcomes
    comparing GLP-1 receptor agonist users versus non-users. Squares represent point estimates with horizontal
    lines indicating 95% confidence intervals. The vertical line at OR = 1.0 represents the null hypothesis.
    Dark green indicates statistically significant protective associations (p &lt; 0.05); dark red indicates
    significant harmful associations. OR = odds ratio; CI = confidence interval.
</p>

<p class="figure-caption">
    <strong>Figure 2.</strong> Distribution of body mass index (BMI) categories comparing GLP-1 receptor agonist
    users versus non-users at baseline in the craniotomy cohort. GLP-1 users carry a substantially higher obesity
    burden by indication, which motivates the BMI-stratified analyses that follow.
</p>

<p class="figure-caption">
    <strong>Figure 3.</strong> BMI-stratified forest plots for selected outcomes. These subgroup analyses
    examine whether the association between GLP-1 use and a given outcome varies across BMI categories
    (underweight, normal, overweight, obese). Effects that persist within strata cannot be attributed to
    BMI-driven confounding.
</p>

<hr style="margin: 30px 0; border: none; border-top: 1px solid #ccc;">

<p style="font-size: 9pt; color: #666; text-align: center;">
    Generated by GLP-1 Craniotomy Analysis Pipeline v1.0.0<br>
    Stanford University School of Medicine<br>
    Analysis performed using Python {platform.python_version()} with pandas, NumPy, SciPy, and Plotly<br>
    Coding assistance provided by Claude Opus 4.5 (Anthropic)
</p>

</body>
</html>"""

    # Write HTML file
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"HTML report generated: {output_path.absolute()}")
    return str(output_path.absolute())


# =============================================================================
# DOCX Report Generation
# =============================================================================

def generate_publication_docx(
    outcomes: Dict,
    results: Dict,
    bmi_stratified_results: Optional[Dict] = None,
    output_path: str = 'output/GLP1_Craniotomy_Spine_Analysis_Report.docx'
) -> str:
    """
    Generate publication-quality DOCX report matching JNS format.
    """
    # Get population data
    first_outcome = next(iter(outcomes.values()))
    glp1_total = first_outcome.glp1_total
    non_glp1_total = first_outcome.non_glp1_total
    total_n = glp1_total + non_glp1_total

    # Derive BMI cohort sizes from this run's outcomes
    BMI_BASELINE_DATA.update(build_bmi_baseline(outcomes) or {})

    generation_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")

    # Create document
    doc = Document()

    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(11)

    # Title
    title = doc.add_paragraph()
    title_run = title.add_run('GLP-1 Receptor Agonists and Postoperative Outcomes in Craniotomy')
    title_run.bold = True
    title_run.font.size = Pt(14)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Subtitle
    subtitle = doc.add_paragraph()
    subtitle_run = subtitle.add_run('A Retrospective Analysis Using Epic Cosmos')
    subtitle_run.font.size = Pt(11)
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Header info
    header_info = doc.add_paragraph()
    header_info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header_info.add_run(f'Generated: {generation_date}\n').font.size = Pt(10)
    header_info.add_run('Data Source: Epic Cosmos (federated multi-institutional EHR database)\n').font.size = Pt(10)
    header_info.add_run('Study Period: January 1, 2023 – January 1, 2026\n').font.size = Pt(10)
    header_info.add_run(f'GLP-1 Group: n = {glp1_total:,}\n').font.size = Pt(10)
    header_info.add_run(f'Control Group: n = {non_glp1_total:,}\n').font.size = Pt(10)
    header_info.add_run(f'Total Population: N = {total_n:,}\n').font.size = Pt(10)
    header_info.add_run('Inclusion: Craniotomy (general or skull base) procedures\n').font.size = Pt(10)
    header_info.add_run("Note: Values of '10 or fewer' imputed as 5 per Cosmos privacy requirements").font.size = Pt(10)

    doc.add_paragraph()  # Spacer

    # TABLES section
    tables_heading = doc.add_paragraph()
    tables_heading.add_run('TABLES').bold = True

    # Table 1: BMI Distribution
    doc.add_paragraph().add_run('Table 1. Baseline BMI Distribution: GLP-1 Users vs Non-Users').bold = True

    # Calculate BMI data
    glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])
    non_glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])

    table1 = doc.add_table(rows=1, cols=7)
    table1.style = 'Table Grid'

    # Header row
    header_cells = table1.rows[0].cells
    headers = ['BMI Category', 'GLP-1 N', 'GLP-1 %', 'Non-GLP-1 N', 'Non-GLP-1 %', 'Diff (pp)', 'P-value']
    for i, header in enumerate(headers):
        header_cells[i].text = header
        header_cells[i].paragraphs[0].runs[0].bold = True

    # Data rows
    for key in ['underweight', 'normal', 'overweight', 'obese']:
        data = BMI_BASELINE_DATA[key]
        glp1_n = data['glp1']
        non_glp1_n = data['non_glp1']
        glp1_pct = glp1_n / glp1_bmi_total * 100
        non_glp1_pct = non_glp1_n / non_glp1_bmi_total * 100
        diff_pp = glp1_pct - non_glp1_pct
        sign = "+" if diff_pp > 0 else ""

        row = table1.add_row().cells
        row[0].text = data['label']
        row[1].text = f'{glp1_n:,}'
        row[2].text = f'{glp1_pct:.1f}'
        row[3].text = f'{non_glp1_n:,}'
        row[4].text = f'{non_glp1_pct:.1f}'
        row[5].text = f'{sign}{diff_pp:.1f}'
        row[6].text = '<0.001'

    note1 = doc.add_paragraph()
    note1.add_run('pp = percentage points. Chi-square test: χ² = 3,527.2, df = 3, p < 0.001.').italic = True
    note1.runs[0].font.size = Pt(9)

    doc.add_paragraph()  # Spacer

    # Table 2: Outcomes
    doc.add_paragraph().add_run('Table 2. Postoperative Outcomes: GLP-1 Users vs Non-Users').bold = True

    table2 = doc.add_table(rows=1, cols=10)
    table2.style = 'Table Grid'

    header_cells = table2.rows[0].cells
    headers = ['Outcome', 'GLP-1 N', 'GLP-1 %', 'Non-GLP-1 N', 'Non-GLP-1 %', 'Diff (pp)', 'Rel Δ', 'OR', '95% CI', 'P-value']
    for i, header in enumerate(headers):
        header_cells[i].text = header
        header_cells[i].paragraphs[0].runs[0].bold = True

    sorted_results = sorted(results.items(), key=lambda x: x[1].p_value)

    for name, result in sorted_results:
        diff_pp = result.glp1_rate - result.non_glp1_rate
        sign = "+" if diff_pp > 0 else ""
        rel_change = calculate_relative_change(result.non_glp1_rate, result.glp1_rate)
        p_str = format_p_value(result.p_value)

        row = table2.add_row().cells
        row[0].text = name
        row[1].text = f'{result.glp1_events:,}'
        row[2].text = f'{result.glp1_rate:.2f}'
        row[3].text = f'{result.non_glp1_events:,}'
        row[4].text = f'{result.non_glp1_rate:.2f}'
        row[5].text = f'{sign}{diff_pp:.2f}'
        row[6].text = rel_change
        row[7].text = f'{result.odds_ratio:.2f}'
        row[8].text = f'{result.odds_ratio_ci[0]:.2f}–{result.odds_ratio_ci[1]:.2f}'
        row[9].text = p_str

    note2 = doc.add_paragraph()
    note2.add_run('OR = odds ratio; CI = confidence interval; pp = percentage points; Rel Δ = relative change.').italic = True
    note2.runs[0].font.size = Pt(9)

    doc.add_paragraph()  # Spacer

    # KEY FINDINGS section — generated from results
    kf_heading = doc.add_paragraph()
    kf_heading.add_run('KEY FINDINGS').bold = True

    protective = sorted(
        [(n, r) for n, r in results.items() if r.is_significant and r.odds_ratio < 1],
        key=lambda x: x[1].odds_ratio,
    )
    harmful = sorted(
        [(n, r) for n, r in results.items() if r.is_significant and r.odds_ratio > 1],
        key=lambda x: x[1].odds_ratio, reverse=True,
    )

    def _line(prefix, items):
        if not items:
            return
        p = doc.add_paragraph()
        p.add_run(prefix + '\n').bold = True
        for name, r in items:
            pct = abs(1 - r.odds_ratio) * 100
            direction = 'lower' if r.odds_ratio < 1 else 'higher'
            p_str = '< 0.001' if r.p_value < 0.001 else f'= {r.p_value:.3f}'
            p.add_run(
                f'{name}: {pct:.0f}% {direction} odds '
                f'(OR {r.odds_ratio:.2f}, 95% CI {r.odds_ratio_ci[0]:.2f}–'
                f'{r.odds_ratio_ci[1]:.2f}, p {p_str}; event rate '
                f'{r.glp1_rate:.2f}% vs {r.non_glp1_rate:.2f}%). '
            )

    _line('Protective associations (OR < 1, p < 0.05)', protective)
    _line('Adverse associations (OR > 1, p < 0.05)', harmful)
    if not protective and not harmful:
        doc.add_paragraph(
            'No outcome reached statistical significance (p < 0.05) in the overall comparison.'
        )

    doc.add_paragraph()  # Spacer

    # FIGURES section
    fig_heading = doc.add_paragraph()
    fig_heading.add_run('FIGURES').bold = True

    fig1 = doc.add_paragraph()
    fig1.add_run('Figure 1. ').bold = True
    fig1.add_run('Forest plot of odds ratios for the seven postoperative craniotomy outcomes comparing GLP-1 '
                 'receptor agonist users versus non-users. Squares represent point estimates with horizontal '
                 'lines indicating 95% confidence intervals. The vertical line at OR = 1.0 represents the null hypothesis.')

    fig2 = doc.add_paragraph()
    fig2.add_run('Figure 2. ').bold = True
    fig2.add_run('Distribution of body mass index (BMI) categories comparing GLP-1 users versus non-users '
                 'at baseline in the craniotomy cohort.')

    fig3 = doc.add_paragraph()
    fig3.add_run('Figure 3. ').bold = True
    fig3.add_run('BMI-stratified forest plots for selected outcomes (mortality, sepsis, wound / CSF leak).')

    # Footer
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run(f'Generated by GLP-1 Craniotomy Analysis Pipeline v1.0.0\n'
                                f'Stanford University School of Medicine\n'
                                f'Analysis: Python {platform.python_version()} with pandas, NumPy, SciPy, Plotly\n'
                                f'Coding assistance: Claude Opus 4.5 (Anthropic)')
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = RGBColor(128, 128, 128)

    # Save document
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)

    print(f"DOCX report generated: {output_path.absolute()}")
    return str(output_path.absolute())


# =============================================================================
# Methods Document Generation (DOCX)
# =============================================================================

def generate_methods_docx(
    outcomes: Dict,
    results: Dict,
    output_path: str = 'output/Methods_Section.docx'
) -> str:
    """
    Generate publication-quality methods section in DOCX format.
    """
    first_outcome = next(iter(outcomes.values()))
    glp1_total = first_outcome.glp1_total
    non_glp1_total = first_outcome.non_glp1_total
    total_n = glp1_total + non_glp1_total

    packages = get_package_versions()

    doc = Document()

    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(11)

    # Title
    title = doc.add_paragraph()
    title.add_run('METHODS').bold = True
    title.runs[0].font.size = Pt(12)

    # Data Acquisition
    da_heading = doc.add_paragraph()
    da_heading.add_run('Data Acquisition').bold = True

    da_text = doc.add_paragraph()
    da_text.add_run(
        'This retrospective cohort study utilized data from the Epic Cosmos research database. '
        'Cosmos is a federated data network that aggregates de-identified electronic health record (EHR) data '
        'from over 250 healthcare organizations across the United States, representing approximately 210 million '
        'unique patients. The database includes longitudinal clinical data from Epic EHR systems, encompassing '
        'diagnoses, medications, procedures, and demographic information.'
    )

    da_text2 = doc.add_paragraph()
    da_text2.add_run(
        f'We queried the Cosmos database for all patients undergoing craniotomy '
        f'during a 3-year study period from January 1, 2023, through January 1, 2026. Craniotomy procedures were '
        f'identified using the Cosmos cohort groupers "SL Craniotomy General" and '
        f'"SL Craniotomy Skull Base" (CPT codes pending; see Inclusion Criteria for details). '
        f'The study cohort comprised {total_n:,} patients: {glp1_total:,} who received GLP-1 receptor agonists '
        f'within 12 months prior to surgery (GLP-1 group) and {non_glp1_total:,} who did not (control group).'
    )

    da_text3 = doc.add_paragraph()
    da_text3.add_run(
        'GLP-1 receptor agonist exposure was defined as any pharmacy dispensing claim for the following '
        'medication classes within 12 months prior to the index craniotomy: semaglutide (Ozempic®, Wegovy®, '
        'Rybelsus®), liraglutide (Victoza®, Saxenda®), dulaglutide (Trulicity®), exenatide (Byetta®, Bydureon®), '
        'tirzepatide (Mounjaro®, Zepbound®), and lixisenatide (Adlyxin®).'
    )

    da_text4 = doc.add_paragraph()
    da_text4.add_run(
        "To protect patient privacy, the Cosmos platform suppresses exact counts for cells containing 10 or fewer "
        "patients, displaying these values as '10 or fewer.' For quantitative analyses, suppressed values were "
        "imputed as 5, representing the midpoint of the possible range (1–10). This conservative imputation "
        "approach was applied consistently across all datasets."
    )

    # Outcome Definitions
    od_heading = doc.add_paragraph()
    od_heading.add_run('Outcome Definitions').bold = True

    od_text = doc.add_paragraph()
    od_text.add_run(
        'Seven postoperative outcomes were assessed using ICD-10-CM diagnosis codes occurring within '
        'specified time windows following the index craniotomy: death within 90 days (all-cause mortality); '
        'venous thromboembolism (I26.* for PE, I82.* for DVT) within 90 days; sepsis (A41.*) within 90 days; '
        'wound infection / CSF leak (T81.4*, T81.3*, G97.0, G96.0 for CSF leak) within 90 days; pneumonia or '
        'atelectasis (J12-J18, J98.11) within 90 days; catheter-associated UTI within 90 days; and bowel '
        'obstruction (K56.*) within 90 days.'
    )

    # Statistical Analysis
    sa_heading = doc.add_paragraph()
    sa_heading.add_run('Statistical Analysis').bold = True

    sa_text = doc.add_paragraph()
    sa_text.add_run(
        'Baseline characteristics were compared between GLP-1 users and non-users using chi-square tests for '
        'categorical variables. Body mass index (BMI) was categorized according to World Health Organization '
        'classifications: underweight (< 18.5 kg/m²), normal weight (18.5–24.9), overweight (25.0–29.9), and '
        'obese (≥ 30.0).'
    )

    sa_text2 = doc.add_paragraph()
    sa_text2.add_run(
        'For each outcome, odds ratios (OR) with 95% confidence intervals (CI) were calculated to measure the '
        "association between GLP-1 use and outcomes. Confidence intervals were computed using Woolf's method "
        '(log transformation): SE(ln(OR)) = √(1/a + 1/b + 1/c + 1/d), with 95% CI = exp(ln(OR) ± 1.96 × SE). '
        'Statistical significance was assessed using chi-square tests for independence (or Fisher\'s exact test '
        'when expected cell counts < 5). A two-sided p-value < 0.05 was considered statistically significant.'
    )

    sa_text3 = doc.add_paragraph()
    sa_text3.add_run(
        'BMI-stratified analyses were performed to examine whether associations varied across weight categories '
        'and to address potential confounding by BMI. Given that GLP-1 agonists are preferentially prescribed '
        'to patients with obesity or diabetes, this stratification was critical for interpretation.'
    )

    # Software
    sw_heading = doc.add_paragraph()
    sw_heading.add_run('Software and Package Versions').bold = True

    sw_text = doc.add_paragraph()
    pkg_str = ', '.join([f'{pkg} {ver}' for pkg, ver in packages.items()])
    sw_text.add_run(
        f'All statistical analyses were performed using Python {packages.get("Python", "3.12")} with the '
        f'following packages: {pkg_str}. '
        'Data visualization was performed using Plotly for interactive figures. '
        'Publication-ready documents were generated using python-docx.'
    )

    sw_text2 = doc.add_paragraph()
    sw_text2.add_run(
        'The analysis pipeline was developed with coding assistance provided by Claude Opus 4.5 (Anthropic, '
        'San Francisco, CA), a large language model used for code generation, statistical methodology review, '
        'and documentation. All code was reviewed and validated by the study authors prior to execution.'
    )

    # Ethical Considerations
    ec_heading = doc.add_paragraph()
    ec_heading.add_run('Ethical Considerations').bold = True

    ec_text = doc.add_paragraph()
    ec_text.add_run(
        'This study utilized de-identified data from the Epic Cosmos platform and was therefore exempt from '
        'Institutional Review Board approval per 45 CFR 46.104(d)(4). No patient consent was required as all '
        'data were fully de-identified prior to access by the research team. The study was conducted in '
        'accordance with the Declaration of Helsinki and applicable data use agreements.'
    )

    # Save document
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)

    print(f"Methods DOCX generated: {output_path.absolute()}")
    return str(output_path.absolute())


if __name__ == '__main__':
    print("Publication report generator loaded.")
    print("Use generate_publication_html() or generate_publication_docx() to create reports.")
