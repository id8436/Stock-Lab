"""
Shared analysis defaults

분석할 백테스트 결과 및 옵션을 설정합니다.

manifest 모드(USE_LATEST_MANIFEST=True):
  - MANIFEST_PATH의 백테스트 결과(latest_manifest.json)를 사용합니다.
  - BACKTEST_RESULT_CSV / TRADE_LOG_CSV 를 직접 지정할 필요 없습니다.

수동 지정 모드(USE_LATEST_MANIFEST=False):
  - BACKTEST_RESULT_CSV, TRADE_LOG_CSV 를 직접 입력하세요.
"""
from pathlib import Path
import os
import sys

# 프로젝트 루트 경로 추가 (standalone 실행 시 import 안정화)
_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# ==================== manifest input ====================
# True면 MANIFEST_PATH의 백테스트 결과를 읽습니다.
USE_LATEST_MANIFEST = True

# Generic default; callers should set this environment variable or supply a
# strategy-specific config module when using the shared analysis entry point.
MANIFEST_PATH = Path(
    os.environ.get("BACKTEST_MANIFEST_PATH", str(Path.cwd() / "latest_manifest.json"))
)

# ==================== 백테스트 결과 경로 (수동 지정) ====================
# USE_LATEST_MANIFEST=False 일 때만 사용됩니다.
BACKTEST_RESULT_CSV = None   # portfolio_history.csv 경로
TRADE_LOG_CSV = None         # trades.csv 경로


# ==================== 분석 옵션 ====================
GENERATE_PERFORMANCE_REPORT = True   # 성과 리포트
GENERATE_RISK_ANALYSIS = True        # 리스크 분석
GENERATE_TRADE_ANALYSIS = True       # 거래 분석

REPORT_FORMAT = 'html'               # 'html', 'csv', 'json'

METRICS = [
    'total_return',
    'win_rate',
    'profit_factor',
    'sharpe_ratio',
    'max_drawdown',
    'avg_profit',
    'avg_loss',
]


# ==================== 출력 설정 ====================
OUTPUT_DIR = Path(__file__).resolve().parent / 'analysis_results'
REPORT_NAME = 'backtest_analysis'
AUTO_OPEN = True   # 분석 완료 후 HTML 자동 열기


# ==================== 시각화 옵션 ====================
SHOW_BUY_SIGNALS = True
SHOW_SELL_SIGNALS = True
SHOW_MOVING_AVERAGE = True
SHOW_VOLUME = True

MA_PERIODS = [20, 60, 120]

CHART_THEME = 'plotly_dark'
CHART_HEIGHT = 800

OUTPUT_HTML = 'backtest_chart.html'

BUY_MARKER = dict(color='lime', size=12, symbol='triangle-up')
SELL_MARKER = dict(color='red',  size=12, symbol='triangle-down')

