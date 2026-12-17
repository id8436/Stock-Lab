"""계좌별 고정 비율 리밸런싱 미리보기 (주문 실행 없이)."""
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import step10_trading_config as config_module

from j3_infrastructure.trading import (
    build_runtime_config,
    setup_console_encoding,
    setup_logger,
)
from j3_infrastructure.trading.trading_engine import TradingEngine


def main() -> int:
    setup_console_encoding()
    logger = setup_logger(config_module.LOG_DIR)
    config = build_runtime_config(config_module, config_module)
    engine = TradingEngine(config)
    engine.restore_trading_state()

    logger.info("=" * 70)
    logger.info(" 리밸런싱 미리보기 (주문 실행 없음)")
    logger.info("=" * 70)

    # 1) 시장 데이터 수집
    market_data = engine.collect_data(config.tickers_block)
    if not market_data:
        logger.warning("시장 데이터를 수집하지 못했습니다.")
        return 1

    # 2) 리밸런싱 신호 생성 (실행 없음)
    signals = engine.generate_rebalance_signals(market_data, use_shadow=(config.EXECUTION_MODE != 'live'))
    if engine.rebalance.failed_markets:
        logger.error("리밸런싱 계산 실패 시장: %s", ", ".join(engine.rebalance.failed_markets))
        return 1

    # 3) 결과 출력
    if not signals:
        logger.info("현재 실행할 리밸런싱 주문이 없습니다.")
        return 0

    logger.info(f"\n총 {len(signals)}개 주문 계획:\n")
    header = f"{'시장':<8} {'종목':<10} {'방향':<6} {'수량':>14} {'괴리(%)':>10}  사유"
    logger.info(header)
    logger.info("-" * len(header))
    for s in signals:
        action = s["action"]
        qty = s["quantity"]
        drift = s.get("drift_pct", 0.0)
        reason = s.get("reason", "")
        logger.info(
            f"{s['market']:<8} {s['ticker']:<10} {action:<6} {qty:>14.6f} {drift:>+10.2f}  {reason}"
        )

    logger.info("\n✅ 미리보기 완료. 실제 실행은 step12_run_trading(once).py 를 사용하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

