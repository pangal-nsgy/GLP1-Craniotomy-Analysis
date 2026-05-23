"""
CNS 2026 Abstract Generator
===========================

Builds the CNS 2026 abstract as a 300-word-cap .docx, populated with the
current run's numbers (so the abstract never drifts from the analysis).

Reporting convention: event rates (%) + absolute risk difference (ARD, in
percentage points) + p-value. We deliberately do not lead with odds ratios
in the abstract — clinicians read rates and absolute differences faster.

Subset analyses reported on equal footing: **obese (BMI ≥ 30)** and
**diabetic (T2DM)** — both are clinically pre-specified GLP-1 indications,
neither is the headline.

Inputs: the `OutcomeData` objects from `data_loader` (which carry the
by-BMI and by-T2DM cell counts) plus the per-outcome `StatisticalResult`
objects (which carry p-values from scipy).
"""

from pathlib import Path
from typing import Dict

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

from .statistics import StatisticalResult, analyze_outcome


TITLE = (
    'GLP-1 Receptor Agonist Use and Postoperative Outcomes Following '
    'Craniotomy: A National Cohort Study Using the Epic Cosmos '
    'Federated EHR Database'
)


def _rate(events: int, total: int) -> float:
    return (events / total * 100) if total > 0 else 0.0


def _fmt_p(p: float) -> str:
    if p < 0.0001:
        return "p<0.0001"
    if p < 0.001:
        return f"p={p:.4f}"
    if p < 0.01:
        return f"p={p:.3f}"
    return f"p={p:.3f}"


def _line(name: str, a: int, n1: int, c: int, n2: int) -> str:
    """
    Format one outcome with outer parens for the supporting stats:
        'X.XX% vs Y.YY% (ARD ±Z.ZZ%, p=...)'
    Used inline in the overall-results sentence.
    """
    r1 = _rate(a, n1)
    r2 = _rate(c, n2)
    ard = r1 - r2
    sign = "−" if ard < 0 else "+"
    p_str = _fmt_p(analyze_outcome(name, a, n1, c, n2).p_value)
    return f"{r1:.2f}% vs {r2:.2f}% (ARD {sign}{abs(ard):.2f}%, {p_str})"


def _line_inner(name: str, a: int, n1: int, c: int, n2: int) -> str:
    """
    Same statistic, no outer parens — for use inside an already-parenthesized
    subset clause. Format: 'X.XX% vs Y.YY%; ARD ±Z.ZZ%, p=...'.
    """
    r1 = _rate(a, n1)
    r2 = _rate(c, n2)
    ard = r1 - r2
    sign = "−" if ard < 0 else "+"
    p_str = _fmt_p(analyze_outcome(name, a, n1, c, n2).p_value)
    return f"{r1:.2f}% vs {r2:.2f}%; ARD {sign}{abs(ard):.2f}%, {p_str}"


def _build_sections(outcomes, results: Dict[str, StatisticalResult]):
    """Return list of (heading, body) pairs with live numbers substituted in."""

    def out(name): return outcomes[name]
    def overall_line(name):
        o = out(name)
        return _line(name, o.glp1_events, o.glp1_total, o.non_glp1_events, o.non_glp1_total)
    def overall_inner(name):
        o = out(name)
        return _line_inner(name, o.glp1_events, o.glp1_total, o.non_glp1_events, o.non_glp1_total)

    def obese_inner(name):
        o = out(name)
        s = o.by_bmi['obese']
        return _line_inner(name, s['glp1_events'], s['glp1_total'],
                           s['non_glp1_events'], s['non_glp1_total'])

    def diabetic_inner(name):
        o = out(name)
        s = o.by_t2dm['t2dm_yes']
        return _line_inner(name, s['glp1_events'], s['glp1_total'],
                           s['non_glp1_events'], s['non_glp1_total'])

    # Cohort sizes (constant across files; pull from any outcome)
    any_o = next(iter(outcomes.values()))
    n_total = any_o.glp1_total + any_o.non_glp1_total
    n_glp1 = any_o.glp1_total
    n_nonglp1 = any_o.non_glp1_total
    n_obese = any_o.by_bmi['obese']['glp1_total'] + any_o.by_bmi['obese']['non_glp1_total']
    n_diab = any_o.by_t2dm['t2dm_yes']['glp1_total'] + any_o.by_t2dm['t2dm_yes']['non_glp1_total']

    sections = [
        (
            'Introduction.',
            'GLP-1 receptor agonists (GLP-1 RAs), used for diabetes and '
            'obesity, may alter perioperative risk through metabolic and '
            'anti-inflammatory effects, but their impact on cranial '
            'surgery is uncharacterized.'
        ),
        (
            'Objective.',
            'To quantify the association between preoperative GLP-1 RA '
            'exposure and 90-day postoperative outcomes after cranial '
            'surgery, with consistency assessed in obese and diabetic subsets.'
        ),
        (
            'Methods.',
            f'Adults undergoing craniotomy (general or skull base) in the Epic '
            f'Cosmos federated EHR (January 2023–January 2026) were stratified '
            f'by preoperative GLP-1 RA exposure. Seven 90-day endpoints (death, '
            f'VTE, sepsis, pneumonia/atelectasis, wound infection/CSF leak, '
            f'CAUTI, bowel obstruction) were compared using event rates, '
            f'absolute risk differences, and chi-square or Fisher’s exact tests. '
            f'Pre-specified subset analyses included obese (BMI ≥ 30; '
            f'n={n_obese:,}) and diabetic (n={n_diab:,}) patients. This '
            f'analysis re-uses the published GLP-1 cervical-spine pipeline '
            f'(Pangal et al., github.com/pangal-nsgy/GLP1-Cervical-Spine-Analysis) '
            f'verbatim, substituting only the Cosmos cohort filter and outcome set.'
        ),
        (
            'Results.',
            f'Of {n_total:,} craniotomy patients (GLP-1 n={n_glp1:,}; control '
            f'n={n_nonglp1:,}), event rates and odds ratios by GLP-1 exposure '
            f'were: 90-day mortality {overall_line("Death within 90 days")}; '
            f'pneumonia/atelectasis {overall_line("Pneumonia/Atelectasis")}; '
            f'sepsis {overall_line("Sepsis")}; '
            f'CAUTI {overall_line("Catheter-Associated UTI (CAUTI)")}; '
            f'VTE {overall_line("Venous Thromboembolism (VTE)")}; '
            f'wound infection / CSF leak {overall_line("Wound Infection / CSF Leak")}; '
            f'bowel obstruction {overall_line("Bowel Obstruction")}. '
            f'Mortality and pneumonia within obese '
            f'(mortality {obese_inner("Death within 90 days")}; pneumonia '
            f'{obese_inner("Pneumonia/Atelectasis")}) and diabetic '
            f'(mortality {diabetic_inner("Death within 90 days")}; pneumonia '
            f'{diabetic_inner("Pneumonia/Atelectasis")}) strata are shown as the '
            f'within-stratum falsification of BMI- and T2DM-driven confounding.'
        ),
        (
            'Conclusion.',
            'In a Cosmos-defined craniotomy cohort, preoperative GLP-1 RA '
            'exposure was associated with the postoperative outcome profile '
            'summarised above. The reuse of the cervical-spine analytic '
            'pipeline establishes a transferable "pathway" for evaluating '
            'GLP-1 effects across surgical subspecialties.'
        ),
    ]
    return sections


def _word_count(text: str) -> int:
    return len(text.split())


def generate_cns_abstract_docx(
    outcomes,
    results: Dict[str, StatisticalResult],
    output_path: str = 'output/CNS_2026_Abstract.docx',
    figures_dir=None,
) -> str:
    """
    Build the CNS 2026 abstract docx and write it to ``output_path``.

    If ``figures_dir`` is provided, embeds Figure 8 (effect heatmap) and
    Figure 9 (subgroup forest plot) at the end of the document with
    captions so the abstract is self-contained for submission / sharing.

    Returns the absolute path. Warns if the prose word count exceeds 300.
    """
    sections = _build_sections(outcomes, results)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    for s in doc.sections:
        s.top_margin = Inches(1)
        s.bottom_margin = Inches(1)
        s.left_margin = Inches(1)
        s.right_margin = Inches(1)

    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(11)

    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(TITLE)
    title_run.bold = True
    title_run.font.size = Pt(13)

    doc.add_paragraph()

    total_words = 0
    for heading, body in sections:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        h_run = p.add_run(heading + ' ')
        h_run.bold = True
        p.add_run(body)
        total_words += _word_count(heading) + _word_count(body)

    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    f_run = footer.add_run(f'Word count: {total_words} (CNS limit: 300)')
    f_run.italic = True
    f_run.font.size = Pt(9)

    # Optional: embed Figures 8 + 9 after the prose so the abstract is
    # self-contained for sharing / editing without needing the run folder.
    if figures_dir is not None:
        from pathlib import Path as _P
        figures_dir = _P(figures_dir)
        heatmap = figures_dir / 'Figure8_Effect_Heatmap.png'
        forest = figures_dir / 'Figure9_Subgroup_Forest.png'

        def _add_figure(image_path, number, caption):
            if not image_path.exists():
                return
            doc.add_page_break()
            doc.add_picture(str(image_path), width=Inches(6.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
            n_run = cap.add_run(f'Figure {number}. ')
            n_run.bold = True
            n_run.font.size = Pt(10)
            c_run = cap.add_run(caption)
            c_run.font.size = Pt(10)
            c_run.italic = True

        _add_figure(
            heatmap, 1,
            'Effect heatmap of GLP-1 vs non-GLP-1 across each outcome × stratum '
            '(Overall, +T2DM, No T2DM, Obese, Non-obese). Each cell shows GLP-1 '
            'rate / non-GLP-1 rate followed by a significance marker '
            '(*** p<0.001, ** p<0.01, * p<0.05, ns = not significant). Color '
            'encodes signed % change in rate: blue = protective, red = harmful, '
            'white = no effect. A row that is solidly blue (or red) across all '
            'five strata indicates a consistent GLP-1 effect regardless of BMI '
            'or T2DM status, even where individual cells are not independently '
            'powered to reject the null hypothesis.'
        )
        _add_figure(
            forest, 2,
            'Supplementary subgroup forest plot — odds ratios (GLP-1 vs '
            'non-GLP-1) with 95% confidence intervals for each outcome × '
            '{Overall, +T2DM, No T2DM, Obese, Non-obese}. Diamonds = overall '
            'anchor; circles = subgroup-specific estimates. Color: green '
            'protective (CI < 1), red harmful (CI > 1), gray null. '
            'Companion to Figure 1 for readers who prefer the odds-ratio '
            'framing; note that subgroup CIs widen substantially in small '
            'strata due to power loss, so absence of significance within a '
            'stratum should not be interpreted as absence of effect.'
        )

    doc.save(out)

    if total_words > 300:
        print(f"  WARNING: CNS abstract word count {total_words} exceeds 300-word limit.")

    return str(out.resolve())
