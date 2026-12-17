"""Fixed-ratio analysis settings for this strategy's backtest artifacts."""
from pathlib import Path
import sys

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from j4_do_strategies.rebalancing_fixed.config_runtime import (
    ANALYSIS_RESULTS_DIR,
    BACKTEST_RESULTS_DIR,
)

ANALYSIS_DIR = Path(__file__).resolve().parent
BACKTEST_DIR = ANALYSIS_DIR

USE_LATEST_MANIFEST = True
MANIFEST_PATH = BACKTEST_RESULTS_DIR / "latest_manifest.json"
BACKTEST_RESULT_CSV = None
TRADE_LOG_CSV = None

OUTPUT_DIR = ANALYSIS_RESULTS_DIR
REPORT_NAME = "rebalancing_fixed_analysis"
OUTPUT_HTML = "rebalancing_fixed_chart.html"

GENERATE_PERFORMANCE_REPORT = True
GENERATE_RISK_ANALYSIS = True
GENERATE_TRADE_ANALYSIS = True
AUTO_OPEN = False
SHOW_BUY_SIGNALS = True
SHOW_SELL_SIGNALS = True
SHOW_MOVING_AVERAGE = True
SHOW_VOLUME = True
MA_PERIODS = [20, 60, 120]
CHART_THEME = "plotly_dark"
CHART_HEIGHT = 800
BUY_MARKER = {"color": "lime", "size": 12, "symbol": "triangle-up"}
SELL_MARKER = {"color": "red", "size": 12, "symbol": "triangle-down"}


