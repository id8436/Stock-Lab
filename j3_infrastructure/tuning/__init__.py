"""
Tuning utilities and optimization infrastructure.

Consolidates hyperparameter tuning tools for reuse across modules.
"""

from .utils import (
    add_sys_paths,
    build_result_row,
    extract_best_params,
    extract_risk_params,
    load_module_from_path,
    resolve_tuning_method,
    sample_random_params_from_specs,
    save_sorted_results_csv,
    write_json,
)

from .runners.backtest_executor import execute_backtest_once, evaluate_params, print_trial_result
from .runners.search_runners import run_optuna, run_search_with_param_iter, run_random, run_grid
from .runners.result_formatter import print_header, print_best_params
from .runners.io_handler import load_backtest_inputs, run_best_backtest
from .reporters import build_scope_comparison_html, build_tuning_run_overview_html
from .excel_utils import safe_name, sanitize_excel_sheet_title, make_unique_excel_sheet_title
from .scope_runner import run_tuning_once
from .tuning_report import (
    build_scope_comparison_rows,
    write_combined_tuning_excel,
    write_independent_tuning_excel,
)
from .parameter_impact import build_parameter_impact_tables, write_parameter_impact_report

__all__ = [
    # utils
    "add_sys_paths", "build_result_row", "extract_best_params", "extract_risk_params",
    "load_module_from_path", "resolve_tuning_method", "sample_random_params_from_specs",
    "save_sorted_results_csv", "write_json",
    # runners
    "execute_backtest_once", "evaluate_params", "print_trial_result",
    "run_optuna", "run_search_with_param_iter", "run_random", "run_grid",
    "print_header", "print_best_params", "load_backtest_inputs", "run_best_backtest",
    # reporters / excel
    "build_scope_comparison_html", "build_tuning_run_overview_html",
    "safe_name", "sanitize_excel_sheet_title", "make_unique_excel_sheet_title",
    # scope runner / tuning report
    "run_tuning_once", "build_scope_comparison_rows", "write_combined_tuning_excel",
    "write_independent_tuning_excel",
    "build_parameter_impact_tables", "write_parameter_impact_report",
]
