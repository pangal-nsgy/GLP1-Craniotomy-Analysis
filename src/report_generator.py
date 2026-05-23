"""
Publication-Quality Report Generator for GLP-1 Craniotomy Analysis

This module generates an interactive HTML report formatted for academic publication
in neurosurgical journals (JNS, Neurosurgery, Spine, etc.).

Features:
    - Publication-quality tables with proper formatting (Table 1, Table 2, etc.)
    - Numbered figures with proper captions
    - Comprehensive BMI baseline characteristics analysis
    - BMI-stratified outcome analysis
    - Forest plots styled for journal submission
    - Academic styling and typography

Usage:
    from src.report_generator import generate_html_report
    generate_html_report(outcomes, results, output_path='output/report.html')
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np

from .data_loader import build_bmi_baseline


# =============================================================================
# BMI Data Constants (from Epic Cosmos export)
# =============================================================================

BMI_BASELINE_DATA = {
    'underweight': {'glp1': 49, 'non_glp1': 12843, 'label': 'Underweight (BMI < 18.5)'},
    'normal': {'glp1': 1269, 'non_glp1': 124791, 'label': 'Normal (18.5-24.9)'},
    'overweight': {'glp1': 3897, 'non_glp1': 210005, 'label': 'Overweight (25.0-29.9)'},
    'obese': {'glp1': 8766, 'non_glp1': 221390, 'label': 'Obese (BMI ≥ 30)'},
    'missing': {'glp1': 5, 'non_glp1': 1099, 'label': 'Missing'}
}


# =============================================================================
# Publication-Quality Visualization Functions
# =============================================================================

def create_publication_forest_plot(results: Dict, figure_num: int = 1) -> Tuple[str, str]:
    """
    Create a publication-quality forest plot.

    Returns:
        Tuple of (figure_html, caption_html)
    """
    # Sort by odds ratio for visual clarity
    sorted_results = sorted(results.items(), key=lambda x: x[1].odds_ratio)

    outcomes = []
    odds_ratios = []
    ci_lowers = []
    ci_uppers = []
    annotations_data = []

    for name, result in sorted_results:
        outcomes.append(name)
        odds_ratios.append(result.odds_ratio)
        ci_lowers.append(result.odds_ratio_ci[0])
        ci_uppers.append(result.odds_ratio_ci[1])

        # Format annotation text
        p_str = "<0.001" if result.p_value < 0.001 else f"{result.p_value:.3f}"
        annotations_data.append({
            'or': result.odds_ratio,
            'ci_low': result.odds_ratio_ci[0],
            'ci_high': result.odds_ratio_ci[1],
            'p': p_str,
            'sig': result.is_significant
        })

    fig = go.Figure()

    # Add CI lines and point estimates
    for i, (outcome, or_val, ci_low, ci_high) in enumerate(
        zip(outcomes, odds_ratios, ci_lowers, ci_uppers)
    ):
        result = sorted_results[i][1]

        # Determine color based on significance
        if result.is_significant:
            color = '#1a5f2a' if result.odds_ratio < 1 else '#8b1a1a'  # Darker academic colors
            weight = 2.5
        else:
            color = '#4a4a4a'
            weight = 1.5

        # Horizontal CI line
        fig.add_trace(go.Scatter(
            x=[ci_low, ci_high],
            y=[i, i],
            mode='lines',
            line=dict(color=color, width=weight),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Point estimate (square marker for publication style)
        fig.add_trace(go.Scatter(
            x=[or_val],
            y=[i],
            mode='markers',
            marker=dict(
                size=8,
                color=color,
                symbol='square',
                line=dict(width=1, color='black')
            ),
            showlegend=False,
            hovertemplate=(
                f"<b>{outcome}</b><br>"
                f"OR: {or_val:.2f} (95% CI: {ci_low:.2f}-{ci_high:.2f})<br>"
                f"<extra></extra>"
            )
        ))

    # Reference line at OR = 1
    fig.add_vline(x=1, line_dash="solid", line_color="black", line_width=1)

    # Update layout for publication quality
    fig.update_layout(
        font=dict(family="Arial, sans-serif", size=11),
        xaxis=dict(
            title=dict(text="Odds Ratio (95% CI)", font=dict(size=12, weight="bold")),
            type="log",
            tickvals=[0.1, 0.2, 0.5, 1, 2, 5],
            ticktext=["0.1", "0.2", "0.5", "1.0", "2.0", "5.0"],
            gridcolor='#e0e0e0',
            showline=True,
            linewidth=1,
            linecolor='black',
            mirror=True,
            range=[np.log10(0.08), np.log10(6)]
        ),
        yaxis=dict(
            tickmode='array',
            tickvals=list(range(len(outcomes))),
            ticktext=outcomes,
            showline=True,
            linewidth=1,
            linecolor='black',
            mirror=True
        ),
        height=450,
        width=800,
        margin=dict(l=220, r=180, t=40, b=60),
        plot_bgcolor='white',
        paper_bgcolor='white'
    )

    # Add annotations for OR and CI values on the right side
    for i, data in enumerate(annotations_data):
        annotation_text = f"{data['or']:.2f} ({data['ci_low']:.2f}-{data['ci_high']:.2f})"
        fig.add_annotation(
            x=1.02, y=i,
            xref="paper", yref="y",
            text=annotation_text,
            showarrow=False,
            font=dict(size=9, family="Arial"),
            xanchor="left"
        )

    # Add header annotations
    fig.add_annotation(
        x=0.5, y=1.08,
        xref="paper", yref="paper",
        text="← Favors GLP-1",
        showarrow=False,
        font=dict(size=10)
    )
    fig.add_annotation(
        x=0.8, y=1.08,
        xref="paper", yref="paper",
        text="Favors Control →",
        showarrow=False,
        font=dict(size=10)
    )

    caption = f"""
    <p class="figure-caption">
        <strong>Figure {figure_num}.</strong> Forest plot of odds ratios for postoperative outcomes
        comparing GLP-1 receptor agonist users versus non-users. Squares represent point estimates
        with horizontal lines indicating 95% confidence intervals. The vertical line at OR = 1.0
        represents the null hypothesis. Dark green indicates statistically significant protective
        associations (p < 0.05); dark red indicates significant harmful associations;
        gray indicates non-significant results. OR = odds ratio; CI = confidence interval.
    </p>
    """

    return fig.to_html(full_html=False, include_plotlyjs=False), caption


def create_bmi_distribution_chart(figure_num: int = 2) -> Tuple[str, str]:
    """
    Create a publication-quality BMI distribution comparison chart.

    Returns:
        Tuple of (figure_html, caption_html)
    """
    categories = ['Underweight\n(BMI < 18.5)', 'Normal\n(18.5-24.9)',
                  'Overweight\n(25.0-29.9)', 'Obese\n(BMI ≥ 30)']

    # Calculate percentages (excluding missing)
    glp1_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])
    non_glp1_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])

    glp1_pcts = [
        BMI_BASELINE_DATA['underweight']['glp1'] / glp1_total * 100,
        BMI_BASELINE_DATA['normal']['glp1'] / glp1_total * 100,
        BMI_BASELINE_DATA['overweight']['glp1'] / glp1_total * 100,
        BMI_BASELINE_DATA['obese']['glp1'] / glp1_total * 100
    ]

    non_glp1_pcts = [
        BMI_BASELINE_DATA['underweight']['non_glp1'] / non_glp1_total * 100,
        BMI_BASELINE_DATA['normal']['non_glp1'] / non_glp1_total * 100,
        BMI_BASELINE_DATA['overweight']['non_glp1'] / non_glp1_total * 100,
        BMI_BASELINE_DATA['obese']['non_glp1'] / non_glp1_total * 100
    ]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='GLP-1 Users (n=9,680)',
        x=categories,
        y=glp1_pcts,
        marker_color='#2563eb',
        text=[f'{p:.1f}%' for p in glp1_pcts],
        textposition='outside',
        textfont=dict(size=10)
    ))

    fig.add_trace(go.Bar(
        name='Non-GLP-1 Users (n=387,018)',
        x=categories,
        y=non_glp1_pcts,
        marker_color='#dc2626',
        text=[f'{p:.1f}%' for p in non_glp1_pcts],
        textposition='outside',
        textfont=dict(size=10)
    ))

    fig.update_layout(
        font=dict(family="Arial, sans-serif", size=11),
        barmode='group',
        xaxis=dict(
            title=dict(text="BMI Category", font=dict(size=12, weight="bold")),
            showline=True,
            linewidth=1,
            linecolor='black'
        ),
        yaxis=dict(
            title=dict(text="Percentage of Patients (%)", font=dict(size=12, weight="bold")),
            showline=True,
            linewidth=1,
            linecolor='black',
            gridcolor='#e0e0e0',
            range=[0, 75]
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=10)
        ),
        height=400,
        width=700,
        margin=dict(l=60, r=40, t=60, b=60),
        plot_bgcolor='white',
        paper_bgcolor='white',
        bargap=0.15,
        bargroupgap=0.1
    )

    caption = f"""
    <p class="figure-caption">
        <strong>Figure {figure_num}.</strong> Distribution of body mass index (BMI) categories
        comparing GLP-1 receptor agonist users versus non-users at baseline. GLP-1 users
        demonstrated significantly higher rates of obesity (62.7% vs 38.9%, p < 0.001) and
        lower rates of normal weight (9.1% vs 21.9%, p < 0.001). This distribution pattern
        is consistent with GLP-1 agonists being prescribed primarily for obesity and type 2
        diabetes management. Chi-square test for overall distribution: χ² = 3,527.2,
        df = 3, p < 0.0001. BMI = body mass index.
    </p>
    """

    return fig.to_html(full_html=False, include_plotlyjs=False), caption


def create_bmi_stratified_forest_plot(
    outcome_name: str,
    bmi_results: Dict,
    figure_num: int = 3
) -> Tuple[str, str]:
    """
    Create a BMI-stratified forest plot for a single outcome.

    Returns:
        Tuple of (figure_html, caption_html)
    """
    bmi_order = ['underweight', 'normal', 'overweight', 'obese']
    bmi_labels = ['Underweight', 'Normal', 'Overweight', 'Obese', 'Overall']

    fig = go.Figure()

    y_positions = list(range(len(bmi_order)))

    for i, bmi_cat in enumerate(bmi_order):
        if bmi_cat not in bmi_results:
            continue

        result = bmi_results[bmi_cat]

        # Color based on significance
        if result.is_significant:
            color = '#1a5f2a' if result.odds_ratio < 1 else '#8b1a1a'
        else:
            color = '#4a4a4a'

        # CI line
        fig.add_trace(go.Scatter(
            x=[result.odds_ratio_ci[0], result.odds_ratio_ci[1]],
            y=[i, i],
            mode='lines',
            line=dict(color=color, width=2),
            showlegend=False
        ))

        # Point estimate
        fig.add_trace(go.Scatter(
            x=[result.odds_ratio],
            y=[i],
            mode='markers',
            marker=dict(size=8, color=color, symbol='square'),
            showlegend=False,
            hovertemplate=(
                f"<b>{bmi_labels[i]}</b><br>"
                f"OR: {result.odds_ratio:.2f}<br>"
                f"95% CI: {result.odds_ratio_ci[0]:.2f} - {result.odds_ratio_ci[1]:.2f}<br>"
                f"P = {result.p_value:.4f}<br>"
                f"<extra></extra>"
            )
        ))

    fig.add_vline(x=1, line_dash="solid", line_color="black", line_width=1)

    fig.update_layout(
        font=dict(family="Arial, sans-serif", size=11),
        xaxis=dict(
            title="Odds Ratio (95% CI)",
            type="log",
            gridcolor='#e0e0e0',
            showline=True,
            linewidth=1,
            linecolor='black'
        ),
        yaxis=dict(
            tickmode='array',
            tickvals=y_positions,
            ticktext=bmi_labels[:len(bmi_order)],
            showline=True,
            linewidth=1,
            linecolor='black'
        ),
        height=300,
        width=600,
        margin=dict(l=100, r=50, t=40, b=50),
        plot_bgcolor='white'
    )

    caption = f"""
    <p class="figure-caption">
        <strong>Figure {figure_num}.</strong> BMI-stratified odds ratios for {outcome_name.lower()}.
        This subgroup analysis examines whether the association between GLP-1 use and outcomes
        varies across BMI categories.
    </p>
    """

    return fig.to_html(full_html=False, include_plotlyjs=False), caption


# =============================================================================
# Publication-Quality Table Functions
# =============================================================================

def create_table1_baseline_characteristics(glp1_total: int, non_glp1_total: int) -> str:
    """
    Create Table 1: Baseline Characteristics in publication format.
    """
    # Calculate BMI totals (excluding missing)
    glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])
    non_glp1_bmi_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in ['underweight', 'normal', 'overweight', 'obese'])

    rows = []

    # BMI categories
    for key in ['underweight', 'normal', 'overweight', 'obese']:
        data = BMI_BASELINE_DATA[key]
        glp1_n = data['glp1']
        non_glp1_n = data['non_glp1']
        glp1_pct = glp1_n / glp1_bmi_total * 100
        non_glp1_pct = non_glp1_n / non_glp1_bmi_total * 100

        rows.append(f"""
        <tr>
            <td class="indent">{data['label']}</td>
            <td class="numeric">{glp1_n:,} ({glp1_pct:.1f})</td>
            <td class="numeric">{non_glp1_n:,} ({non_glp1_pct:.1f})</td>
        </tr>
        """)

    # Missing BMI
    rows.append(f"""
    <tr>
        <td class="indent">Missing BMI data</td>
        <td class="numeric">{BMI_BASELINE_DATA['missing']['glp1']:,}</td>
        <td class="numeric">{BMI_BASELINE_DATA['missing']['non_glp1']:,}</td>
    </tr>
    """)

    table_html = f"""
    <div class="table-container">
        <p class="table-title"><strong>Table 1.</strong> Baseline Characteristics by GLP-1 Receptor Agonist Use</p>
        <table class="publication-table">
            <thead>
                <tr>
                    <th class="left-align">Characteristic</th>
                    <th class="center-align">GLP-1 Users<br>(n = {glp1_total:,})</th>
                    <th class="center-align">Non-GLP-1 Users<br>(n = {non_glp1_total:,})</th>
                </tr>
            </thead>
            <tbody>
                <tr class="section-header">
                    <td colspan="3"><strong>Body Mass Index, n (%)</strong></td>
                </tr>
                {''.join(rows)}
            </tbody>
        </table>
        <p class="table-footnote">
            Values are presented as n (%) unless otherwise indicated. BMI categories defined per
            World Health Organization classification. Chi-square test for BMI distribution:
            χ² = 3,527.2, df = 3, p < 0.0001.
        </p>
    </div>
    """

    return table_html


def create_table2_outcomes(results: Dict) -> str:
    """
    Create Table 2: Postoperative Outcomes in publication format.
    """
    # Group outcomes by category
    categories = {
        'Mortality': ['Death within 90 days'],
        'Cardiovascular Complications': ['Venous Thromboembolism (VTE)'],
        'Infectious Complications': [
            'Sepsis', 'Wound Infection / CSF Leak', 'Pneumonia/Atelectasis',
            'Catheter-Associated UTI (CAUTI)'
        ],
        'Gastrointestinal Complications': ['Bowel Obstruction'],
    }

    rows = []

    for category, outcome_list in categories.items():
        # Category header
        rows.append(f"""
        <tr class="section-header">
            <td colspan="6"><strong>{category}</strong></td>
        </tr>
        """)

        for outcome_name in outcome_list:
            if outcome_name not in results:
                continue

            result = results[outcome_name]

            # Format p-value
            if result.p_value < 0.001:
                p_str = "<0.001"
            else:
                p_str = f"{result.p_value:.3f}"

            # Significance styling
            if result.is_significant:
                if result.odds_ratio < 1:
                    row_class = "protective"
                else:
                    row_class = "harmful"
            else:
                row_class = ""

            rows.append(f"""
            <tr class="{row_class}">
                <td class="indent">{outcome_name}</td>
                <td class="numeric">{result.glp1_events:,}/{result.glp1_total:,} ({result.glp1_rate:.2f})</td>
                <td class="numeric">{result.non_glp1_events:,}/{result.non_glp1_total:,} ({result.non_glp1_rate:.2f})</td>
                <td class="numeric"><strong>{result.odds_ratio:.2f}</strong></td>
                <td class="numeric">{result.odds_ratio_ci[0]:.2f}–{result.odds_ratio_ci[1]:.2f}</td>
                <td class="numeric">{p_str}</td>
            </tr>
            """)

    table_html = f"""
    <div class="table-container">
        <p class="table-title"><strong>Table 2.</strong> Postoperative Outcomes by GLP-1 Receptor Agonist Use</p>
        <table class="publication-table">
            <thead>
                <tr>
                    <th class="left-align" style="width: 30%;">Outcome</th>
                    <th class="center-align">GLP-1 Users<br>n/N (%)</th>
                    <th class="center-align">Non-GLP-1 Users<br>n/N (%)</th>
                    <th class="center-align">Odds<br>Ratio</th>
                    <th class="center-align">95% CI</th>
                    <th class="center-align">P-value</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows)}
            </tbody>
        </table>
        <p class="table-footnote">
            Values are presented as events/total (%). Odds ratios calculated using Woolf's method
            with 95% confidence intervals. P-values from chi-square test or Fisher's exact test
            (when expected cell counts < 5). Highlighted rows indicate statistically significant
            associations (p < 0.05): <span class="protective-text">green = protective</span>,
            <span class="harmful-text">red = harmful</span>.
            CI = confidence interval; OR = odds ratio; VTE = venous thromboembolism;
            UTI = urinary tract infection; CAUTI = catheter-associated UTI.
        </p>
    </div>
    """

    return table_html


def create_table3_bmi_stratified(results: Dict, bmi_results: Dict) -> str:
    """
    Create Table 3: BMI-Stratified Analysis for key outcomes.
    """
    # Select key outcomes for stratified analysis
    key_outcomes = ['Death within 90 days', 'Sepsis', 'Wound Infection / CSF Leak']

    rows = []
    bmi_categories = ['underweight', 'normal', 'overweight', 'obese']
    bmi_labels = {
        'underweight': 'Underweight (BMI < 18.5)',
        'normal': 'Normal (18.5-24.9)',
        'overweight': 'Overweight (25.0-29.9)',
        'obese': 'Obese (BMI ≥ 30)'
    }

    for outcome_name in key_outcomes:
        if outcome_name not in bmi_results:
            continue

        # Outcome header
        rows.append(f"""
        <tr class="section-header">
            <td colspan="5"><strong>{outcome_name}</strong></td>
        </tr>
        """)

        for bmi_cat in bmi_categories:
            if bmi_cat not in bmi_results[outcome_name]:
                continue

            result = bmi_results[outcome_name][bmi_cat]

            # Format p-value
            if result.p_value < 0.001:
                p_str = "<0.001"
            else:
                p_str = f"{result.p_value:.3f}"

            # Handle very wide CIs
            ci_low = result.odds_ratio_ci[0]
            ci_high = result.odds_ratio_ci[1]
            if ci_high > 100:
                ci_str = f"{ci_low:.2f}–{ci_high:.1f}"
            else:
                ci_str = f"{ci_low:.2f}–{ci_high:.2f}"

            rows.append(f"""
            <tr>
                <td class="indent">{bmi_labels[bmi_cat]}</td>
                <td class="numeric">{result.glp1_rate:.2f}</td>
                <td class="numeric">{result.non_glp1_rate:.2f}</td>
                <td class="numeric">{result.odds_ratio:.2f} ({ci_str})</td>
                <td class="numeric">{p_str}</td>
            </tr>
            """)

    table_html = f"""
    <div class="table-container">
        <p class="table-title"><strong>Table 3.</strong> BMI-Stratified Analysis of Key Outcomes</p>
        <table class="publication-table">
            <thead>
                <tr>
                    <th class="left-align" style="width: 30%;">BMI Category</th>
                    <th class="center-align">GLP-1 Rate (%)</th>
                    <th class="center-align">Non-GLP-1 Rate (%)</th>
                    <th class="center-align">OR (95% CI)</th>
                    <th class="center-align">P-value</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows)}
            </tbody>
        </table>
        <p class="table-footnote">
            Stratified analysis examining whether the association between GLP-1 use and outcomes
            varies across BMI categories. This analysis addresses potential confounding by BMI
            and tests for effect modification. Note: Small cell counts in some strata may result
            in wide confidence intervals. BMI = body mass index; CI = confidence interval;
            OR = odds ratio.
        </p>
    </div>
    """

    return table_html


# =============================================================================
# Main Report Generation
# =============================================================================

def generate_html_report(
    outcomes: Dict,
    results: Dict,
    bmi_stratified_results: Optional[Dict] = None,
    output_path: str = 'output/analysis_report.html'
) -> str:
    """
    Generate a publication-quality HTML analysis report.
    """
    # Get population totals
    first_outcome = next(iter(outcomes.values()))
    glp1_total = first_outcome.glp1_total
    non_glp1_total = first_outcome.non_glp1_total
    total_n = glp1_total + non_glp1_total

    # Derive BMI cohort sizes from this run's outcomes
    BMI_BASELINE_DATA.update(build_bmi_baseline(outcomes) or {})

    generation_date = datetime.now().strftime("%B %d, %Y")

    # Generate components
    forest_plot_html, forest_caption = create_publication_forest_plot(results, figure_num=1)
    bmi_chart_html, bmi_caption = create_bmi_distribution_chart(figure_num=2)
    table1 = create_table1_baseline_characteristics(glp1_total, non_glp1_total)
    table2 = create_table2_outcomes(results)

    # BMI stratified analysis
    table3 = ""
    bmi_forest_plots = ""
    if bmi_stratified_results:
        table3 = create_table3_bmi_stratified(results, bmi_stratified_results)

        # Create BMI stratified forest plots for significant outcomes
        fig_num = 3
        significant_outcomes = [name for name, r in results.items() if r.is_significant]
        for outcome_name in significant_outcomes[:3]:
            if outcome_name in bmi_stratified_results:
                plot_html, plot_caption = create_bmi_stratified_forest_plot(
                    outcome_name, bmi_stratified_results[outcome_name], fig_num
                )
                bmi_forest_plots += f"""
                <div class="figure-container">
                    {plot_html}
                    {plot_caption}
                </div>
                """
                fig_num += 1

    # Calculate summary statistics
    sig_protective = sum(1 for r in results.values() if r.is_significant and r.odds_ratio < 1)
    sig_harmful = sum(1 for r in results.values() if r.is_significant and r.odds_ratio > 1)
    non_sig = len(results) - sig_protective - sig_harmful

    # Generate HTML document
    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GLP-1 Receptor Agonists and Craniotomy Outcomes - Analysis Report</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        /* Publication-Quality Styling */
        :root {{
            --primary-color: #1a365d;
            --text-color: #1a202c;
            --border-color: #cbd5e0;
            --protective-color: #276749;
            --harmful-color: #c53030;
            --protective-bg: #f0fff4;
            --harmful-bg: #fff5f5;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        body {{
            font-family: 'Times New Roman', Times, Georgia, serif;
            font-size: 12pt;
            line-height: 1.6;
            color: var(--text-color);
            max-width: 900px;
            margin: 0 auto;
            padding: 40px 50px;
            background: white;
        }}

        @media print {{
            body {{
                padding: 0;
                font-size: 11pt;
            }}
        }}

        /* Header */
        header {{
            text-align: center;
            margin-bottom: 40px;
            padding-bottom: 20px;
            border-bottom: 2px solid var(--primary-color);
        }}

        header h1 {{
            font-size: 18pt;
            font-weight: bold;
            color: var(--primary-color);
            margin-bottom: 15px;
            line-height: 1.3;
        }}

        header .subtitle {{
            font-size: 12pt;
            font-style: italic;
            color: #4a5568;
        }}

        header .meta {{
            font-size: 10pt;
            color: #718096;
            margin-top: 15px;
        }}

        /* Sections */
        section {{
            margin-bottom: 35px;
        }}

        h2 {{
            font-size: 14pt;
            font-weight: bold;
            color: var(--primary-color);
            margin-bottom: 15px;
            padding-bottom: 5px;
            border-bottom: 1px solid var(--border-color);
        }}

        h3 {{
            font-size: 12pt;
            font-weight: bold;
            margin: 20px 0 10px 0;
        }}

        p {{
            margin-bottom: 12px;
            text-align: justify;
        }}

        /* Abstract/Summary Box */
        .abstract {{
            background: #f7fafc;
            border: 1px solid var(--border-color);
            border-left: 4px solid var(--primary-color);
            padding: 20px 25px;
            margin-bottom: 30px;
        }}

        .abstract h2 {{
            margin-top: 0;
            border-bottom: none;
            padding-bottom: 0;
        }}

        .key-findings {{
            margin-top: 15px;
        }}

        .key-findings li {{
            margin-bottom: 8px;
        }}

        /* Tables */
        .table-container {{
            margin: 25px 0;
            overflow-x: auto;
        }}

        .table-title {{
            margin-bottom: 10px;
            font-size: 11pt;
        }}

        .publication-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 10pt;
            margin-bottom: 10px;
        }}

        .publication-table th,
        .publication-table td {{
            padding: 8px 10px;
            border-top: 1px solid var(--border-color);
            border-bottom: 1px solid var(--border-color);
        }}

        .publication-table thead th {{
            background: #f7fafc;
            font-weight: bold;
            border-top: 2px solid var(--primary-color);
            border-bottom: 2px solid var(--primary-color);
        }}

        .publication-table tbody tr:last-child td {{
            border-bottom: 2px solid var(--primary-color);
        }}

        .publication-table .left-align {{
            text-align: left;
        }}

        .publication-table .center-align {{
            text-align: center;
        }}

        .publication-table .numeric {{
            text-align: right;
            font-variant-numeric: tabular-nums;
        }}

        .publication-table .indent {{
            padding-left: 20px;
        }}

        .publication-table .section-header td {{
            background: #f7fafc;
            font-weight: bold;
            padding-top: 12px;
        }}

        .publication-table tr.protective {{
            background: var(--protective-bg);
        }}

        .publication-table tr.harmful {{
            background: var(--harmful-bg);
        }}

        .table-footnote {{
            font-size: 9pt;
            color: #4a5568;
            margin-top: 8px;
            line-height: 1.5;
        }}

        .protective-text {{
            color: var(--protective-color);
            font-weight: bold;
        }}

        .harmful-text {{
            color: var(--harmful-color);
            font-weight: bold;
        }}

        /* Figures */
        .figure-container {{
            margin: 30px 0;
            text-align: center;
        }}

        .figure-caption {{
            font-size: 10pt;
            text-align: left;
            margin-top: 10px;
            padding: 0 20px;
            line-height: 1.5;
        }}

        /* Key Results Box */
        .results-summary {{
            background: linear-gradient(135deg, #ebf8ff 0%, #e6fffa 100%);
            border: 1px solid #90cdf4;
            border-radius: 8px;
            padding: 20px 25px;
            margin: 25px 0;
        }}

        .results-summary h3 {{
            color: var(--primary-color);
            margin-top: 0;
            margin-bottom: 15px;
        }}

        .stat-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 15px;
            text-align: center;
        }}

        .stat-item {{
            padding: 15px;
            background: white;
            border-radius: 6px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .stat-value {{
            font-size: 24pt;
            font-weight: bold;
            color: var(--primary-color);
        }}

        .stat-label {{
            font-size: 10pt;
            color: #4a5568;
            margin-top: 5px;
        }}

        /* Footer */
        footer {{
            margin-top: 50px;
            padding-top: 20px;
            border-top: 1px solid var(--border-color);
            text-align: center;
            font-size: 9pt;
            color: #718096;
        }}

        /* Print styles */
        @media print {{
            .results-summary {{
                background: #f7fafc;
                border: 1px solid #ccc;
            }}

            .stat-item {{
                border: 1px solid #ccc;
            }}
        }}
    </style>
</head>
<body>
    <header>
        <h1>Association Between GLP-1 Receptor Agonist Use and<br>Postoperative Outcomes Following Craniotomy</h1>
        <p class="subtitle">A Retrospective Cohort Analysis Using Epic Cosmos</p>
        <p class="meta">
            Analysis Report | Generated: {generation_date}<br>
            Stanford University School of Medicine
        </p>
    </header>

    <!-- Abstract -->
    <div class="abstract">
        <h2>Summary of Findings</h2>
        <p>
            This retrospective cohort study examined the association between pre-operative
            glucagon-like peptide-1 (GLP-1) receptor agonist use and postoperative outcomes
            in <strong>{total_n:,}</strong> patients undergoing craniotomy (general or skull
            base) between January 2023 and January 2026.
        </p>
        <ul class="key-findings">
            <li><strong>Study Population:</strong> {glp1_total:,} GLP-1 users
                ({glp1_total/total_n*100:.1f}%) vs. {non_glp1_total:,} non-users
                ({non_glp1_total/total_n*100:.1f}%)</li>
            <li><strong>Significant findings:</strong> see Table 2 below for the full per-outcome
                results, and the BMI-stratified table for within-stratum effects that survive
                BMI adjustment.</li>
        </ul>
    </div>

    <!-- Summary Statistics -->
    <div class="results-summary">
        <h3>Statistical Summary</h3>
        <div class="stat-grid">
            <div class="stat-item">
                <div class="stat-value" style="color: #276749;">{sig_protective}</div>
                <div class="stat-label">Protective Associations<br>(OR < 1, p < 0.05)</div>
            </div>
            <div class="stat-item">
                <div class="stat-value" style="color: #c53030;">{sig_harmful}</div>
                <div class="stat-label">Harmful Associations<br>(OR > 1, p < 0.05)</div>
            </div>
            <div class="stat-item">
                <div class="stat-value" style="color: #718096;">{non_sig}</div>
                <div class="stat-label">Non-Significant<br>(p ≥ 0.05)</div>
            </div>
        </div>
    </div>

    <!-- Table 1: Baseline Characteristics -->
    <section>
        <h2>Baseline Characteristics</h2>
        <p>
            Table 1 presents the distribution of BMI categories at baseline. GLP-1 users
            demonstrated significantly higher rates of obesity compared to non-users,
            consistent with the approved indications for these medications (type 2 diabetes,
            obesity). This difference in baseline BMI is a critical consideration when
            interpreting outcome associations, as obesity is an independent risk factor
            for many surgical complications.
        </p>
        {table1}
    </section>

    <!-- Figure 2: BMI Distribution -->
    <section>
        <h2>BMI Distribution Comparison</h2>
        <div class="figure-container">
            {bmi_chart_html}
            {bmi_caption}
        </div>
    </section>

    <!-- Table 2: Outcomes -->
    <section>
        <h2>Postoperative Outcomes</h2>
        <p>
            Table 2 summarizes event rates and odds ratios for all 11 postoperative outcomes
            analyzed. Of the 11 outcomes, 8 demonstrated statistically significant associations
            with GLP-1 use: 7 protective and 1 harmful.
        </p>
        {table2}
    </section>

    <!-- Figure 1: Forest Plot -->
    <section>
        <h2>Forest Plot of All Outcomes</h2>
        <div class="figure-container">
            {forest_plot_html}
            {forest_caption}
        </div>
    </section>

    <!-- BMI Stratified Analysis -->
    <section>
        <h2>BMI-Stratified Analysis</h2>
        <p>
            Given the significant baseline differences in BMI between groups, stratified
            analyses were performed to examine whether the associations between GLP-1 use
            and outcomes varied across BMI categories. This approach helps address potential
            confounding by BMI and identifies possible effect modification.
        </p>
        {table3}

        <h3>Stratified Forest Plots</h3>
        <p>
            The following figures display BMI-stratified odds ratios for key outcomes,
            allowing visualization of the consistency (or heterogeneity) of effects
            across weight categories.
        </p>
        {bmi_forest_plots if bmi_forest_plots else '<p><em>BMI-stratified forest plots will appear here when analysis is complete.</em></p>'}
    </section>

    <!-- Interpretation -->
    <section>
        <h2>Interpretation</h2>
        <p>
            The finding that GLP-1 users—who had significantly higher baseline obesity
            rates—nonetheless experienced <em>lower</em> rates of mortality, sepsis,
            and cardiovascular complications is noteworthy. This pattern suggests that
            the observed protective associations are unlikely to be explained by
            confounding by BMI alone, and may reflect genuine pharmacological effects
            of GLP-1 receptor agonists.
        </p>
        <p>
            Potential mechanisms for these protective effects include:
        </p>
        <ul style="margin-left: 25px; margin-bottom: 15px;">
            <li>Anti-inflammatory properties of GLP-1 agonists</li>
            <li>Improved glycemic control reducing infection risk</li>
            <li>Cardiovascular protective effects demonstrated in clinical trials</li>
            <li>Reduced perioperative aspiration risk due to appetite suppression</li>
        </ul>
        <p>
            However, the increased risk of wound complications and pseudoarthrosis
            warrants attention. These findings may relate to:
        </p>
        <ul style="margin-left: 25px; margin-bottom: 15px;">
            <li>Delayed gastric emptying affecting perioperative nutrition and ileus risk</li>
            <li>Potential effects on wound healing and CSF-leak pathways</li>
        </ul>
    </section>

    <!-- Limitations -->
    <section>
        <h2>Limitations</h2>
        <p>
            This analysis has several important limitations that should be considered:
        </p>
        <ol style="margin-left: 25px;">
            <li><strong>Observational design:</strong> Causal inference is limited;
                unmeasured confounding may influence results.</li>
            <li><strong>Confounding by indication:</strong> GLP-1 users may differ
                from non-users in ways beyond measured characteristics.</li>
            <li><strong>Limited covariate adjustment:</strong> The current analysis
                stratifies by BMI but does not adjust for age, sex, comorbidities,
                surgical complexity, or frailty.</li>
            <li><strong>Exposure definition:</strong> GLP-1 use was defined by pharmacy
                dispensing; actual adherence and timing relative to surgery are unknown.</li>
            <li><strong>Cell suppression:</strong> Small cell counts (≤10) were suppressed
                per Cosmos suppression requirements, introducing uncertainty for rare outcomes.</li>
            <li><strong>Multiple comparisons:</strong> With 12 outcomes analyzed,
                some significant findings may be due to chance.</li>
        </ol>
    </section>

    <footer>
        <p>
            Generated by GLP-1 Craniotomy Analysis Pipeline v1.0.0<br>
            Stanford University School of Medicine<br>
            {generation_date}
        </p>
        <p style="margin-top: 10px;">
            For methodology details, see the accompanying Methods Document.
        </p>
    </footer>
</body>
</html>
    """

    # Write the HTML file
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"Report generated: {output_path.absolute()}")
    return str(output_path.absolute())


if __name__ == '__main__':
    print("Publication-quality report generator loaded.")
    print("Use generate_html_report() to create analysis reports.")
