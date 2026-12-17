"""계좌별 고정 비율 리밸런싱 paper/live 런타임 실행."""
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import step10_trading_config as config_module

from j3_infrastructure.trading import (
    build_runtime_config,
    print_trading_info,
    run_loop,
    setup_console_encoding,
    setup_logger,
)
from j3_infrastructure.trading.trading_engine import TradingEngine

MAX_CONSECUTIVE_ERRORS = 5


def main() -> None:
    setup_console_encoding()
    logger = setup_logger(config_module.LOG_DIR)
    config = build_runtime_config(config_module, config_module)
    print_trading_info(logger, config)
    engine = TradingEngine(config)
    logger.info("계좌별 고정 비율 리밸런싱 시작... (Ctrl+C로 중지)")
    try:
        run_loop(engine, logger, config, max_consecutive_errors=MAX_CONSECUTIVE_ERRORS)
    except KeyboardInterrupt:
        logger.info("리밸런싱 중지됨")
    except Exception as exc:
        logger.critical(f"치명적 에러: {exc}", exc_info=True)


if __name__ == "__main__":
    main()

