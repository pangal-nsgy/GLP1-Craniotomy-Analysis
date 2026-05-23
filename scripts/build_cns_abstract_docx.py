"""
Build the CNS 2026 abstract as a publication-ready .docx file.

CNS 2026 abstract requirements:
- 300-word maximum
- Required sections: Introduction, Objective, Methods, Results, Conclusion
- Title-case format

Run from repo root:
    python3 scripts/build_cns_abstract_docx.py
"""

from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


REPO = Path(__file__).resolve().parent.parent
OUTPUT = REPO / 'output' / 'CNS_2026_Abstract.docx'

TITLE = (
    'GLP-1 Receptor Agonist Use and 90-Day Postoperative Outcomes Following '
    'Craniotomy: A National Cohort Study Using the Epic Cosmos '
    'Federated EHR Database'
)

SECTIONS = [
    (
        'Introduction.',
        'GLP-1 receptor agonists (GLP-1 RAs) are rapidly expanding for type 2 '
        'diabetes and obesity, but their perioperative effects in cranial '
        'surgery are poorly characterized.'
    ),
    (
        'Objective.',
        'To determine whether preoperative GLP-1 RA exposure is associated with '
        'differences in 90-day mortality and major postoperative complications '
        'following craniotomy, and whether associations persist within '
        'BMI and type-2 diabetes (T2DM) strata.'
    ),
    (
        'Methods.',
        'We queried the Epic Cosmos federated EHR database (>300 million patients, '
        '>1,600 hospitals) for adults undergoing craniotomy fusion (anterior or '
        'posterior) or craniotomy decompression between January 2023 and January '
        '2026. Patients were stratified by GLP-1 RA prescription within 12 months '
        'prior to surgery. Eleven endpoints were assessed within 1–90 days (180 '
        'days for return-to-OR; 90–999 days for pseudoarthrosis). Odds ratios '
        'with 95% confidence intervals were computed overall and within BMI and '
        'T2DM strata.'
    ),
    (
        'Results.',
        'Of 396,698 patients (GLP-1 n=9,680; control n=387,018), GLP-1 users had '
        'higher baseline obesity (62.7% vs 38.9%, p<0.001); 79% were non-diabetic '
        '(prescribed primarily for weight management). GLP-1 use was associated '
        'with significantly lower odds of 90-day mortality (0.21% vs 1.04%; '
        'OR 0.20, 95% CI 0.13–0.30), sepsis (OR 0.50, 0.42–0.60), '
        'pneumonia/atelectasis (OR 0.53, 0.46–0.62), MI/stroke (OR 0.62, '
        '0.54–0.71), CAUTI (OR 0.36, 0.22–0.60), UTI (OR 0.72, 0.64–0.81), and '
        'VTE (OR 0.88, 0.77–0.99). Pseudoarthrosis was modestly higher (OR 1.20, '
        '1.04–1.39). Mortality protection persisted in obese patients (OR 0.25, '
        '0.16–0.39) and in non-diabetic patients (OR 0.17), arguing against '
        'glycemic control as the dominant mechanism.'
    ),
    (
        'Conclusion.',
        'In adults undergoing craniotomy, preoperative GLP-1 RA use '
        'was associated with markedly lower 90-day mortality and major medical '
        'complications, with benefit persisting in obese and non-diabetic strata. '
        'A modest increase in pseudoarthrosis risk warrants further study.'
    ),
]


def word_count_section(text: str) -> int:
    # CNS counts whitespace-separated tokens; the bold heading "Introduction." counts as 1
    return len(text.split())


def main():
    doc = Document()

    # Margins / base style
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(11)

    # Title
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(TITLE)
    title_run.bold = True
    title_run.font.size = Pt(13)

    doc.add_paragraph()  # spacer

    # Body — section heading bold, body inline (single paragraph per section, JNS-style)
    total_words = 0
    for heading, body in SECTIONS:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        h_run = p.add_run(heading + ' ')
        h_run.bold = True
        b_run = p.add_run(body)
        section_words = word_count_section(heading) + word_count_section(body)
        total_words += section_words

    # Word-count footer (light gray, italic)
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    f_run = footer.add_run(f'Word count: {total_words} (CNS limit: 300)')
    f_run.italic = True
    f_run.font.size = Pt(9)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(f'wrote {OUTPUT}  ({total_words} words)')


if __name__ == '__main__':
    main()
