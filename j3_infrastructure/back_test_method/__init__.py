"""백테스트 메서드 공용 인프라.

주요 export:
    run_backtest                  - sequential 백테스트 (직접 호출용)
    run_walk_forward_backtest     - WFO 백테스트 (직접 호출용)
    run_backtest_method           - 통합 디스패처 (method='sequential'|'walk_forward')
    resolve_backtest_method       - 메서드 이름 → 함수
    save_backtest_artifacts       - 결과 → CSV/HTML/manifest 저장
    build_market_return_comparison - 시장 대비 수익률 비교
    print_run_header / print_account_summary / print_market_comparison /
    print_wfo_sections / print_artifact_paths - 콘솔 요약 헬퍼
"""
from .sequential_backtest import run_backtest
from .walk_forward_backtest import run_walk_forward_backtest
from .portfolio_rebalancing_backtest import run_portfolio_rebalancing_backtest
from .dispatcher import run_backtest_method, resolve_backtest_method
from .backtest_artifacts import save_backtest_artifacts
from .market_benchmark import build_market_return_comparison
from .backtest_result import BacktestResult, PerAccountResult, ByCurrency
from .console_summary import (
    print_run_header,
    print_account_summary,
    print_market_comparison,
    print_wfo_sections,
    print_artifact_paths,
)

__all__ = [
    'run_backtest',
    'run_walk_forward_backtest',
    'run_portfolio_rebalancing_backtest',
    'run_backtest_method',
    'resolve_backtest_method',
    'save_backtest_artifacts',
    'build_market_return_comparison',
    'BacktestResult',
    'PerAccountResult',
    'ByCurrency',
    'print_run_header',
    'print_account_summary',
    'print_market_comparison',
    'print_wfo_sections',
    'print_artifact_paths',
]

