"""Shared infrastructure public API.

Strategy-specific settings and workflow scripts belong in ``j4_do_strategies``;
this package exposes reusable database, broker, backtest, analysis, and tuning
services only.
"""

from .backtest_config_helpers import build_test_brokers, resolve_account_broker
from .broker_catalog import (
	create_account_broker,
	create_account_runtime,
	create_market_runtime,
)
from .database.db_client.sqlite_client import SQLiteClient
from .database.db_client.unified_db_client import UnifiedDBClient
from .database.db_logic.collect_data_runner import collect_from_config
from .test_trading_client.test_broker import TestBroker
from .back_test_method import (
	print_account_summary,
	print_artifact_paths,
	print_run_header,
	run_portfolio_rebalancing_backtest,
	save_backtest_artifacts,
)
from .back_test_method.result_builder import build_empty_result
from .analysis_tools.risk_analysis import RiskAnalyzer
from .tuning.optimizers import build_combined_optuna_report, build_html_report
from .tuning.validation import (
	build_validation_windows,
	build_walk_forward_windows,
	inspect_data_coverage,
	overlaps_previously_inspected_period,
	slice_backtest_data,
	validation_window_is_complete,
)

__all__ = [
	"SQLiteClient",
	"UnifiedDBClient",
	"TestBroker",
	"build_empty_result",
	"build_test_brokers",
	"build_validation_windows",
	"build_walk_forward_windows",
	"collect_from_config",
	"create_account_broker",
	"create_account_runtime",
	"create_market_runtime",
	"build_combined_optuna_report",
	"build_html_report",
	"inspect_data_coverage",
	"overlaps_previously_inspected_period",
	"print_account_summary",
	"print_artifact_paths",
	"print_run_header",
	"resolve_account_broker",
	"run_portfolio_rebalancing_backtest",
	"save_backtest_artifacts",
	"slice_backtest_data",
	"validation_window_is_complete",
	"RiskAnalyzer",
]

