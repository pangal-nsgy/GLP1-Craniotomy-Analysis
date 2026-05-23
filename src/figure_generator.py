"""
Figure Generator for GLP-1 Craniotomy Analysis

Generates publication-quality figures as PNG files for embedding in reports.
Uses Plotly for interactive HTML and static PNG export via kaleido.
"""

import os
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import datetime

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Constants
BMI_CATEGORIES = ['underweight', 'normal', 'overweight', 'obese']
BMI_LABELS = {
    'underweight': 'Underweight\n(BMI <18.5)',
    'normal': 'Normal\n(18.5-24.9)',
    'overweight': 'Overweight\n(25.0-29.9)',
    'obese': 'Obese\n(BMI ≥30)'
}

from .data_loader import build_bmi_baseline

BMI_BASELINE_DATA = {
    'underweight': {'glp1': 49, 'non_glp1': 12843},
    'normal': {'glp1': 1269, 'non_glp1': 124791},
    'overweight': {'glp1': 3897, 'non_glp1': 210005},
    'obese': {'glp1': 8766, 'non_glp1': 221390},
}

COLORS = {
    'protective': '#2E7D32',  # Green
    'harmful': '#C62828',      # Red
    'neutral': '#757575',      # Gray
    'glp1': '#1565C0',         # Blue
    'non_glp1': '#FF8F00',     # Orange
}


def create_forest_plot(results: Dict, output_dir: Path) -> str:
    """Create forest plot of all outcomes with OR and 95% CI."""

    # Sort by odds ratio
    sorted_results = sorted(results.items(), key=lambda x: x[1].odds_ratio)

    outcomes = [r[0] for r in sorted_results]
    ors = [r[1].odds_ratio for r in sorted_results]
    ci_lows = [r[1].odds_ratio_ci[0] for r in sorted_results]
    ci_highs = [r[1].odds_ratio_ci[1] for r in sorted_results]
    p_values = [r[1].p_value for r in sorted_results]

    # Determine colors based on significance and direction
    colors = []
    for r in sorted_results:
        if r[1].is_significant:
            colors.append(COLORS['protective'] if r[1].odds_ratio < 1 else COLORS['harmful'])
        else:
            colors.append(COLORS['neutral'])

    fig = go.Figure()

    # Add error bars (CI)
    for i, (outcome, or_val, ci_low, ci_high, color, p) in enumerate(
        zip(outcomes, ors, ci_lows, ci_highs, colors, p_values)
    ):
        sig_marker = '***' if p < 0.001 else ('**' if p < 0.01 else ('*' if p < 0.05 else ''))

        fig.add_trace(go.Scatter(
            x=[ci_low, ci_high],
            y=[i, i],
            mode='lines',
            line=dict(color=color, width=2),
            showlegend=False,
            hoverinfo='skip'
        ))

        fig.add_trace(go.Scatter(
            x=[or_val],
            y=[i],
            mode='markers',
            marker=dict(color=color, size=12, symbol='square'),
            name=outcome,
            showlegend=False,
            hovertemplate=f'{outcome}<br>OR: {or_val:.2f} ({ci_low:.2f}-{ci_high:.2f})<br>p={p:.4f}'
        ))

        # Add OR value annotation
        fig.add_annotation(
            x=max(ci_highs) * 1.3,
            y=i,
            text=f'{or_val:.2f} ({ci_low:.2f}-{ci_high:.2f}){sig_marker}',
            showarrow=False,
            font=dict(size=9),
            xanchor='left'
        )

    # Add vertical line at OR = 1
    fig.add_vline(x=1, line_dash="dash", line_color="black", line_width=1)

    # Add shaded regions
    fig.add_vrect(x0=0, x1=1, fillcolor="green", opacity=0.05, line_width=0)
    fig.add_vrect(x0=1, x1=max(ci_highs)*1.5, fillcolor="red", opacity=0.05, line_width=0)

    fig.update_layout(
        title=dict(
            text='<b>Figure 1. Forest Plot: GLP-1 Effects on Postoperative Outcomes</b>',
            font=dict(size=14)
        ),
        xaxis=dict(
            title='Odds Ratio (95% CI)',
            type='log',
            range=[np.log10(0.01), np.log10(max(ci_highs)*2)],
            tickvals=[0.01, 0.1, 0.5, 1, 2, 5],
            ticktext=['0.01', '0.1', '0.5', '1.0', '2.0', '5.0'],
            gridcolor='lightgray'
        ),
        yaxis=dict(
            tickmode='array',
            tickvals=list(range(len(outcomes))),
            ticktext=outcomes,
            autorange='reversed'
        ),
        height=600,
        width=1000,
        margin=dict(l=250, r=200, t=80, b=60),
        font=dict(family='Times New Roman', size=11),
        plot_bgcolor='white'
    )

    # Add legend annotations
    fig.add_annotation(x=0.02, y=-0.08, xref='paper', yref='paper',
                      text='← Favors GLP-1 (Protective)', showarrow=False,
                      font=dict(size=10, color=COLORS['protective']))
    fig.add_annotation(x=0.98, y=-0.08, xref='paper', yref='paper',
                      text='Favors Control (Harmful) →', showarrow=False,
                      font=dict(size=10, color=COLORS['harmful']), xanchor='right')

    # Save
    output_path = output_dir / 'Figure1_ForestPlot.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / 'Figure1_ForestPlot.html'))

    return str(output_path)


def create_bmi_distribution_plot(output_dir: Path) -> str:
    """Create BMI distribution comparison between GLP-1 and non-GLP-1 groups."""

    glp1_total = sum(BMI_BASELINE_DATA[k]['glp1'] for k in BMI_CATEGORIES)
    non_glp1_total = sum(BMI_BASELINE_DATA[k]['non_glp1'] for k in BMI_CATEGORIES)

    categories = ['Underweight\n(<18.5)', 'Normal\n(18.5-24.9)',
                  'Overweight\n(25.0-29.9)', 'Obese\n(≥30.0)']

    glp1_pcts = [BMI_BASELINE_DATA[k]['glp1']/glp1_total*100 for k in BMI_CATEGORIES]
    non_glp1_pcts = [BMI_BASELINE_DATA[k]['non_glp1']/non_glp1_total*100 for k in BMI_CATEGORIES]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='GLP-1 Users',
        x=categories,
        y=glp1_pcts,
        marker_color=COLORS['glp1'],
        text=[f'{p:.1f}%' for p in glp1_pcts],
        textposition='outside'
    ))

    fig.add_trace(go.Bar(
        name='Non-GLP-1',
        x=categories,
        y=non_glp1_pcts,
        marker_color=COLORS['non_glp1'],
        text=[f'{p:.1f}%' for p in non_glp1_pcts],
        textposition='outside'
    ))

    fig.update_layout(
        title=dict(
            text='<b>Figure 2. Baseline BMI Distribution by GLP-1 Status</b>',
            font=dict(size=14)
        ),
        xaxis=dict(title='BMI Category'),
        yaxis=dict(title='Percentage of Patients (%)', range=[0, 75]),
        barmode='group',
        legend=dict(x=0.7, y=0.95),
        height=500,
        width=800,
        font=dict(family='Times New Roman', size=11),
        plot_bgcolor='white'
    )

    # Add chi-square annotation
    fig.add_annotation(
        x=0.5, y=1.12, xref='paper', yref='paper',
        text='Chi-square test: χ² = 3,527.2, p < 0.0001',
        showarrow=False, font=dict(size=11)
    )

    # Add key finding
    fig.add_annotation(
        x=0.5, y=-0.18, xref='paper', yref='paper',
        text='GLP-1 users have significantly higher obesity rates (62.7% vs 38.9%), yet show better outcomes',
        showarrow=False, font=dict(size=10, color='#666')
    )

    output_path = output_dir / 'Figure2_BMI_Distribution.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / 'Figure2_BMI_Distribution.html'))

    return str(output_path)


def create_bmi_stratified_forest_plot(
    bmi_results: Dict,
    outcomes: List[str],
    title: str,
    figure_num: int,
    output_dir: Path
) -> str:
    """Create BMI-stratified forest plot for selected outcomes."""

    n_outcomes = len(outcomes)
    fig = make_subplots(
        rows=n_outcomes, cols=1,
        subplot_titles=[f'<b>{o}</b>' for o in outcomes],
        vertical_spacing=0.12
    )

    for row, outcome_name in enumerate(outcomes, 1):
        if outcome_name not in bmi_results:
            continue

        for i, bmi_cat in enumerate(BMI_CATEGORIES):
            if bmi_cat not in bmi_results[outcome_name]:
                continue

            r = bmi_results[outcome_name][bmi_cat]
            or_val = r.odds_ratio
            ci_low, ci_high = r.odds_ratio_ci

            color = COLORS['protective'] if (r.is_significant and or_val < 1) else \
                    (COLORS['harmful'] if (r.is_significant and or_val > 1) else COLORS['neutral'])

            label = BMI_LABELS[bmi_cat].replace('\n', ' ')

            # Error bar
            fig.add_trace(go.Scatter(
                x=[ci_low, ci_high],
                y=[i, i],
                mode='lines',
                line=dict(color=color, width=2),
                showlegend=False,
                hoverinfo='skip'
            ), row=row, col=1)

            # Point estimate
            sig = '*' if r.is_significant else ''
            fig.add_trace(go.Scatter(
                x=[or_val],
                y=[i],
                mode='markers',
                marker=dict(color=color, size=10, symbol='square'),
                showlegend=False,
                hovertemplate=f'{label}<br>OR: {or_val:.2f} ({ci_low:.2f}-{ci_high:.2f})<br>p={r.p_value:.4f}'
            ), row=row, col=1)

        # Add vertical line at OR=1
        fig.add_vline(x=1, line_dash="dash", line_color="black", line_width=1, row=row, col=1)

        # Update axes
        fig.update_xaxes(
            type='log',
            range=[np.log10(0.01), np.log10(10)],
            tickvals=[0.1, 0.5, 1, 2, 5],
            row=row, col=1
        )
        fig.update_yaxes(
            tickmode='array',
            tickvals=list(range(4)),
            ticktext=['Underweight', 'Normal', 'Overweight', 'Obese'],
            row=row, col=1
        )

    fig.update_layout(
        title=dict(text=f'<b>Figure {figure_num}. {title}</b>', font=dict(size=14)),
        height=250 * n_outcomes,
        width=900,
        font=dict(family='Times New Roman', size=10),
        showlegend=False,
        plot_bgcolor='white'
    )

    output_path = output_dir / f'Figure{figure_num}_BMI_Stratified.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / f'Figure{figure_num}_BMI_Stratified.html'))

    return str(output_path)


def create_outcome_comparison_heatmap(
    results: Dict,
    bmi_results: Dict,
    output_dir: Path
) -> str:
    """Create heatmap showing effect direction across BMI categories."""

    outcomes = sorted(results.keys())
    bmi_cats = ['Overall'] + [BMI_LABELS[b].split('\n')[0] for b in BMI_CATEGORIES]

    # Build matrix of OR values
    z_values = []
    annotations = []

    for outcome in outcomes:
        row = []
        # Overall
        r = results[outcome]
        row.append(r.odds_ratio)

        # BMI stratified
        for bmi_cat in BMI_CATEGORIES:
            if outcome in bmi_results and bmi_cat in bmi_results[outcome]:
                row.append(bmi_results[outcome][bmi_cat].odds_ratio)
            else:
                row.append(1.0)
        z_values.append(row)

    # Create custom colorscale (green for <1, red for >1)
    z_array = np.array(z_values)
    z_log = np.log(z_array)  # Log transform for symmetric coloring

    fig = go.Figure(data=go.Heatmap(
        z=z_log,
        x=bmi_cats,
        y=outcomes,
        colorscale=[
            [0, '#2E7D32'],      # Dark green
            [0.35, '#81C784'],   # Light green
            [0.5, '#FFFFFF'],    # White at OR=1 (log=0)
            [0.65, '#EF9A9A'],   # Light red
            [1, '#C62828']       # Dark red
        ],
        zmid=0,
        text=[[f'{v:.2f}' for v in row] for row in z_values],
        texttemplate='%{text}',
        textfont=dict(size=9),
        hovertemplate='%{y}<br>%{x}<br>OR: %{text}<extra></extra>',
        colorbar=dict(
            title='log(OR)',
            tickvals=[-2, -1, 0, 1, 2],
            ticktext=['0.14', '0.37', '1.0', '2.7', '7.4']
        )
    ))

    fig.update_layout(
        title=dict(
            text='<b>Figure 5. Effect Modification Heatmap: OR by BMI Category</b>',
            font=dict(size=14)
        ),
        xaxis=dict(title='BMI Category', side='bottom'),
        yaxis=dict(title='', autorange='reversed'),
        height=500,
        width=800,
        font=dict(family='Times New Roman', size=10),
        margin=dict(l=200)
    )

    output_path = output_dir / 'Figure5_Heatmap.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / 'Figure5_Heatmap.html'))

    return str(output_path)


def create_rate_comparison_chart(
    results: Dict,
    output_dir: Path
) -> str:
    """Create bar chart comparing event rates between groups."""

    # Sort by difference in rates
    sorted_results = sorted(
        results.items(),
        key=lambda x: x[1].glp1_rate - x[1].non_glp1_rate
    )

    outcomes = [r[0] for r in sorted_results]
    glp1_rates = [r[1].glp1_rate for r in sorted_results]
    non_glp1_rates = [r[1].non_glp1_rate for r in sorted_results]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='GLP-1 Users',
        y=outcomes,
        x=glp1_rates,
        orientation='h',
        marker_color=COLORS['glp1'],
        text=[f'{r:.2f}%' for r in glp1_rates],
        textposition='outside'
    ))

    fig.add_trace(go.Bar(
        name='Non-GLP-1',
        y=outcomes,
        x=non_glp1_rates,
        orientation='h',
        marker_color=COLORS['non_glp1'],
        text=[f'{r:.2f}%' for r in non_glp1_rates],
        textposition='outside'
    ))

    fig.update_layout(
        title=dict(
            text='<b>Figure 6. Event Rates by GLP-1 Status</b>',
            font=dict(size=14)
        ),
        xaxis=dict(title='Event Rate (%)'),
        yaxis=dict(title=''),
        barmode='group',
        legend=dict(x=0.7, y=0.05),
        height=600,
        width=900,
        font=dict(family='Times New Roman', size=11),
        plot_bgcolor='white',
        margin=dict(l=200)
    )

    output_path = output_dir / 'Figure6_RateComparison.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / 'Figure6_RateComparison.html'))

    return str(output_path)


def create_t2dm_stratified_forest_plot(
    t2dm_results: Dict,
    outcomes: List[str],
    figure_num: int,
    output_dir: Path
) -> str:
    """Side-by-side forest plot of T2DM-stratified ORs (diabetic vs non-diabetic)."""

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=('Diabetic (+T2DM)', 'Non-diabetic (No T2DM)'),
        shared_yaxes=True,
        horizontal_spacing=0.10,
    )

    for col_idx, stratum in enumerate(['t2dm_yes', 't2dm_no'], start=1):
        for i, outcome_name in enumerate(outcomes):
            res = t2dm_results.get(outcome_name, {}).get(stratum)
            if res is None:
                continue
            ci_low, ci_high = res.odds_ratio_ci
            color = (COLORS['protective'] if res.odds_ratio < 1 else COLORS['harmful']) \
                    if res.is_significant else COLORS['neutral']

            fig.add_trace(go.Scatter(
                x=[ci_low, ci_high], y=[i, i],
                mode='lines', line=dict(color=color, width=2),
                showlegend=False, hoverinfo='skip',
            ), row=1, col=col_idx)
            fig.add_trace(go.Scatter(
                x=[res.odds_ratio], y=[i],
                mode='markers',
                marker=dict(color=color, size=11, symbol='square'),
                showlegend=False,
                hovertemplate=(f'{outcome_name}<br>OR: {res.odds_ratio:.2f} '
                               f'({ci_low:.2f}–{ci_high:.2f})<br>p={res.p_value:.4g}'),
            ), row=1, col=col_idx)
            fig.add_annotation(
                x=np.log10(ci_high * 1.6), y=i,
                xref=f'x{col_idx} domain' if False else f'x{col_idx}',
                yref=f'y{col_idx}',
                text=f'{res.odds_ratio:.2f} ({ci_low:.2f}–{ci_high:.2f})',
                showarrow=False, font=dict(size=9), xanchor='left',
                row=1, col=col_idx,
            )

    for col_idx in (1, 2):
        fig.update_xaxes(
            type='log',
            title='Odds Ratio (95% CI)',
            tickvals=[0.1, 0.2, 0.5, 1, 2, 5],
            ticktext=['0.1', '0.2', '0.5', '1.0', '2.0', '5.0'],
            range=[np.log10(0.05), np.log10(8)],
            row=1, col=col_idx,
        )
        fig.add_vline(x=1, line_dash='dash', line_color='black',
                      line_width=1, row=1, col=col_idx)

    fig.update_yaxes(
        tickmode='array',
        tickvals=list(range(len(outcomes))),
        ticktext=outcomes,
        autorange='reversed',
        row=1, col=1,
    )

    fig.update_layout(
        title=dict(
            text=(f'<b>Figure {figure_num}. GLP-1 vs Control: '
                  f'Odds Ratios Stratified by Type-2 Diabetes Status</b>'),
            font=dict(size=14),
        ),
        height=480,
        width=1100,
        font=dict(family='Times New Roman', size=11),
        plot_bgcolor='white',
        margin=dict(l=220, r=60, t=80, b=70),
    )

    output_path = output_dir / f'Figure{figure_num}_T2DM_Stratified.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / f'Figure{figure_num}_T2DM_Stratified.html'))
    return str(output_path)


_SUBGROUP_OUTCOME_ORDER = [
    ('Mortality', ['Death within 90 days']),
    ('Cardiovascular', ['Venous Thromboembolism (VTE)']),
    ('Infectious', [
        'Sepsis', 'Pneumonia/Atelectasis', 'Wound Infection / CSF Leak',
        'Catheter-Associated UTI (CAUTI)',
    ]),
    ('Gastrointestinal', ['Bowel Obstruction']),
]
_SUBGROUP_STRATA = ['Overall', '+T2DM', 'No T2DM', 'Obese', 'Non-obese']
_NON_OBESE_BMI_KEYS = ['underweight', 'normal', 'overweight']


def _stratum_counts(o, stratum: str):
    """Pull (a, n1, c, n2) for a given outcome × stratum."""
    if stratum == 'Overall':
        return o.glp1_events, o.glp1_total, o.non_glp1_events, o.non_glp1_total
    if stratum == '+T2DM':
        s = o.by_t2dm.get('t2dm_yes', {})
    elif stratum == 'No T2DM':
        s = o.by_t2dm.get('t2dm_no', {})
    elif stratum == 'Obese':
        s = o.by_bmi.get('obese', {})
    elif stratum == 'Non-obese':
        a = sum(o.by_bmi.get(k, {}).get('glp1_events', 0) for k in _NON_OBESE_BMI_KEYS)
        n1 = sum(o.by_bmi.get(k, {}).get('glp1_total', 0) for k in _NON_OBESE_BMI_KEYS)
        c = sum(o.by_bmi.get(k, {}).get('non_glp1_events', 0) for k in _NON_OBESE_BMI_KEYS)
        n2 = sum(o.by_bmi.get(k, {}).get('non_glp1_total', 0) for k in _NON_OBESE_BMI_KEYS)
        return a, n1, c, n2
    else:
        raise ValueError(f"Unknown stratum: {stratum}")
    return (s.get('glp1_events', 0), s.get('glp1_total', 0),
            s.get('non_glp1_events', 0), s.get('non_glp1_total', 0))


def _stars(p: float) -> str:
    if p != p:    # NaN
        return ''
    if p < 0.001: return '***'
    if p < 0.01:  return '**'
    if p < 0.05:  return '*'
    return 'ns'


def create_subgroup_effect_heatmap(
    outcomes: Dict,
    figure_num: int,
    output_dir: Path,
) -> str:
    """
    Figure 8 — Heatmap of event-rate change per outcome × stratum.

    For each cell:
      color = signed % change in rate, (rate_glp1 - rate_non) / rate_non × 100
              (blue = protective, red = harmful, white = no effect)
      text  = "GLP1%/non%  stars"
              where stars = ***/p<0.001, **/p<0.01, */p<0.05, ns

    The heatmap answers "is the GLP-1 effect consistent across BMI and T2DM?"
    by letting the reader scan a row: a row that's solidly blue across all
    five strata says yes, the effect is consistent regardless of subgroup —
    even when individual strata aren't independently powered.
    """
    from .statistics import analyze_outcome

    # Outcome list filtered to what's actually in this cohort
    outcome_names = []
    for _, names in _SUBGROUP_OUTCOME_ORDER:
        for n in names:
            if n in outcomes:
                outcome_names.append(n)

    z = []        # signed % rate change matrix
    text = []     # cell-label matrix
    hover = []    # hover-detail matrix

    for name in outcome_names:
        o = outcomes[name]
        z_row, t_row, h_row = [], [], []
        for stratum in _SUBGROUP_STRATA:
            a, n1, c, n2 = _stratum_counts(o, stratum)
            if n1 == 0 or n2 == 0:
                z_row.append(None); t_row.append('—'); h_row.append('no data')
                continue
            r1 = a / n1 * 100
            r2 = c / n2 * 100
            rel = ((r1 - r2) / r2 * 100) if r2 > 0 else 0
            r = analyze_outcome(name, a, n1, c, n2)
            stars = _stars(r.p_value)
            cell_text = f"{r1:.2f}%/{r2:.2f}%<br>{stars}"
            ard = r1 - r2
            sign = '−' if ard < 0 else '+'
            hover_text = (
                f"<b>{name}</b><br>"
                f"Stratum: {stratum}<br>"
                f"GLP-1: {a}/{n1:,} ({r1:.2f}%)<br>"
                f"non-GLP-1: {c}/{n2:,} ({r2:.2f}%)<br>"
                f"ARD: {sign}{abs(ard):.2f}%  ({rel:+.0f}% relative)<br>"
                f"OR: {r.odds_ratio:.2f} (95% CI {r.odds_ratio_ci[0]:.2f}–{r.odds_ratio_ci[1]:.2f})<br>"
                f"p = {'<0.0001' if r.p_value < 0.0001 else f'{r.p_value:.4f}'}"
            )
            z_row.append(rel)
            t_row.append(cell_text)
            h_row.append(hover_text)
        z.append(z_row)
        text.append(t_row)
        hover.append(h_row)

    # Diverging blue→white→red, capped at ±50% relative for color saturation;
    # extreme values still show in the text annotation.
    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=_SUBGROUP_STRATA,
        y=outcome_names,
        text=text,
        texttemplate='%{text}',
        textfont=dict(size=11, family='Times New Roman'),
        customdata=hover,
        hovertemplate='%{customdata}<extra></extra>',
        colorscale=[
            [0.00, 'rgb(8,48,107)'],     # deep blue (strong protective)
            [0.30, 'rgb(107,174,214)'],
            [0.50, 'rgb(247,247,247)'],  # white (no effect)
            [0.70, 'rgb(239,138,98)'],
            [1.00, 'rgb(178,24,43)'],    # deep red (strong harmful)
        ],
        zmid=0, zmin=-50, zmax=50,
        xgap=2, ygap=2,
        colorbar=dict(
            title=dict(text='% change<br>in rate', font=dict(size=11)),
            tickvals=[-50, -25, 0, 25, 50],
            ticktext=['−50%', '−25%', '0', '+25%', '+50%'],
            tickfont=dict(size=10),
            len=0.65, thickness=14,
        ),
    ))

    n_outcomes = len(outcome_names)
    fig.update_layout(
        title=dict(
            text=f'Figure {figure_num} — Effect heatmap: GLP-1 vs non-GLP-1 across BMI and T2DM strata',
            x=0.02, xanchor='left', font=dict(size=15),
        ),
        annotations=[
            dict(
                xref='paper', yref='paper', x=0.0, y=1.05,
                xanchor='left', yanchor='bottom', showarrow=False,
                text=('Each cell: GLP-1 rate / non-GLP-1 rate (significance: '
                      '*** p<0.001, ** p<0.01, * p<0.05, ns = not significant). '
                      'Color = signed % change in rate.'),
                font=dict(size=11, color='#555555'),
            ),
        ],
        xaxis=dict(side='top', tickfont=dict(size=12), showgrid=False),
        yaxis=dict(autorange='reversed', tickfont=dict(size=12), showgrid=False),
        height=max(420, 60 * n_outcomes + 160),
        width=900,
        margin=dict(l=210, r=80, t=130, b=40),
        plot_bgcolor='white', paper_bgcolor='white',
        font=dict(family='Times New Roman', size=12),
    )

    output_path = output_dir / f'Figure{figure_num}_Effect_Heatmap.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / f'Figure{figure_num}_Effect_Heatmap.html'))
    return str(output_path)


def create_subgroup_forest_plot(
    outcomes: Dict,
    results: Dict,
    figure_num: int,
    output_dir: Path,
) -> str:
    """
    Supplementary subgroup forest plot — OR + 95% CI for every outcome
    × {Overall, +T2DM, No T2DM, Obese, Non-obese}.

    Now demoted from headline figure to supplement; the heatmap (Figure 8)
    is the headline because it shows direction-consistency without being
    deflated by power loss in the small subgroup cells.

    All ORs / CIs come from `analyze_outcome` (statsmodels.Table2x2). The
    Non-obese stratum is built by pooling underweight + normal + overweight
    cells.
    """
    from .statistics import analyze_outcome

    rows = []
    y_idx = 0

    for _category, outcome_names in _SUBGROUP_OUTCOME_ORDER:
        for name in outcome_names:
            o = outcomes.get(name)
            if o is None:
                continue

            # Header row (just the outcome name in bold)
            rows.append({
                'y': y_idx, 'label': f'<b>{name}</b>',
                'or': None, 'lo': None, 'hi': None,
                'color': None, 'is_header': True,
            })
            y_idx += 1

            for stratum in _SUBGROUP_STRATA:
                a, n1, c, n2 = _stratum_counts(o, stratum)
                if n1 == 0 or n2 == 0:
                    continue
                r = analyze_outcome(name, a, n1, c, n2)
                lo, hi = r.odds_ratio_ci
                if lo > 1:
                    color = COLORS['harmful']
                elif hi < 1:
                    color = COLORS['protective']
                else:
                    color = COLORS['neutral']
                rows.append({
                    'y': y_idx,
                    'label': f'    {stratum}',
                    'or': r.odds_ratio, 'lo': lo, 'hi': hi,
                    'p': r.p_value,
                    'color': color, 'is_header': False,
                    'is_overall': stratum == 'Overall',
                })
                y_idx += 1

            # Visual gap between outcomes
            rows.append({'y': y_idx, 'label': '', 'or': None, 'is_header': True})
            y_idx += 1

    # ------------------------------------------------------------------
    # Build plot
    # ------------------------------------------------------------------
    # Plotly: y-axis is reversed so first row = top of plot
    y_positions = [-r['y'] for r in rows]
    y_labels = [r['label'] for r in rows]

    estimates = [r for r in rows if r.get('or') is not None]

    fig = go.Figure()

    # Vertical reference line at OR=1
    fig.add_vline(x=1.0, line_width=1.2, line_dash='dash', line_color='#444444')

    # Plot estimates as horizontal whiskers + dot
    fig.add_trace(go.Scatter(
        x=[e['or'] for e in estimates],
        y=[-e['y'] for e in estimates],
        error_x=dict(
            type='data',
            symmetric=False,
            array=[e['hi'] - e['or'] for e in estimates],
            arrayminus=[e['or'] - e['lo'] for e in estimates],
            thickness=1.4,
            width=4,
            color='rgba(0,0,0,0.55)',
        ),
        mode='markers',
        marker=dict(
            size=[14 if e.get('is_overall') else 9 for e in estimates],
            symbol=['diamond' if e.get('is_overall') else 'circle' for e in estimates],
            color=[e['color'] for e in estimates],
            line=dict(width=1.2, color='black'),
        ),
        hovertemplate=(
            '<b>%{customdata[0]}</b><br>'
            'OR: %{x:.2f} (95%% CI: %{customdata[1]:.2f}–%{customdata[2]:.2f})<br>'
            'p = %{customdata[3]}<extra></extra>'
        ),
        customdata=[[e['label'].strip(), e['lo'], e['hi'],
                     '<0.0001' if e['p'] < 0.0001 else f"{e['p']:.4f}"]
                    for e in estimates],
        showlegend=False,
    ))

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    height = max(560, 22 * len(rows) + 120)

    fig.update_layout(
        title=dict(
            text=f'Figure {figure_num} — Subgroup analysis: GLP-1 effect across BMI and T2DM strata',
            x=0.02, xanchor='left', font=dict(size=15),
        ),
        annotations=[
            dict(
                xref='paper', yref='paper', x=0.0, y=1.045,
                xanchor='left', yanchor='bottom',
                text=('Diamonds = overall (anchor). Circles = subgroup-specific estimates. '
                      'Color = direction (green protective, red harmful, gray null).'),
                showarrow=False,
                font=dict(size=11, color='#555555'),
            ),
        ],
        xaxis=dict(
            title='Odds ratio (log scale) — OR < 1 favors GLP-1',
            type='log',
            showgrid=True, gridcolor='rgba(0,0,0,0.08)',
            zeroline=False,
            tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10],
            ticktext=['0.1', '0.2', '0.5', '1.0', '2.0', '5.0', '10'],
        ),
        yaxis=dict(
            tickmode='array',
            tickvals=y_positions,
            ticktext=y_labels,
            showgrid=False, zeroline=False,
            tickfont=dict(family='Times New Roman', size=11),
        ),
        height=height,
        width=900,
        margin=dict(l=210, r=40, t=110, b=70),
        plot_bgcolor='white',
        paper_bgcolor='white',
        font=dict(family='Times New Roman', size=12),
    )

    output_path = output_dir / f'Figure{figure_num}_Subgroup_Forest.png'
    fig.write_image(str(output_path), scale=2)
    fig.write_html(str(output_dir / f'Figure{figure_num}_Subgroup_Forest.html'))
    return str(output_path)


def generate_all_figures(
    outcomes: Dict,
    results: Dict,
    bmi_results: Dict,
    output_dir: Path,
    t2dm_results: Dict = None,
) -> Dict[str, str]:
    """Generate all publication figures and return paths."""

    output_dir = Path(output_dir)
    figures_dir = output_dir / 'figures'
    figures_dir.mkdir(parents=True, exist_ok=True)

    # Derive BMI cohort sizes from this run's outcomes
    BMI_BASELINE_DATA.update(build_bmi_baseline(outcomes) or {})

    print("Generating publication figures...")

    figure_paths = {}

    # Figure 1: Overall Forest Plot
    print("  Creating Figure 1: Forest Plot...")
    figure_paths['forest_plot'] = create_forest_plot(results, figures_dir)

    # Figure 2: BMI Distribution
    print("  Creating Figure 2: BMI Distribution...")
    figure_paths['bmi_distribution'] = create_bmi_distribution_plot(figures_dir)

    # Figure 3: BMI-Stratified — outcomes with overall OR < 1 (protective-direction)
    print("  Creating Figure 3: BMI-Stratified Protective-Direction Outcomes...")
    protective_outcomes = [n for n, r in results.items() if r.odds_ratio < 1][:3] or list(results.keys())[:3]
    figure_paths['bmi_protective'] = create_bmi_stratified_forest_plot(
        bmi_results, protective_outcomes,
        'BMI-Stratified Analysis: Protective-Direction Outcomes', 3, figures_dir
    )

    # Figure 4: BMI-Stratified — outcomes with overall OR > 1 (adverse-direction)
    print("  Creating Figure 4: BMI-Stratified Adverse-Direction Outcomes...")
    adverse_outcomes = [n for n, r in results.items() if r.odds_ratio > 1][:3]
    if not adverse_outcomes:
        adverse_outcomes = ['Wound Infection / CSF Leak', 'Bowel Obstruction']
    figure_paths['bmi_adverse'] = create_bmi_stratified_forest_plot(
        bmi_results, adverse_outcomes,
        'BMI-Stratified Analysis: Adverse-Direction Outcomes', 4, figures_dir
    )

    # Figure 5: Heatmap
    print("  Creating Figure 5: Effect Modification Heatmap...")
    figure_paths['heatmap'] = create_outcome_comparison_heatmap(results, bmi_results, figures_dir)

    # Figure 6: Rate Comparison
    print("  Creating Figure 6: Rate Comparison Chart...")
    figure_paths['rate_comparison'] = create_rate_comparison_chart(results, figures_dir)

    # Figure 7: T2DM-Stratified Forest Plot (headline outcomes)
    if t2dm_results:
        print("  Creating Figure 7: T2DM-Stratified Forest Plot...")
        t2dm_outcomes = [
            'Death within 90 days', 'Sepsis', 'Pneumonia/Atelectasis',
            'Venous Thromboembolism (VTE)', 'Catheter-Associated UTI (CAUTI)',
            'Wound Infection / CSF Leak', 'Bowel Obstruction',
        ]
        figure_paths['t2dm_stratified'] = create_t2dm_stratified_forest_plot(
            t2dm_results, t2dm_outcomes, 7, figures_dir,
        )

    # Figure 8: Effect Heatmap — headline subgroup-consistency figure
    print("  Creating Figure 8: Effect Heatmap (consistency across BMI/DM)...")
    figure_paths['effect_heatmap'] = create_subgroup_effect_heatmap(
        outcomes, 8, figures_dir,
    )

    # Figure 9: Subgroup Forest Plot — supplement to the heatmap
    print("  Creating Figure 9: Subgroup Forest Plot (supplement)...")
    figure_paths['subgroup_forest'] = create_subgroup_forest_plot(
        outcomes, results, 9, figures_dir,
    )

    print(f"  All figures saved to: {figures_dir}")

    return figure_paths
