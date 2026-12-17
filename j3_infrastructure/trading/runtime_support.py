"""j5 실행 스크립트용 공통 런타임 유틸."""

import logging
import os
import sys
import time
from contextlib import nullcontext
from datetime import datetime
from types import SimpleNamespace


BASE_CONFIG_KEYS = [
    'EXECUTION_MODE',
    'ENABLE_STRATEGY_TRADING',
    'ENABLE_REBALANCING',
    'MAX_CYCLES',
    'tickers_block',
    'MARKET_PROFILES',
    'INTERVAL',
    'CANDLES_COUNT',
    'PAYMENT_CURRENCY',
    'MARKET_PAYMENT_CURRENCY',
    'broker_match',
    'MIN_ORDER_AMOUNT',
    'MAX_ORDER_AMOUNT',
    'MAX_HOLDINGS',
    'AUTO_LIMIT_SELL',
    'CHECK_INTERVAL',
    'VERBOSE',
    'LOG_TO_FILE',
    'LOG_DIR',
    'TRADING_STATE_DIR',
    'MAX_TRADES_PER_DAY',
    'MAX_DAILY_LOSS',
    'EMERGENCY_STOP_LOSS_RATE',
    'ENABLE_SHADOW_TEST_ENGINE',
    'SHADOW_INIT_FROM_REAL_ASSETS',
    'SHADOW_TEST_SLIPPAGE_RATE',
]

STRATEGY_CONFIG_KEYS = [
    'ACTIVE_STRATEGY',
    'STRATEGY_CLASS',
    'STRATEGY_PARAMS',
    'POSITION_SIZER_PARAMS',
    'POSITION_SIZER',
]

REQUIRED_CONFIG_KEYS = [
    'EXECUTION_MODE',
    'tickers_block',
    'broker_match',
    'INTERVAL',
    'CANDLES_COUNT',
    'STRATEGY_CLASS',
    'STRATEGY_PARAMS',
    'CHECK_INTERVAL',
    'MAX_TRADES_PER_DAY',
    'MAX_DAILY_LOSS',
]


def setup_console_encoding():
    """Windows 콘솔에서 UTF-8 출력 깨짐을 방지한다."""
    if os.name == 'nt':
        os.system('chcp 65001 > nul 2>&1')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')


def setup_logger(log_dir):
    """콘솔/파일 로깅을 초기화한다."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(log_dir / f"trading_{datetime.now():%Y%m%d}.log", encoding='utf-8'),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger(__name__)


def build_runtime_config(base_config_module, strategy_params_module):
    """step01(공통 설정) + step03(전략 설정)을 단일 config 객체로 합친다."""
    merged = {
        key: getattr(base_config_module, key)
        for key in BASE_CONFIG_KEYS
        if hasattr(base_config_module, key)
    }
    merged.update({
        key: getattr(strategy_params_module, key)
        for key in STRATEGY_CONFIG_KEYS
        if hasattr(strategy_params_module, key)
    })

    required = list(REQUIRED_CONFIG_KEYS)
    if not merged.get('ENABLE_STRATEGY_TRADING', True):
        required = [k for k in required if k not in ('STRATEGY_CLASS', 'STRATEGY_PARAMS')]
    missing = [k for k in required if k not in merged]
    if missing:
        raise ValueError(f"런타임 설정 누락: {missing}")

    return SimpleNamespace(**merged)


def print_trading_info(logger, config):
    """거래 정보 출력"""
    logger.info('=' * 80)
    logger.info(' 실거래 시스템 시작')
    logger.info('=' * 80)
    logger.info(f"⏰ 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f" 모드: {config.EXECUTION_MODE.upper()}")
    max_cycles = getattr(config, 'MAX_CYCLES', 1)
    cycle_str = '무한 반복' if not max_cycles else f'{max_cycles}회'
    logger.info(f" 실행 횟수: {cycle_str}")

    if config.EXECUTION_MODE == 'paper':
        logger.info('   ⚠️  모의거래 모드입니다. 실제 거래가 발생하지 않습니다.')
    else:
        logger.info('   ⚠️  실거래 모드입니다! 실제 거래가 발생합니다!')

    logger.info(f" 시장: {', '.join(config.tickers_block.keys())}")
    logger.info(f" Shadow Test 엔진: {'ON' if getattr(config, 'ENABLE_SHADOW_TEST_ENGINE', False) else 'OFF'}")
    logger.info(f" Shadow 자산 동기화: {'ON' if getattr(config, 'SHADOW_INIT_FROM_REAL_ASSETS', True) else 'OFF'}")
    logger.info(f" 전략 거래: {'ON' if getattr(config, 'ENABLE_STRATEGY_TRADING', True) else 'OFF'}")
    logger.info(f" 리밸런싱: {'ON' if getattr(config, 'ENABLE_REBALANCING', False) else 'OFF'}")
    logger.info(f" 전략: {getattr(config, 'ACTIVE_STRATEGY', 'N/A')}")
    logger.info(f"⚙️  파라미터: {getattr(config, 'STRATEGY_PARAMS', {})}")
    logger.info(f" 주문 상한: {config.MAX_ORDER_AMOUNT:,} KRW")
    logger.info(f"⏱️  체크 주기: {config.CHECK_INTERVAL}초")
    logger.info('=' * 80)


def run_single_cycle(engine, logger, config):
    """1회 거래 사이클 실행. 성공 시 True, 실패 시 False."""
    state = getattr(engine, 'trading_state', None)
    try:
        with state.lock() if state is not None else nullcontext():
            if state is not None:
                engine.restore_trading_state()
                if state.pending_orders:
                    logger.error('이전 실주문 상태 확인 필요. 브로커 주문 내역과 상태 파일을 확인하세요.')
                    return False
            return _run_cycle(engine, logger, config, state)
    except Exception as e:
        logger.error(f'❌ 에러 발생: {e}', exc_info=True)
        return False


def _run_cycle(engine, logger, config, state):
    logger.info(f"⏰ {datetime.now().strftime('%H:%M:%S')} - 거래 체크 중...")
    market_data = engine.collect_data(config.tickers_block)
    if not market_data:
        logger.error('시장 데이터를 수집하지 못했습니다.')
        return False
    strategy_signals = []
    if getattr(config, 'ENABLE_STRATEGY_TRADING', True):
        strategy_signals = engine.filter_signals(engine.generate_signals(market_data))
    rebalance_signals = engine.generate_rebalance_signals(
        market_data,
        use_shadow=(config.EXECUTION_MODE != 'live'),
    )
    if engine.rebalance.failed_markets:
        logger.error('리밸런싱 계산 실패 시장: %s', ', '.join(engine.rebalance.failed_markets))
        return False
    # 전략 주문과 리밸런싱 주문은 동일한 OrderRouter/안전장치/로그 경로로 실행한다.
    rebalance_keys = {
        (signal.get('market'), signal.get('ticker'))
        for signal in rebalance_signals
    }
    strategy_signals = [
        signal for signal in strategy_signals
        if (signal.get('market'), signal.get('ticker')) not in rebalance_keys
    ]
    signals = sorted(
        strategy_signals + rebalance_signals,
        key=lambda signal: 0 if signal.get('action') == 'SELL' else 1,
    )
    is_live = config.EXECUTION_MODE == 'live'
    results = engine.execute_orders(signals, dry_run=not is_live)
    engine.rebalance.mark_executed(results)
    failures = len(signals) - sum(bool(result.get('success')) for result in results)
    if failures:
        logger.error('주문 실패 또는 미실행: %s/%s', failures, len(signals))
        return False
    if state is not None and state.pending_orders:
        state.finish_orders()
    logger.info('사이클 완료' if signals else '실행할 주문 없음')
    return True


def run_loop(engine, logger, config, max_consecutive_errors=5):
    """반복 실행 루프."""
    max_cycles = getattr(config, 'MAX_CYCLES', 1)
    infinite = not max_cycles
    error_count = 0
    cycle_count = 0

    while infinite or cycle_count < max_cycles:
        success = run_single_cycle(engine, logger, config)
        cycle_count += 1
        if success:
            error_count = 0
        else:
            error_count += 1
            logger.warning(f'⚠️ 연속 에러 {error_count}/{max_consecutive_errors}')
            if error_count >= max_consecutive_errors:
                logger.critical(f' 연속 {max_consecutive_errors}회 에러 -> 긴급 정지')
                break

        if not infinite and cycle_count >= max_cycles:
            break
        time.sleep(config.CHECK_INTERVAL)

