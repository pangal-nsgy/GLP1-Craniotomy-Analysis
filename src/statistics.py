"""
Statistical Analysis Module — GLP-1 Craniotomy Analysis

This module is intentionally a thin wrapper around well-validated statistics
libraries. We do **not** roll our own odds-ratio / relative-risk /
risk-difference / chi-square code; instead we delegate to:

    - scipy.stats.chi2_contingency        — Pearson chi-square (no Yates)
    - scipy.stats.fisher_exact            — Fisher's exact test (small cells)
    - statsmodels.stats.contingency_tables.Table2x2
                                          — odds ratio, relative risk, and
                                            their 95% Wald log CIs
    - statsmodels.stats.proportion.confint_proportions_2indep
                                          — risk difference + 95% CI (Wald)

The only locally-defined statistic is the clinical NNT, which is just
``1 / |risk_difference|`` (no CI exists for it in the standard libs).

Public API (unchanged from the prior version, so the report generators keep
working):

    StatisticalResult          — dataclass holding a single 2x2 result
    analyze_outcome(...)       — run the full battery on one 2x2
    compute_all_statistics(...)         — over all OutcomeData
    compute_bmi_stratified_statistics(...)
    compute_t2dm_stratified_statistics(...)
    create_summary_table(...)

References:
    Agresti A. *An Introduction to Categorical Data Analysis*, 2nd ed.
    Altman DG. *Practical Statistics for Medical Research*. 1991.
    Newcombe RG. Two-sided CI for the single proportion. *Stat Med* 1998.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.stats import chi2_contingency, fisher_exact
from statsmodels.stats.contingency_tables import Table2x2
from statsmodels.stats.proportion import confint_proportions_2indep


# =============================================================================
# Result container
# =============================================================================

@dataclass
class StatisticalResult:
    """Container for one 2x2 outcome comparison."""
    outcome_name: str
    test_name: str
    statistic: float
    p_value: float
    odds_ratio: float
    odds_ratio_ci: Tuple[float, float]
    risk_difference: float
    risk_difference_ci: Tuple[float, float]
    relative_risk: float
    relative_risk_ci: Tuple[float, float]
    nnt: Optional[float]
    glp1_events: int
    glp1_total: int
    non_glp1_events: int
    non_glp1_total: int
    interpretation: str

    @property
    def glp1_rate(self) -> float:
        return (self.glp1_events / self.glp1_total * 100) if self.glp1_total > 0 else 0.0

    @property
    def non_glp1_rate(self) -> float:
        return (self.non_glp1_events / self.non_glp1_total * 100) if self.non_glp1_total > 0 else 0.0

    @property
    def is_significant(self) -> bool:
        return self.p_value < 0.05

    @property
    def effect_direction(self) -> str:
        if self.odds_ratio < 1 and self.is_significant:
            return 'protective'
        if self.odds_ratio > 1 and self.is_significant:
            return 'harmful'
        return 'neutral'


# =============================================================================
# Internal helpers — every numeric calculation routes through a standard package
# =============================================================================

def _independence_test(table: np.ndarray) -> Tuple[float, float, str]:
    """
    Pick the appropriate test of association.

    If any expected cell count is < 5 we use ``scipy.stats.fisher_exact``;
    otherwise we use ``scipy.stats.chi2_contingency`` (Pearson, no continuity
    correction — matches statsmodels' chi-square convention).
    """
    row_totals = table.sum(axis=1, keepdims=True)
    col_totals = table.sum(axis=0, keepdims=True)
    grand = table.sum()
    if grand == 0:
        return float('nan'), float('nan'), "no test (empty table)"
    expected = row_totals @ col_totals / grand

    if (expected < 5).any():
        # fisher_exact returns (sample_odds_ratio, p_value); we discard its OR
        # because we report the statsmodels OR for consistency.
        _or, p = fisher_exact(table)
        return float('nan'), float(p), "Fisher's exact test"

    chi2, p, _dof, _expected = chi2_contingency(table, correction=False)
    return float(chi2), float(p), "Chi-square test"


def _table2x2(a: int, b: int, c: int, d: int) -> Table2x2:
    """
    Build a statsmodels Table2x2.

    Layout (matches statsmodels' "exposed/unexposed × event/no-event"):
            event   no-event
        GLP-1     a       b
        non-GLP-1 c       d

    Table2x2 applies a Haldane–Anscombe 0.5 correction internally when any
    cell is zero, so we don't need to pre-correct. We just pass the raw
    counts.
    """
    return Table2x2(np.array([[a, b], [c, d]], dtype=float))


def _risk_difference(a: int, b: int, c: int, d: int) -> Tuple[float, Tuple[float, float]]:
    """
    Risk difference (GLP-1 minus non-GLP-1) with Wald 95% CI from statsmodels.

    Uses ``confint_proportions_2indep`` with method='wald', compare='diff'.
    """
    n1 = a + b
    n2 = c + d
    if n1 == 0 or n2 == 0:
        return 0.0, (0.0, 0.0)
    rd = (a / n1) - (c / n2)
    lo, hi = confint_proportions_2indep(
        count1=a, nobs1=n1,
        count2=c, nobs2=n2,
        method='wald', compare='diff', alpha=0.05,
    )
    return float(rd), (float(lo), float(hi))


def _nnt(rd: float) -> Optional[float]:
    """
    Number Needed to Treat (or Harm). Standard convention: NNT = 1/|RD|,
    sign-flipped so positive NNT = beneficial, negative = harmful.
    Returns None when RD is exactly zero.
    """
    if rd == 0:
        return None
    nnt = 1.0 / abs(rd)
    return -nnt if rd > 0 else nnt


def _interpret(name: str, or_val: float, or_ci: Tuple[float, float],
               p: float, glp1_rate: float, non_glp1_rate: float) -> str:
    sig = (p < 0.05) and (or_ci[0] > 1 or or_ci[1] < 1)
    if or_val < 1:
        direction, comparison = "lower", "reduced"
        pct = (1 - or_val) * 100
    else:
        direction, comparison = "higher", "increased"
        pct = (or_val - 1) * 100
    if sig:
        return (
            f"GLP-1 use was associated with significantly {direction} odds of {name.lower()} "
            f"(OR = {or_val:.2f}, 95% CI: {or_ci[0]:.2f}-{or_ci[1]:.2f}, p = {p:.4f}). "
            f"The event rate was {glp1_rate:.2f}% in GLP-1 users vs {non_glp1_rate:.2f}% in non-users, "
            f"representing a {pct:.1f}% {comparison} odds."
        )
    return (
        f"No statistically significant association was found between GLP-1 use and {name.lower()} "
        f"(OR = {or_val:.2f}, 95% CI: {or_ci[0]:.2f}-{or_ci[1]:.2f}, p = {p:.4f}). "
        f"Event rates were {glp1_rate:.2f}% in GLP-1 users vs {non_glp1_rate:.2f}% in non-users."
    )


# =============================================================================
# Public API
# =============================================================================

def analyze_outcome(
    outcome_name: str,
    glp1_events: int,
    glp1_total: int,
    non_glp1_events: int,
    non_glp1_total: int,
) -> StatisticalResult:
    """
    Run the full standard battery on one 2x2 outcome comparison.

    Steps (each delegated to a standard package):
        1. Independence test            → scipy (chi-square or Fisher)
        2. Odds ratio + 95% CI          → statsmodels Table2x2
        3. Relative risk + 95% CI       → statsmodels Table2x2
        4. Risk difference + 95% CI     → statsmodels confint_proportions_2indep
        5. NNT                          → 1 / |RD|
    """
    a = glp1_events
    b = glp1_total - glp1_events
    c = non_glp1_events
    d = non_glp1_total - non_glp1_events
    table = np.array([[a, b], [c, d]])

    test_stat, p_value, test_name = _independence_test(table)

    t2x2 = _table2x2(a, b, c, d)
    or_val = float(t2x2.oddsratio)
    or_lo, or_hi = t2x2.oddsratio_confint(alpha=0.05)
    rr_val = float(t2x2.riskratio)
    rr_lo, rr_hi = t2x2.riskratio_confint(alpha=0.05)

    rd_val, (rd_lo, rd_hi) = _risk_difference(a, b, c, d)
    nnt = _nnt(rd_val)

    glp1_rate = (a / glp1_total * 100) if glp1_total > 0 else 0.0
    non_glp1_rate = (c / non_glp1_total * 100) if non_glp1_total > 0 else 0.0

    return StatisticalResult(
        outcome_name=outcome_name,
        test_name=test_name,
        statistic=test_stat,
        p_value=p_value,
        odds_ratio=or_val,
        odds_ratio_ci=(float(or_lo), float(or_hi)),
        risk_difference=rd_val,
        risk_difference_ci=(rd_lo, rd_hi),
        relative_risk=rr_val,
        relative_risk_ci=(float(rr_lo), float(rr_hi)),
        nnt=nnt,
        glp1_events=glp1_events,
        glp1_total=glp1_total,
        non_glp1_events=non_glp1_events,
        non_glp1_total=non_glp1_total,
        interpretation=_interpret(outcome_name, or_val, (or_lo, or_hi), p_value, glp1_rate, non_glp1_rate),
    )


def compute_all_statistics(outcomes: Dict) -> Dict[str, StatisticalResult]:
    return {
        name: analyze_outcome(
            outcome_name=name,
            glp1_events=data.glp1_events,
            glp1_total=data.glp1_total,
            non_glp1_events=data.non_glp1_events,
            non_glp1_total=data.non_glp1_total,
        )
        for name, data in outcomes.items()
    }


def compute_bmi_stratified_statistics(outcomes: Dict) -> Dict[str, Dict[str, StatisticalResult]]:
    out: Dict[str, Dict[str, StatisticalResult]] = {}
    for name, data in outcomes.items():
        out[name] = {}
        for bmi_cat, bmi in data.by_bmi.items():
            if bmi_cat == 'missing':
                continue
            out[name][bmi_cat] = analyze_outcome(
                outcome_name=f"{name} ({bmi_cat})",
                glp1_events=bmi['glp1_events'],
                glp1_total=bmi['glp1_total'],
                non_glp1_events=bmi['non_glp1_events'],
                non_glp1_total=bmi['non_glp1_total'],
            )
    return out


def compute_t2dm_stratified_statistics(outcomes: Dict) -> Dict[str, Dict[str, StatisticalResult]]:
    out: Dict[str, Dict[str, StatisticalResult]] = {}
    for name, data in outcomes.items():
        out[name] = {}
        for stratum, s in data.by_t2dm.items():
            if not s.get('glp1_total') and not s.get('non_glp1_total'):
                continue
            out[name][stratum] = analyze_outcome(
                outcome_name=f"{name} ({stratum})",
                glp1_events=s['glp1_events'],
                glp1_total=s['glp1_total'],
                non_glp1_events=s['non_glp1_events'],
                non_glp1_total=s['non_glp1_total'],
            )
    return out


def create_summary_table(results: Dict[str, StatisticalResult]) -> List[Dict]:
    summary = []
    for name, r in results.items():
        summary.append({
            'Outcome': name,
            'GLP-1 Events': r.glp1_events,
            'GLP-1 Total': r.glp1_total,
            'GLP-1 Rate (%)': f"{r.glp1_rate:.2f}",
            'Non-GLP-1 Events': r.non_glp1_events,
            'Non-GLP-1 Total': r.non_glp1_total,
            'Non-GLP-1 Rate (%)': f"{r.non_glp1_rate:.2f}",
            'Odds Ratio': f"{r.odds_ratio:.2f}",
            '95% CI': f"({r.odds_ratio_ci[0]:.2f}-{r.odds_ratio_ci[1]:.2f})",
            'P-value': f"{r.p_value:.4f}" if r.p_value >= 0.0001 else "<0.0001",
            'Significant': 'Yes' if r.is_significant else 'No',
        })
    return summary


if __name__ == '__main__':
    r = analyze_outcome("Test", 49, 34471, 6147, 664324)
    print(f"{r.test_name}: stat={r.statistic:.3f}, p={r.p_value:.4g}")
    print(f"OR={r.odds_ratio:.3f} ({r.odds_ratio_ci[0]:.3f}-{r.odds_ratio_ci[1]:.3f})")
    print(f"RR={r.relative_risk:.3f} ({r.relative_risk_ci[0]:.3f}-{r.relative_risk_ci[1]:.3f})")
    print(f"RD={r.risk_difference:.4%} ({r.risk_difference_ci[0]:.4%} to {r.risk_difference_ci[1]:.4%})")
