"""현재 J3 실행 경로와 fixed-ratio 설정을 확인하는 import smoke test."""
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from j4_do_strategies.rebalancing_fixed import step01_config as config
from j2_strategies.rebalancing_strategy.fixed_ratio_rebalancing import FixedRatioRebalancingStrategy
from j3_infrastructure import run_portfolio_rebalancing_backtest
from j3_infrastructure.back_test_method.portfolio_rebalancing_backtest import _build_strategy


def main() -> None:
    assert callable(run_portfolio_rebalancing_backtest)
    for account in config.accounts.values():
        strategy = _build_strategy(account["rebalance"])
        assert isinstance(strategy, FixedRatioRebalancingStrategy)
    print("J4 fixed-ratio workflow imports and configuration: OK")


def test_j4_workflow_imports():
    main()


if __name__ == "__main__":
    main()
