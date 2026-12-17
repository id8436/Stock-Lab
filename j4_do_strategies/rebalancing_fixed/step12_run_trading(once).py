"""계좌별 고정 비율 리밸런싱 paper/live 1회 실행.
- 다른 프로젝트에서 cron 따위로 관리하기 위함.
"""
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from j3_infrastructure.trading import (
    build_runtime_config,
    print_trading_info,
    run_single_cycle,
    setup_console_encoding,
    setup_logger,
)
from j3_infrastructure.trading.trading_engine import TradingEngine


def main() -> int:
    from j4_do_strategies.rebalancing_fixed import step10_trading_config as config_module

    setup_console_encoding()
    logger = setup_logger(config_module.LOG_DIR)
    config = build_runtime_config(config_module, config_module)
    print_trading_info(logger, config)
    engine = TradingEngine(config)
    logger.info("계좌별 고정 비율 리밸런싱 1회 실행...")
    return 0 if run_single_cycle(engine, logger, config) else 1


if __name__ == "__main__":
    raise SystemExit(main())
