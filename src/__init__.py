"""
GLP-1 Craniotomy Outcomes Analysis

This package provides tools for analyzing the association between
GLP-1 receptor agonist use and postoperative outcomes in craniotomy patients.

Modules:
    data_loader: Functions to load and parse encrypted Epic Cosmos Excel exports
    statistics: Statistical analysis functions (chi-square, odds ratios, etc.)
    report_generator: HTML report generation with interactive visualizations
"""

__version__ = "0.1.0"
__author__ = "Dhiraj Pangal, MD"

from .data_loader import load_all_outcomes, load_single_outcome
from .statistics import analyze_outcome, compute_all_statistics
from .report_generator import generate_html_report
from .methods_generator import generate_methods_html
