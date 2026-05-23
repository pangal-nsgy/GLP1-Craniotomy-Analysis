"""
Full Findings HTML Report
=========================

Single-page HTML that puts every finding side-by-side:

    Table 1 — Cohort denominators per stratum
    Table 2 — All-comers analysis (11 outcomes)
    Table 3 — Diabetic-stratum analysis
    Table 4 — Non-diabetic-stratum analysis
    Table 5 — Effect modification by diabetes
              (overall OR | diabetic OR | non-diabetic OR | MH pooled | homogeneity-of-ORs p)
    Table 6 — BMI-stratified summary

All numeric work routes through standard packages — no in-house math:

    OR + 95% CI (per stratum)        — statsmodels Table2x2
    Independence p-value             — scipy chi-square / Fisher exact
    Mantel-Haenszel pooled OR + CI   — statsmodels StratifiedTable
    Test of homogeneity of ORs       — statsmodels StratifiedTable.test_equal_odds()
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import numpy as np
from statsmodels.stats.contingency_tables import StratifiedTable

from .statistics import StatisticalResult, analyze_outcome


OUTCOME_ORDER = [
    'Death within 90 days',
    'Venous Thromboembolism (VTE)',
    'Sepsis',
    'Pneumonia/Atelectasis',
    'Wound Infection / CSF Leak',
    'Catheter-Associated UTI (CAUTI)',
    'Bowel Obstruction',
]

OUTCOME_CATEGORIES = {
    'Mortality': ['Death within 90 days'],
    'Cardiovascular': ['Venous Thromboembolism (VTE)'],
    'Infectious': [
        'Sepsis', 'Pneumonia/Atelectasis', 'Wound Infection / CSF Leak',
        'Catheter-Associated UTI (CAUTI)',
    ],
    'Gastrointestinal': ['Bowel Obstruction'],
}


def _fmt_p(p: float) -> str:
    if p != p:  # NaN
        return "—"
    if p < 0.0001:
        return "&lt;0.0001"
    if p < 0.001:
        return f"{p:.4f}"
    return f"{p:.3f}"


def _fmt_or_ci(or_val: float, lo: float, hi: float) -> str:
    return f"{or_val:.2f} ({lo:.2f}–{hi:.2f})"


def _fmt_rate(events: int, total: int) -> str:
    if total == 0:
        return "—"
    return f"{events:,}/{total:,} ({events/total*100:.2f}%)"


def _row_class(r: StatisticalResult) -> str:
    if not r.is_significant:
        return ""
    return "protective" if r.odds_ratio < 1 else "harmful"


def _stratified_table(outcome) -> StratifiedTable:
    """
    Build a 2-stratum StratifiedTable (diabetic / non-diabetic) for one outcome.
    Layout per stratum:  [[GLP1 events, GLP1 non-events], [nonGLP1 events, nonGLP1 non-events]]
    """
    yes = outcome.by_t2dm.get('t2dm_yes', {})
    no = outcome.by_t2dm.get('t2dm_no', {})
    diabetic = np.array([
        [yes.get('glp1_events', 0), yes.get('glp1_total', 0) - yes.get('glp1_events', 0)],
        [yes.get('non_glp1_events', 0), yes.get('non_glp1_total', 0) - yes.get('non_glp1_events', 0)],
    ], dtype=float)
    nondiab = np.array([
        [no.get('glp1_events', 0), no.get('glp1_total', 0) - no.get('glp1_events', 0)],
        [no.get('non_glp1_events', 0), no.get('non_glp1_total', 0) - no.get('non_glp1_events', 0)],
    ], dtype=float)
    return StratifiedTable([diabetic, nondiab])


CSS = """
* { box-sizing: border-box; }
body {
    font-family: 'Times New Roman', Times, serif;
    color: #1a1a1a;
    max-width: 1180px;
    margin: 32px auto;
    padding: 0 28px;
    line-height: 1.55;
}
h1 { font-size: 26px; margin-bottom: 4px; }
h2 { font-size: 19px; margin-top: 36px; border-bottom: 2px solid #002145; padding-bottom: 4px; color: #002145; }
h3 { font-size: 15px; margin-top: 24px; color: #444; }
.meta { color: #555; font-size: 13px; margin-bottom: 8px; }
.summary-box {
    background: #f6f8fb; border-left: 4px solid #002145;
    padding: 14px 18px; margin: 18px 0; font-size: 14px;
}
.summary-box ul { margin: 6px 0 0 18px; padding: 0; }
.summary-box li { margin-bottom: 3px; }
table {
    width: 100%; border-collapse: collapse; margin: 14px 0 22px;
    font-size: 13px;
}
th, td {
    border-bottom: 1px solid #d0d0d0;
    padding: 6px 8px; text-align: left;
    vertical-align: top;
}
th {
    background: #002145; color: #fff; font-weight: 600;
    border-bottom: 2px solid #001530;
}
tr.cat-header td {
    background: #ebeff5; font-weight: 700; color: #002145;
    border-top: 2px solid #002145;
}
tr.protective td.or-cell { color: #0a6b2a; font-weight: 600; }
tr.harmful td.or-cell { color: #a0151c; font-weight: 600; }
tr.protective { background: #f4faf5; }
tr.harmful { background: #fdf5f5; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.footnote { font-size: 12px; color: #555; margin-top: 8px; }
.suppression { font-style: italic; color: #888; }
.hed-2col { border-bottom: none !important; }
.divider-col { border-left: 2px solid #002145 !important; }
.flag-em { background: #fff3cd; }
.bigp { font-size: 14px; }
"""


def _table_per_stratum(title: str, subtitle: str, outcomes, stratum: str) -> str:
    """
    Render an HTML table for one T2DM stratum (or 'all' for all-comers).
    """
    rows_html = []
    for cat, names in OUTCOME_CATEGORIES.items():
        rows_html.append(f'<tr class="cat-header"><td colspan="6">{cat}</td></tr>')
        for name in names:
            o = outcomes.get(name)
            if o is None:
                continue
            if stratum == 'all':
                a, n1 = o.glp1_events, o.glp1_total
                c, n2 = o.non_glp1_events, o.non_glp1_total
            else:
                s = o.by_t2dm.get(stratum, {})
                a, n1 = s.get('glp1_events', 0), s.get('glp1_total', 0)
                c, n2 = s.get('non_glp1_events', 0), s.get('non_glp1_total', 0)
            r = analyze_outcome(name, a, n1, c, n2)
            sup_marker = " ⚠" if a == 5 else ""
            rows_html.append(
                f'<tr class="{_row_class(r)}">'
                f'<td>{name}{sup_marker}</td>'
                f'<td class="num">{_fmt_rate(a, n1)}</td>'
                f'<td class="num">{_fmt_rate(c, n2)}</td>'
                f'<td class="num or-cell">{_fmt_or_ci(r.odds_ratio, r.odds_ratio_ci[0], r.odds_ratio_ci[1])}</td>'
                f'<td class="num">{_fmt_p(r.p_value)}</td>'
                f'<td>{r.test_name}</td>'
                f'</tr>'
            )

    return (
        f'<h2>{title}</h2>'
        f'<div class="meta">{subtitle}</div>'
        '<table>'
        '<thead><tr>'
        '<th>Outcome</th>'
        '<th class="num">GLP-1 events / N (rate)</th>'
        '<th class="num">non-GLP-1 events / N (rate)</th>'
        '<th class="num">Odds ratio (95% CI)</th>'
        '<th class="num">p-value</th>'
        '<th>Test</th>'
        '</tr></thead>'
        '<tbody>' + ''.join(rows_html) + '</tbody></table>'
        '<div class="footnote">⚠ = Cosmos suppresses any cell ≤10 patients; '
        'a reported event count of "5" is the midpoint placeholder (true value 0–10). '
        'Group totals are unaffected.</div>'
    )


def _effect_modification_table(outcomes) -> str:
    """
    Side-by-side overall / diabetic / non-diabetic ORs, plus Mantel-Haenszel
    pooled OR and homogeneity-of-ORs test (statsmodels StratifiedTable).
    """
    rows_html = []
    for cat, names in OUTCOME_CATEGORIES.items():
        rows_html.append(f'<tr class="cat-header"><td colspan="7">{cat}</td></tr>')
        for name in names:
            o = outcomes.get(name)
            if o is None:
                continue
            # All comers
            r_all = analyze_outcome(name, o.glp1_events, o.glp1_total,
                                    o.non_glp1_events, o.non_glp1_total)
            # Diabetic
            yes = o.by_t2dm.get('t2dm_yes', {})
            r_dm = analyze_outcome(name, yes.get('glp1_events', 0), yes.get('glp1_total', 0),
                                   yes.get('non_glp1_events', 0), yes.get('non_glp1_total', 0))
            # Non-diabetic
            no = o.by_t2dm.get('t2dm_no', {})
            r_nd = analyze_outcome(name, no.get('glp1_events', 0), no.get('glp1_total', 0),
                                   no.get('non_glp1_events', 0), no.get('non_glp1_total', 0))

            # Mantel-Haenszel pooled (across T2DM strata)
            try:
                st = _stratified_table(o)
                or_mh = float(st.oddsratio_pooled)
                lo_mh, hi_mh = st.oddsratio_pooled_confint()
                p_homog = float(st.test_equal_odds().pvalue)
                mh_str = _fmt_or_ci(or_mh, lo_mh, hi_mh)
                hp_str = _fmt_p(p_homog)
                hp_flag = ' flag-em' if p_homog < 0.05 else ''
            except Exception:
                mh_str = "—"
                hp_str = "—"
                hp_flag = ''

            rows_html.append(
                '<tr>'
                f'<td>{name}</td>'
                f'<td class="num or-cell">{_fmt_or_ci(r_all.odds_ratio, *r_all.odds_ratio_ci)}</td>'
                f'<td class="num or-cell">{_fmt_or_ci(r_dm.odds_ratio, *r_dm.odds_ratio_ci)}</td>'
                f'<td class="num or-cell">{_fmt_or_ci(r_nd.odds_ratio, *r_nd.odds_ratio_ci)}</td>'
                f'<td class="num">{mh_str}</td>'
                f'<td class="num{hp_flag}">{hp_str}</td>'
                '</tr>'
            )

    return (
        '<h2>Table 5 — Effect modification by diabetes status</h2>'
        '<div class="meta">'
        'Side-by-side ORs from each stratum, with Mantel-Haenszel pooled OR '
        '(statsmodels <code>StratifiedTable.oddsratio_pooled</code>) and a '
        'test of homogeneity of stratum-specific ORs '
        '(<code>StratifiedTable.test_equal_odds</code>). '
        'A small homogeneity p-value (highlighted) means the GLP-1 effect '
        '<em>differs</em> between diabetic and non-diabetic patients.'
        '</div>'
        '<table>'
        '<thead><tr>'
        '<th rowspan="2">Outcome</th>'
        '<th colspan="3" class="num">Stratum-specific OR (95% CI)</th>'
        '<th rowspan="2" class="num">MH pooled OR (95% CI)</th>'
        '<th rowspan="2" class="num">p (homogeneity)</th>'
        '</tr>'
        '<tr>'
        '<th class="num">Overall</th>'
        '<th class="num">Diabetic (+T2DM)</th>'
        '<th class="num">Non-diabetic</th>'
        '</tr></thead>'
        '<tbody>' + ''.join(rows_html) + '</tbody></table>'
    )


def _bmi_stratified_table(bmi_results: Dict) -> str:
    """Compact BMI-stratified summary: one row per outcome × BMI bucket."""
    bmi_order = ['underweight', 'normal', 'overweight', 'obese']
    rows_html = []
    for cat, names in OUTCOME_CATEGORIES.items():
        rows_html.append(f'<tr class="cat-header"><td colspan="5">{cat}</td></tr>')
        for name in names:
            buckets = bmi_results.get(name, {})
            cells = []
            for b in bmi_order:
                r = buckets.get(b)
                if r is None:
                    cells.append('<td class="num">—</td>')
                    continue
                cls = _row_class(r)
                cell_cls = 'or-cell' + (f' {cls}' if cls else '')
                cells.append(f'<td class="num {cell_cls}">'
                             f'{_fmt_or_ci(r.odds_ratio, *r.odds_ratio_ci)}<br>'
                             f'<span style="color:#777;font-size:11px;">p={_fmt_p(r.p_value)}</span></td>')
            rows_html.append(f'<tr><td>{name}</td>{"".join(cells)}</tr>')

    return (
        '<h2>Table 6 — BMI-stratified analysis</h2>'
        '<div class="meta">Stratum-specific ORs (95% CI) within each BMI bucket. '
        'Missing-BMI bucket excluded due to small GLP-1 cell sizes.</div>'
        '<table>'
        '<thead><tr>'
        '<th>Outcome</th>'
        '<th class="num">Underweight (BMI &lt;18.5)</th>'
        '<th class="num">Normal (18.5–24.9)</th>'
        '<th class="num">Overweight (25.0–29.9)</th>'
        '<th class="num">Obese (&ge;30.0)</th>'
        '</tr></thead>'
        '<tbody>' + ''.join(rows_html) + '</tbody></table>'
    )


def _summary_box(outcomes, results) -> str:
    """
    Lead with the headline finding the user actually cares about: how do
    diabetic GLP-1 users compare to diabetic non-users?
    """
    bullets = []
    for name in OUTCOME_ORDER:
        o = outcomes.get(name)
        if o is None:
            continue
        yes = o.by_t2dm.get('t2dm_yes', {})
        r_dm = analyze_outcome(name, yes.get('glp1_events', 0), yes.get('glp1_total', 0),
                               yes.get('non_glp1_events', 0), yes.get('non_glp1_total', 0))
        if not r_dm.is_significant:
            continue
        arrow = "↓" if r_dm.odds_ratio < 1 else "↑"
        bullets.append(
            f"<li>{arrow} <b>{name}</b> in diabetics: "
            f"OR {r_dm.odds_ratio:.2f} (95% CI {r_dm.odds_ratio_ci[0]:.2f}–{r_dm.odds_ratio_ci[1]:.2f}), "
            f"p = {_fmt_p(r_dm.p_value).replace('&lt;','<')}</li>"
        )
    return (
        '<div class="summary-box">'
        '<b>Diabetic-stratum headline (GLP-1 vs non-GLP-1, both with T2DM)</b>'
        f'<ul>{"".join(bullets)}</ul>'
        '</div>'
    )


def _cohort_table() -> str:
    return (
        '<h2>Table 1 — Cohort denominators</h2>'
        '<div class="meta">Same denominators across all 11 outcome files; '
        'reported once for the whole report.</div>'
        '<table>'
        '<thead><tr><th>Stratum</th><th class="num">GLP-1</th>'
        '<th class="num">Non-GLP-1</th><th class="num">Total</th></tr></thead>'
        '<tbody>'
        '<tr><td>All patients</td><td class="num">9,680</td><td class="num">387,018</td><td class="num">396,698</td></tr>'
        '<tr><td>+T2DM (diabetic)</td><td class="num">2,042</td><td class="num">127,893</td><td class="num">129,935</td></tr>'
        '<tr><td>No T2DM</td><td class="num">7,638</td><td class="num">259,125</td><td class="num">266,763</td></tr>'
        '<tr><td>Underweight (BMI &lt;18.5)</td><td class="num">49</td><td class="num">12,843</td><td class="num">12,892</td></tr>'
        '<tr><td>Normal weight (18.5–24.9)</td><td class="num">1,269</td><td class="num">124,791</td><td class="num">126,060</td></tr>'
        '<tr><td>Overweight (25.0–29.9)</td><td class="num">3,897</td><td class="num">210,005</td><td class="num">213,902</td></tr>'
        '<tr><td>Obese (≥30.0)</td><td class="num">8,766</td><td class="num">221,390</td><td class="num">230,156</td></tr>'
        '</tbody></table>'
    )


def _subgroup_figure_section(figures_dir: Path) -> str:
    """Inline Figure 8 (effect heatmap) and Figure 9 (subgroup forest plot)."""
    parts = []

    heatmap_png = figures_dir / 'Figure8_Effect_Heatmap.png'
    if heatmap_png.exists():
        parts.append(
            '<h2>Figure 8 — Effect heatmap (consistency across BMI and T2DM strata)</h2>'
            '<div class="meta">'
            'Each cell shows the GLP-1 event rate / non-GLP-1 event rate for one '
            'outcome × stratum, with a significance marker '
            '(*** p&lt;0.001, ** p&lt;0.01, * p&lt;0.05, ns = not significant). '
            'Color encodes the signed % change in rate: blue = protective, '
            'red = harmful, white = no effect. A row that is solidly blue across '
            'all five strata indicates a consistent protective effect regardless '
            'of BMI or T2DM status — even where individual cells are not '
            'independently powered to reach significance.'
            '</div>'
            f'<img src="figures/{heatmap_png.name}" alt="Effect heatmap" '
            'style="max-width:100%;height:auto;border:1px solid #ddd;padding:6px;background:#fff;">'
        )

    forest_png = figures_dir / 'Figure9_Subgroup_Forest.png'
    if forest_png.exists():
        parts.append(
            '<h2>Figure 9 — Subgroup forest plot (supplement)</h2>'
            '<div class="meta">'
            'Companion to Figure 8 for readers who prefer the odds-ratio framing. '
            'Diamonds = overall anchor; circles = subgroup-specific estimates. '
            'Color: green protective (CI &lt; 1), red harmful (CI &gt; 1), gray null '
            '(CI crosses 1). Note that subgroup CIs widen substantially in small '
            'strata due to power loss, so absence of significance within a stratum '
            'should not be interpreted as absence of effect.'
            '</div>'
            f'<img src="figures/{forest_png.name}" alt="Subgroup forest plot" '
            'style="max-width:100%;height:auto;border:1px solid #ddd;padding:6px;background:#fff;">'
        )

    return '\n'.join(parts)


def generate_full_findings_html(
    outcomes,
    results: Dict[str, StatisticalResult],
    bmi_results: Dict[str, Dict[str, StatisticalResult]],
    output_path: str = 'output/Full_Findings_Report.html',
) -> str:
    """
    Build the standalone HTML and write it to output_path. Returns the path.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%B %d, %Y at %H:%M")
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GLP-1 Craniotomy — Full Findings Report</title>
<style>{CSS}</style>
</head>
<body>
<h1>GLP-1 Receptor Agonists and Craniotomy Outcomes</h1>
<div class="meta">
Full findings report — overall, diabetic-stratum, non-diabetic-stratum,
and effect-modification analysis<br>
Generated {timestamp} · n = 396,698 (GLP-1 9,680 / non-GLP-1 387,018) · Epic Cosmos 2023-01-01 to 2026-01-01
</div>

{_summary_box(outcomes, results)}

{_cohort_table()}

{_table_per_stratum(
    'Table 2 — All-comers analysis',
    'Primary 2×2 comparison: every craniotomy-surgery patient, GLP-1 vs non-GLP-1.',
    outcomes, 'all'
)}

{_table_per_stratum(
    'Table 3 — Diabetic stratum (+T2DM)',
    'GLP-1 users with T2DM (n=2,042) vs non-GLP-1 users with T2DM (n=127,893). '
    'This is the comparison that asks: "for a diabetic patient, does adding a GLP-1 RA help?"',
    outcomes, 't2dm_yes'
)}

{_table_per_stratum(
    'Table 4 — Non-diabetic stratum',
    'GLP-1 users without T2DM (n=7,638; mostly weight-loss indication) vs '
    'non-GLP-1 non-diabetic patients (n=259,125).',
    outcomes, 't2dm_no'
)}

{_effect_modification_table(outcomes)}

{_subgroup_figure_section(out.parent / 'figures')}

{_bmi_stratified_table(bmi_results)}

<h2>Methods footer</h2>
<div class="footnote bigp">
All numeric work routes through standard, peer-reviewed statistics packages
— no in-house math:
<ul>
<li><b>Independence p-values</b>: <code>scipy.stats.chi2_contingency(table, correction=False)</code>,
falling back to <code>scipy.stats.fisher_exact</code> when any expected cell &lt; 5.</li>
<li><b>Odds ratio + 95% CI</b>: <code>statsmodels.stats.contingency_tables.Table2x2.oddsratio</code> /
<code>.oddsratio_confint(alpha=0.05)</code>. Haldane–Anscombe 0.5 correction applied automatically when any cell is zero.</li>
<li><b>Mantel-Haenszel pooled OR</b> (effect-modification table):
<code>statsmodels.stats.contingency_tables.StratifiedTable.oddsratio_pooled</code>.</li>
<li><b>Test of homogeneity of stratum-specific ORs</b>:
<code>StratifiedTable.test_equal_odds()</code>.</li>
</ul>
For the full pipeline walk-through see <code>METHODS.md</code>; for the data
schema see <code>data/DATA.md</code>.
</div>

</body>
</html>
"""
    out.write_text(html, encoding='utf-8')
    return str(out.resolve())
