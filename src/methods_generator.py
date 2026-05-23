"""
Methods Document Generator for GLP-1 Craniotomy Analysis

This module generates a comprehensive methods document suitable for
scientific publication in neurosurgical journals (JNS, Neurosurgery, Spine, etc.).

The document includes:
    - Study design and setting
    - Data source description
    - Patient selection criteria
    - Exposure and outcome definitions
    - Statistical analysis methods
    - Software and package versions
    - Limitations and assumptions

Output Format:
    - HTML document styled for academic presentation
    - Exportable content for manuscript preparation
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import platform


def get_package_versions() -> Dict[str, str]:
    """
    Get versions of all Python packages used in the analysis.

    Returns:
        Dictionary mapping package names to version strings
    """
    packages = {}

    # Core packages
    try:
        import pandas as pd
        packages['pandas'] = pd.__version__
    except ImportError:
        packages['pandas'] = 'Not installed'

    try:
        import numpy as np
        packages['numpy'] = np.__version__
    except ImportError:
        packages['numpy'] = 'Not installed'

    try:
        import scipy
        packages['scipy'] = scipy.__version__
    except ImportError:
        packages['scipy'] = 'Not installed'

    try:
        import statsmodels
        packages['statsmodels'] = statsmodels.__version__
    except ImportError:
        packages['statsmodels'] = 'Not installed'

    try:
        import plotly
        packages['plotly'] = plotly.__version__
    except ImportError:
        packages['plotly'] = 'Not installed'

    try:
        import openpyxl
        packages['openpyxl'] = openpyxl.__version__
    except ImportError:
        packages['openpyxl'] = 'Not installed'

    try:
        import msoffcrypto
        packages['msoffcrypto-tool'] = msoffcrypto.__version__
    except (ImportError, AttributeError):
        packages['msoffcrypto-tool'] = 'Installed (version unavailable)'

    try:
        import jinja2
        packages['jinja2'] = jinja2.__version__
    except ImportError:
        packages['jinja2'] = 'Not installed'

    # Python version
    packages['Python'] = platform.python_version()

    return packages


def generate_methods_html(
    outcomes: Dict,
    results: Dict,
    output_path: str = 'output/methods_document.html'
) -> str:
    """
    Generate a comprehensive methods document in HTML format.

    Args:
        outcomes: Dictionary of OutcomeData objects
        results: Dictionary of StatisticalResult objects
        output_path: Path to save the HTML document

    Returns:
        Path to the generated document
    """
    # Get package versions
    packages = get_package_versions()

    # Get study details from data
    first_outcome = next(iter(outcomes.values()))
    glp1_total = first_outcome.glp1_total
    non_glp1_total = first_outcome.non_glp1_total
    total_n = glp1_total + non_glp1_total

    # Count significant results
    sig_protective = sum(1 for r in results.values() if r.is_significant and r.odds_ratio < 1)
    sig_harmful = sum(1 for r in results.values() if r.is_significant and r.odds_ratio > 1)

    generation_date = datetime.now().strftime("%B %d, %Y")

    # Build outcome definitions table
    outcome_definitions = """
    <tr><td>Death within 90 days</td><td>All-cause mortality occurring within 90 days of the index craniotomy procedure, identified via death date records</td></tr>
    <tr><td>Venous Thromboembolism (VTE)</td><td>Deep vein thrombosis or pulmonary embolism (ICD-10-CM: I26.*) diagnosed within 1-90 days post-craniotomy</td></tr>
    <tr><td>Sepsis</td><td>Post-operative sepsis diagnosis within 1-90 days of craniotomy</td></tr>
    <tr><td>Wound Infection / CSF Leak</td><td>Surgical site infection, wound dehiscence, or cerebrospinal-fluid leak specific to craniotomy within 1-90 days</td></tr>
    <tr><td>Pneumonia/Atelectasis</td><td>Post-operative pneumonia or atelectasis within 1-90 days of craniotomy</td></tr>
    <tr><td>Catheter-Associated UTI (CAUTI)</td><td>Catheter-associated urinary tract infection within 1-90 days post-craniotomy</td></tr>
    <tr><td>Bowel Obstruction</td><td>Ileus or bowel obstruction diagnosis within 1-90 days of craniotomy</td></tr>
    """

    # Build package versions table
    package_rows = ""
    for pkg, ver in sorted(packages.items()):
        package_rows += f"<tr><td>{pkg}</td><td>{ver}</td></tr>\n"

    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Methods Document - GLP-1 and Craniotomy Outcomes</title>
    <style>
        :root {{
            --primary-color: #1a365d;
            --secondary-color: #2c5282;
            --accent-color: #3182ce;
            --text-color: #2d3748;
            --light-bg: #f7fafc;
            --border-color: #e2e8f0;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 12pt;
            line-height: 1.8;
            color: var(--text-color);
            max-width: 8.5in;
            margin: 0 auto;
            padding: 1in;
            background: white;
        }}

        @media print {{
            body {{
                padding: 0;
            }}
        }}

        h1 {{
            font-size: 16pt;
            font-weight: bold;
            text-align: center;
            margin-bottom: 24pt;
            color: var(--primary-color);
        }}

        h2 {{
            font-size: 14pt;
            font-weight: bold;
            margin-top: 24pt;
            margin-bottom: 12pt;
            color: var(--primary-color);
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 6pt;
        }}

        h3 {{
            font-size: 12pt;
            font-weight: bold;
            margin-top: 18pt;
            margin-bottom: 9pt;
            color: var(--secondary-color);
        }}

        p {{
            margin-bottom: 12pt;
            text-align: justify;
        }}

        .abstract {{
            background: var(--light-bg);
            padding: 20px;
            margin-bottom: 24pt;
            border-left: 4px solid var(--accent-color);
        }}

        .abstract h2 {{
            margin-top: 0;
            border-bottom: none;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 16pt 0;
            font-size: 10pt;
        }}

        table caption {{
            font-weight: bold;
            text-align: left;
            margin-bottom: 8pt;
            font-size: 11pt;
        }}

        th, td {{
            border: 1px solid var(--border-color);
            padding: 8px 12px;
            text-align: left;
            vertical-align: top;
        }}

        th {{
            background: var(--light-bg);
            font-weight: bold;
        }}

        .formula {{
            font-family: 'Courier New', monospace;
            background: var(--light-bg);
            padding: 12px 16px;
            margin: 12pt 0;
            border-radius: 4px;
            overflow-x: auto;
        }}

        .note {{
            font-size: 10pt;
            color: #666;
            font-style: italic;
            margin-top: 8pt;
        }}

        ul, ol {{
            margin: 12pt 0 12pt 24pt;
        }}

        li {{
            margin-bottom: 6pt;
        }}

        .ref {{
            font-size: 10pt;
        }}

        .header-info {{
            text-align: center;
            margin-bottom: 24pt;
            font-size: 11pt;
        }}

        .section-number {{
            color: var(--accent-color);
            margin-right: 8pt;
        }}

        code {{
            font-family: 'Courier New', monospace;
            font-size: 10pt;
            background: var(--light-bg);
            padding: 2px 6px;
            border-radius: 3px;
        }}

        .two-column {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }}

        @media (max-width: 600px) {{
            .two-column {{
                grid-template-columns: 1fr;
            }}
        }}

        .statistics-box {{
            background: #edf2f7;
            border: 1px solid var(--border-color);
            padding: 16px;
            margin: 16pt 0;
            border-radius: 4px;
        }}

        .version-info {{
            font-size: 9pt;
            color: #666;
            text-align: center;
            margin-top: 36pt;
            padding-top: 12pt;
            border-top: 1px solid var(--border-color);
        }}
    </style>
</head>
<body>
    <h1>Supplementary Methods Document</h1>

    <div class="header-info">
        <strong>Association Between GLP-1 Receptor Agonist Use and Postoperative Outcomes<br>
        Following Spine Surgery: A Retrospective Cohort Analysis</strong><br><br>
        Document Generated: {generation_date}<br>
        Analysis Version: 1.0.0
    </div>

    <div class="abstract">
        <h2>Methods Summary</h2>
        <p>
            This document provides detailed methodology for a retrospective cohort study examining
            the association between pre-operative glucagon-like peptide-1 (GLP-1) receptor agonist
            use and postoperative outcomes in {total_n:,} patients undergoing craniotomy.
            Data were extracted from the Epic Cosmos federated EHR
            database via the Stanford Cosmos platform. Statistical analyses included chi-square
            tests and odds ratio calculations with 95% confidence intervals for 12 postoperative
            outcomes stratified by body mass index (BMI) category.
        </p>
    </div>

    <h2><span class="section-number">1.</span>Study Design and Setting</h2>

    <h3>1.1 Study Design</h3>
    <p>
        This was a retrospective cohort study comparing postoperative outcomes between patients
        who received GLP-1 receptor agonists within 12 months prior to craniotomy (exposed group)
        and those who did not receive these medications (unexposed group). The study followed
        the Strengthening the Reporting of Observational Studies in Epidemiology (STROBE) guidelines
        for cohort studies.
    </p>

    <h3>1.2 Data Source</h3>
    <p>
        Data were obtained from the Epic Cosmos federated EHR database
        accessed through the Stanford Cosmos research platform. Cosmos is a federated research
        network that enables secure analysis of de-identified patient data from multiple health
        systems while maintaining patient privacy. The Cosmos data includes Cosmos-participating health systems
        claims providing comprehensive capture of diagnoses, procedures, and pharmacy dispensing
        records contributed by Cosmos-participating health systems.
    </p>

    <h3>1.3 Study Period</h3>
    <p>
        The study period spanned from <strong>January 1, 2023 to January 1, 2026</strong>. This
        timeframe was selected to capture contemporary surgical practices and the increasing
        utilization of GLP-1 receptor agonists following FDA approvals for obesity indications
        (semaglutide in 2021, tirzepatide in 2023).
    </p>

    <h2><span class="section-number">2.</span>Patient Selection</h2>

    <h3>2.1 Inclusion Criteria</h3>
    <ul>
        <li>Adults (≥18 years) undergoing craniotomy captured in Cosmos-participating health systems</li>
        <li>Underwent <strong>general craniotomy</strong> — identified in the Cosmos cohort grouper
            "SL Craniotomy General". <em>[CPT codes pending; typical general craniotomy codes
            include 61304, 61312, 61313, 61314, 61315, 61320, 61321, and the supratentorial /
            infratentorial craniotomy series. Final list to be supplied by data team.]</em></li>
        <li>Underwent <strong>skull-base craniotomy</strong> — identified in the Cosmos cohort
            grouper "SL Craniotomy Skull Base". <em>[CPT codes pending; typical skull-base
            craniotomy codes include the 61580–61619 (approach) and 61605–61616 (definitive)
            series. Final list to be supplied by data team.]</em></li>
        <li>Index procedure performed during the study period (1/1/2023 – 1/1/2026)</li>
        <li>Continuous enrollment for 12 months prior to craniotomy (to assess GLP-1 exposure)
            and minimum 90 days post-craniotomy (to assess outcomes)</li>
    </ul>

    <h3>2.2 Cohort Composition</h3>
    <p>
        The final study cohort comprised <strong>{total_n:,}</strong> patients:
    </p>
    <ul>
        <li><strong>GLP-1 Group:</strong> {glp1_total:,} patients ({glp1_total/total_n*100:.1f}%)
            who received GLP-1 receptor agonists within 12 months prior to surgery</li>
        <li><strong>Non-GLP-1 Group:</strong> {non_glp1_total:,} patients ({non_glp1_total/total_n*100:.1f}%)
            who did not receive GLP-1 receptor agonists in the pre-operative period</li>
    </ul>

    <h2><span class="section-number">3.</span>Exposure Definition</h2>

    <h3>3.1 GLP-1 Receptor Agonist Exposure</h3>
    <p>
        The exposure of interest was pre-operative use of GLP-1 receptor agonists, defined as
        any pharmacy dispensing claim for the following medication classes within 12 months
        prior to the index craniotomy:
    </p>
    <ul>
        <li><strong>GLP-1 Receptor Agonists:</strong> semaglutide (Ozempic®, Wegovy®, Rybelsus®),
            liraglutide (Victoza®, Saxenda®), dulaglutide (Trulicity®), exenatide (Byetta®, Bydureon®),
            lixisenatide (Adlyxin®)</li>
        <li><strong>Dual GIP/GLP-1 Receptor Agonists:</strong> tirzepatide (Mounjaro®, Zepbound®)</li>
    </ul>
    <p>
        The 12-month lookback window was selected to capture both chronic users and those who
        may have initiated therapy for pre-operative weight optimization.
    </p>

    <h2><span class="section-number">4.</span>Outcome Definitions</h2>

    <p>
        Twelve postoperative outcomes were assessed, categorized into mortality, cardiovascular,
        infectious, gastrointestinal, and surgical complications. Outcomes were identified using
        ICD-10-CM diagnosis codes and CPT procedure codes occurring within specified time windows
        following the index surgery.
    </p>

    <table>
        <caption>Table S1. Outcome Definitions and Ascertainment Windows</caption>
        <thead>
            <tr>
                <th style="width: 30%;">Outcome</th>
                <th style="width: 70%;">Definition</th>
            </tr>
        </thead>
        <tbody>
            {outcome_definitions}
        </tbody>
    </table>

    <h2><span class="section-number">5.</span>Covariates</h2>

    <h3>5.1 Body Mass Index (BMI)</h3>
    <p>
        BMI was the primary stratification variable, categorized according to World Health
        Organization (WHO) classifications:
    </p>
    <ul>
        <li><strong>Underweight:</strong> BMI &lt; 18.5 kg/m²</li>
        <li><strong>Normal weight:</strong> BMI 18.5–24.9 kg/m²</li>
        <li><strong>Overweight:</strong> BMI 25.0–29.9 kg/m²</li>
        <li><strong>Obese:</strong> BMI ≥ 30.0 kg/m²</li>
    </ul>
    <p>
        BMI stratification was performed to assess whether the effect of GLP-1 exposure varied
        across weight categories and to address potential confounding by obesity, given that
        GLP-1 agonists are preferentially prescribed to patients with higher BMI.
    </p>

    <h2><span class="section-number">6.</span>Statistical Analysis</h2>

    <h3>6.1 Descriptive Statistics</h3>
    <p>
        Baseline characteristics were summarized using frequencies and percentages for categorical
        variables. The distribution of BMI categories between GLP-1 and non-GLP-1 groups was
        compared using the chi-square test for independence.
    </p>

    <h3>6.2 Primary Analysis</h3>
    <p>
        For each outcome, we constructed 2×2 contingency tables comparing event rates between
        GLP-1 and non-GLP-1 groups. The primary measure of association was the <strong>odds ratio (OR)</strong>
        with 95% confidence intervals (CI), calculated as:
    </p>

    <div class="formula">
        OR = (a × d) / (b × c)
        <br><br>
        where: a = events in GLP-1 group, b = non-events in GLP-1 group,
        <br>
        &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; c = events in non-GLP-1 group, d = non-events in non-GLP-1 group
    </div>

    <h3>6.3 Confidence Interval Calculation</h3>
    <p>
        95% confidence intervals for odds ratios were calculated using Woolf's method
        (log transformation with normal approximation):
    </p>

    <div class="formula">
        SE(ln(OR)) = √(1/a + 1/b + 1/c + 1/d)
        <br><br>
        95% CI = exp(ln(OR) ± 1.96 × SE(ln(OR)))
    </div>

    <p>
        When any cell count was zero, a continuity correction of 0.5 was added to all cells
        before calculation.
    </p>

    <h3>6.4 Hypothesis Testing</h3>
    <p>
        Statistical significance was assessed using:
    </p>
    <ul>
        <li><strong>Chi-square test of independence:</strong> Used when all expected cell
            counts were ≥5</li>
        <li><strong>Fisher's exact test:</strong> Used when any expected cell count was &lt;5,
            providing exact p-values for sparse tables</li>
    </ul>
    <p>
        A two-sided p-value &lt;0.05 was considered statistically significant. Given the
        exploratory nature of this analysis across multiple outcomes, results should be
        interpreted with consideration of multiple comparisons.
    </p>

    <h3>6.5 Additional Measures</h3>

    <div class="statistics-box">
        <strong>Relative Risk (RR):</strong>
        <div class="formula">RR = [a/(a+b)] / [c/(c+d)]</div>

        <strong>Absolute Risk Difference (ARD):</strong>
        <div class="formula">ARD = [a/(a+b)] - [c/(c+d)]</div>

        <strong>Number Needed to Treat/Harm (NNT/NNH):</strong>
        <div class="formula">NNT = 1 / |ARD|</div>
        <p class="note">
            Positive NNT indicates benefit (number needed to treat for one patient to benefit);
            negative values indicate harm (number needed to harm).
        </p>
    </div>

    <h3>6.6 Stratified Analysis</h3>
    <p>
        BMI-stratified analyses were performed to examine whether the association between
        GLP-1 use and outcomes varied across BMI categories. Odds ratios with 95% CIs were
        calculated within each BMI stratum. This approach addresses potential confounding by
        BMI and allows assessment of effect modification.
    </p>

    <h3>6.7 Handling of Suppressed Cells</h3>
    <p>
        Per Cosmos data use agreement and privacy requirements, cell counts ≤10 were suppressed
        in the source data (reported as "10 or fewer"). For statistical calculations involving
        suppressed cells, a midpoint estimate of 5 was used. Outcomes with substantial cell
        suppression should be interpreted with caution.
    </p>

    <h2><span class="section-number">7.</span>Software and Computational Environment</h2>

    <h3>7.1 Analysis Platform</h3>
    <p>
        All statistical analyses were performed using Python programming language with
        established scientific computing libraries. The analysis pipeline was designed for
        reproducibility and version-controlled using Git.
    </p>

    <table>
        <caption>Table S2. Software Package Versions</caption>
        <thead>
            <tr>
                <th>Package</th>
                <th>Version</th>
            </tr>
        </thead>
        <tbody>
            {package_rows}
        </tbody>
    </table>

    <h3>7.2 Key Package Functions</h3>
    <ul>
        <li><strong>pandas:</strong> Data manipulation and aggregation</li>
        <li><strong>numpy:</strong> Numerical computations and array operations</li>
        <li><strong>scipy.stats:</strong> Chi-square tests (<code>chi2_contingency</code>),
            Fisher's exact test (<code>fisher_exact</code>)</li>
        <li><strong>plotly:</strong> Interactive visualization generation</li>
        <li><strong>msoffcrypto-tool:</strong> Decryption of password-protected Excel exports</li>
    </ul>

    <h2><span class="section-number">8.</span>Limitations</h2>

    <p>
        Several limitations should be considered when interpreting these results:
    </p>

    <ol>
        <li><strong>Observational Design:</strong> This retrospective cohort study cannot
            establish causation. Observed associations may be influenced by unmeasured confounding.</li>

        <li><strong>Confounding by Indication:</strong> GLP-1 agonists are prescribed for
            diabetes and obesity management. Patients receiving these medications may differ
            systematically from non-users in ways that affect surgical outcomes (e.g., better
            diabetes control, engagement with healthcare, socioeconomic factors).</li>

        <li><strong>Limited Covariate Adjustment:</strong> The current analysis stratifies
            by BMI but does not adjust for other potential confounders including age, sex,
            comorbidities, surgical complexity, or surgeon experience.</li>

        <li><strong>Exposure Misclassification:</strong> GLP-1 exposure was defined by
            pharmacy dispensing claims, which may not reflect actual medication adherence.
            The 12-month lookback window may include patients who discontinued therapy
            before surgery.</li>

        <li><strong>Cosmos Catchment:</strong> Results are derived from patients in the Cosmos network
            (predominantly ≥65 years) and may not generalize to younger populations or
            those with commercial insurance.</li>

        <li><strong>Cell Suppression:</strong> Small cell counts were suppressed per Cosmos
            requirements, introducing uncertainty in estimates for rare outcomes.</li>

        <li><strong>Multiple Comparisons:</strong> Analysis of 12 outcomes increases the
            risk of Type I error. Significant findings should be validated in independent
            cohorts.</li>

        <li><strong>Temporal Considerations:</strong> The study period (2023-2026) represents
            early adoption of newer GLP-1 formulations. Prescribing patterns and patient
            selection may evolve over time.</li>
    </ol>

    <h2><span class="section-number">9.</span>Ethical Considerations</h2>

    <p>
        This study utilized de-identified data from the Cosmos federated EHR database accessed through
        the Stanford Cosmos platform. The data use agreement and analysis protocols comply
        with the Health Insurance Portability and Accountability Act (HIPAA) Privacy Rule.
        As this research involved only de-identified data, it was exempt from Institutional
        Review Board (IRB) review per 45 CFR 46.104(d)(4).
    </p>

    <h2><span class="section-number">10.</span>Data Availability</h2>

    <p>
        The data underlying this study were obtained from the Epic Cosmos federated EHR
        database, accessed through Stanford's Cosmos research instance. Due to data-use
        agreement restrictions and patient privacy requirements, the raw data cannot be shared
        publicly. Researchers interested in accessing similar data should apply through their
        institution's Cosmos research-access workflow or contact the Epic Cosmos team.
    </p>

    <p>
        Analysis code is available at: [GitHub repository URL to be added upon publication]
    </p>

    <h2><span class="section-number">11.</span>References</h2>

    <div class="ref">
        <ol>
            <li>von Elm E, Altman DG, Egger M, et al. The Strengthening the Reporting of
                Observational Studies in Epidemiology (STROBE) statement: guidelines for
                reporting observational studies. <em>Lancet</em>. 2007;370(9596):1453-1457.</li>

            <li>Agresti A. <em>An Introduction to Categorical Data Analysis</em>. 3rd ed.
                Hoboken, NJ: Wiley; 2019.</li>

            <li>Woolf B. On estimating the relation between blood group and disease.
                <em>Ann Hum Genet</em>. 1955;19(4):251-253.</li>

            <li>World Health Organization. <em>Obesity: preventing and managing the global
                epidemic</em>. WHO Technical Report Series 894. Geneva: WHO; 2000.</li>

            <li>Wilding JPH, Batterham RL, Calanna S, et al. Once-weekly semaglutide in
                adults with overweight or obesity. <em>N Engl J Med</em>. 2021;384(11):989-1002.</li>

            <li>Jastreboff AM, Aronne LJ, Ahmad NN, et al. Tirzepatide once weekly for the
                treatment of obesity. <em>N Engl J Med</em>. 2022;387(3):205-216.</li>
        </ol>
    </div>

    <div class="version-info">
        <p>
            Document generated by GLP-1 Craniotomy Analysis Pipeline v1.0.0<br>
            Stanford University School of Medicine<br>
            {generation_date}
        </p>
    </div>
</body>
</html>
    """

    # Ensure output directory exists
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Write the HTML file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"Methods document generated: {output_path.absolute()}")
    return str(output_path.absolute())


if __name__ == '__main__':
    print("Methods generator module loaded.")
    print("\nPackage versions detected:")
    for pkg, ver in get_package_versions().items():
        print(f"  {pkg}: {ver}")
