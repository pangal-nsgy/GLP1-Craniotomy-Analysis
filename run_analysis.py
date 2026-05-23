#!/usr/bin/env python3
"""
GLP-1 Craniotomy Outcomes Analysis — Main Pipeline

Each invocation produces a single self-contained output directory:

    output/run_<YYYYMMDD_HHMMSS>/
        analysis_report.html              ← interactive (legacy quick-look)
        methods_document.html             ← supplementary methods (legacy)
        Full_Findings_Report.html         ← all findings, all strata, side-by-side
        Comprehensive_Analysis.html       ← JNS-format comprehensive HTML
        Comprehensive_Analysis.docx       ← JNS-format comprehensive DOCX (8 tables, 7 figures)
        GLP1_JNS_Analysis.html            ← JNS publication HTML
        GLP1_JNS_Analysis.docx            ← JNS publication DOCX
        Methods_Section_JNS.docx          ← JNS methods section
        CNS_2026_Abstract.docx            ← CNS 2026 abstract (≤300 words)
        figures/
            Figure1_ForestPlot.{html,png}, ..., Figure7_T2DM_Stratified.{html,png}

Usage:
    python run_analysis.py
    python run_analysis.py --data-path /path/to/data --password YOUR_PASSWORD
    python run_analysis.py --help

Environment Variables:
    GLP1_DATA_PATH      — Directory containing the encrypted .xlsx exports
    GLP1_DATA_PASSWORD  — Password for those exports

Author: Dhiraj Pangal, MD — Stanford University School of Medicine
"""

import argparse
import os
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from src.data_loader import load_all_outcomes
from src.statistics import (
    compute_all_statistics,
    compute_bmi_stratified_statistics,
    compute_t2dm_stratified_statistics,
)
from src.report_generator import generate_html_report
from src.methods_generator import generate_methods_html
from src.publication_report import (
    generate_publication_html, generate_publication_docx, generate_methods_docx,
)
from src.comprehensive_report import generate_comprehensive_docx, generate_comprehensive_html
from src.full_findings_report import generate_full_findings_html
from src.cns_abstract import generate_cns_abstract_docx


def print_banner():
    banner = """
    ╔══════════════════════════════════════════════════════════════════╗
    ║                                                                  ║
    ║   GLP-1 Receptor Agonists & Craniotomy Outcomes      ║
    ║                                                                  ║
    ║   Stanford University School of Medicine                         ║
    ║                                                                  ║
    ╚══════════════════════════════════════════════════════════════════╝
    """
    print(banner)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description='Analyze GLP-1 effects on craniotomy outcomes',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('--data-path', type=str,
                        default=os.environ.get('GLP1_DATA_PATH'),
                        help='Path to directory of encrypted Cosmos .xlsx files')
    parser.add_argument('--password', type=str,
                        default=os.environ.get('GLP1_DATA_PASSWORD'),
                        help='Password for the encrypted .xlsx files')
    parser.add_argument('--output-root', type=str, default='output',
                        help='Top-level output directory (default: ./output). '
                             'Each run creates a timestamped subfolder under this.')
    parser.add_argument('--verbose', '-v', action='store_true')
    return parser.parse_args()


def validate_inputs(args):
    errors = []
    if not args.data_path:
        errors.append("Data path is required (--data-path or $GLP1_DATA_PATH).")
    if not args.password:
        errors.append("Password is required (--password or $GLP1_DATA_PASSWORD).")
    if args.data_path and not Path(args.data_path).exists():
        errors.append(f"Data path does not exist: {args.data_path}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        sys.exit(1)


def main():
    print_banner()
    args = parse_arguments()
    validate_inputs(args)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(args.output_root) / f'run_{timestamp}'
    run_dir.mkdir(parents=True, exist_ok=True)

    data_path = Path(args.data_path)

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting pipeline.")
    print(f"  Run directory: {run_dir.resolve()}")
    print()

    # =========================================================================
    # Step 1 — Load data
    # =========================================================================
    print("=" * 60)
    print("STEP 1: Loading Data")
    print("=" * 60)
    print(f"Data source: {data_path}")
    try:
        outcomes = load_all_outcomes(data_path, args.password)
        print(f"\nLoaded {len(outcomes)} outcome files.\n")
    except Exception as e:
        print(f"ERROR: Failed to load data: {e}")
        sys.exit(1)

    # =========================================================================
    # Step 2 — Statistical analysis
    # =========================================================================
    print("=" * 60)
    print("STEP 2: Statistical Analysis")
    print("=" * 60)
    print("Computing primary statistics...")
    results = compute_all_statistics(outcomes)
    print("Computing BMI-stratified statistics...")
    bmi_results = compute_bmi_stratified_statistics(outcomes)
    print("Computing T2DM-stratified statistics...")
    t2dm_results = compute_t2dm_stratified_statistics(outcomes)

    significant = {k: v for k, v in results.items() if v.is_significant}
    protective = [k for k, v in significant.items() if v.odds_ratio < 1]
    harmful    = [k for k, v in significant.items() if v.odds_ratio > 1]

    print(f"\n  Outcomes analyzed: {len(results)}")
    print(f"  Significant findings (p<0.05): {len(significant)}")
    print(f"    Protective (OR<1): {len(protective)}")
    print(f"    Harmful (OR>1): {len(harmful)}")

    if args.verbose and significant:
        print("\nSignificant findings (overall):")
        for name, r in sorted(significant.items(), key=lambda x: x[1].p_value):
            arrow = "↓" if r.odds_ratio < 1 else "↑"
            print(f"  {arrow} {name}: OR={r.odds_ratio:.2f} (p={r.p_value:.4f})")

    # =========================================================================
    # Step 3 — Legacy interactive HTML + methods supplement
    # =========================================================================
    print("\n" + "=" * 60)
    print("STEP 3: Legacy interactive report + methods supplement")
    print("=" * 60)
    legacy_report = generate_html_report(
        outcomes=outcomes, results=results,
        bmi_stratified_results=bmi_results,
        output_path=str(run_dir / 'analysis_report.html'),
    )
    print(f"  analysis_report.html  → {legacy_report}")
    legacy_methods = generate_methods_html(
        outcomes=outcomes, results=results,
        output_path=str(run_dir / 'methods_document.html'),
    )
    print(f"  methods_document.html → {legacy_methods}")

    # =========================================================================
    # Step 4 — JNS publication-quality reports
    # =========================================================================
    print("\n" + "=" * 60)
    print("STEP 4: JNS Publication Reports")
    print("=" * 60)
    pub_html = generate_publication_html(
        outcomes=outcomes, results=results,
        bmi_stratified_results=bmi_results,
        output_path=str(run_dir / 'GLP1_JNS_Analysis.html'),
    )
    print(f"  GLP1_JNS_Analysis.html → {pub_html}")
    pub_docx = generate_publication_docx(
        outcomes=outcomes, results=results,
        bmi_stratified_results=bmi_results,
        output_path=str(run_dir / 'GLP1_JNS_Analysis.docx'),
    )
    print(f"  GLP1_JNS_Analysis.docx → {pub_docx}")
    methods_docx = generate_methods_docx(
        outcomes=outcomes, results=results,
        output_path=str(run_dir / 'Methods_Section_JNS.docx'),
    )
    print(f"  Methods_Section_JNS.docx → {methods_docx}")

    # =========================================================================
    # Step 5 — Comprehensive publication report (with embedded figures)
    # =========================================================================
    print("\n" + "=" * 60)
    print("STEP 5: Comprehensive Publication Report")
    print("=" * 60)
    comp_html = generate_comprehensive_html(
        outcomes=outcomes, results=results, bmi_results=bmi_results,
        output_path=str(run_dir / 'Comprehensive_Analysis.html'),
    )
    print(f"  Comprehensive_Analysis.html → {comp_html}")
    comp_docx = generate_comprehensive_docx(
        outcomes=outcomes, results=results, bmi_results=bmi_results,
        output_path=str(run_dir / 'Comprehensive_Analysis.docx'),
        t2dm_results=t2dm_results,
    )
    print(f"  Comprehensive_Analysis.docx → {comp_docx}")
    print(f"  Figures written to: {run_dir / 'figures'}")

    # =========================================================================
    # Step 6 — Full findings HTML (overall + diabetic + non-diabetic + EM)
    # =========================================================================
    print("\n" + "=" * 60)
    print("STEP 6: Full Findings Report")
    print("=" * 60)
    full_html = generate_full_findings_html(
        outcomes=outcomes, results=results, bmi_results=bmi_results,
        output_path=str(run_dir / 'Full_Findings_Report.html'),
    )
    print(f"  Full_Findings_Report.html → {full_html}")

    # =========================================================================
    # Step 7 — CNS 2026 abstract
    # =========================================================================
    print("\n" + "=" * 60)
    print("STEP 7: CNS 2026 Abstract")
    print("=" * 60)
    cns_path = generate_cns_abstract_docx(
        outcomes=outcomes, results=results,
        output_path=str(run_dir / 'CNS_2026_Abstract.docx'),
        figures_dir=run_dir / 'figures',
    )
    print(f"  CNS_2026_Abstract.docx → {cns_path}")

    # =========================================================================
    # Summary
    # =========================================================================
    total_n = outcomes[next(iter(outcomes))].glp1_total + outcomes[next(iter(outcomes))].non_glp1_total
    glp1_n  = outcomes[next(iter(outcomes))].glp1_total

    print("\n" + "=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)
    print(f"""
Summary:
  - Patients analyzed: {total_n:,}
  - GLP-1 users: {glp1_n:,}
  - Outcomes analyzed: {len(outcomes)}
  - Significant findings: {len(significant)}

Run folder: {run_dir.resolve()}

  - Full_Findings_Report.html      (start here for the cross-strata view)
  - Comprehensive_Analysis.{{html,docx}}  (JNS submission package)
  - GLP1_JNS_Analysis.{{html,docx}}
  - Methods_Section_JNS.docx
  - CNS_2026_Abstract.docx
  - analysis_report.html, methods_document.html  (legacy quick-look)
  - figures/                        (7 publication figures)
""")
    return 0


if __name__ == '__main__':
    sys.exit(main())
