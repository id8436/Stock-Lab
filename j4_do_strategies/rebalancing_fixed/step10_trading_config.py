"""Step10 adapter for paper/live fixed-ratio trading settings."""
from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from j0_config.infrastructure.runtime_config import get_account_config
from j3_infrastructure import create_market_runtime
from j4_do_strategies.rebalancing_fixed.config_runtime import (
    TRADING_LOGS_DIR,
    TRADING_STATE_DIR,
    build_trading_profiles,
    load_personal_settings,
    load_trading_settings,
)

_settings = load_personal_settings()
_trading_settings = load_trading_settings()
EXECUTION_MODE = str(getattr(_trading_settings, "EXECUTION_MODE", "paper")).strip().lower()
if EXECUTION_MODE not in {"paper", "live"}:
    raise ValueError("EXECUTION_MODE는 'paper' 또는 'live'여야 합니다.")

MAX_CYCLES = int(getattr(_trading_settings, "MAX_CYCLES", 5))
ENABLE_STRATEGY_TRADING = bool(getattr(_trading_settings, "ENABLE_STRATEGY_TRADING", False))
ENABLE_REBALANCING = bool(getattr(_trading_settings, "ENABLE_REBALANCING", True))
ENABLE_CRYPTO_PROFILE = bool(getattr(_trading_settings, "ENABLE_CRYPTO_PROFILE", False))
MARKET_PROFILES = build_trading_profiles(_settings, _trading_settings)
tickers_block = {market: list(profile["tickers"]) for market, profile in MARKET_PROFILES.items()}
INTERVAL = str(getattr(_trading_settings, "INTERVAL", "1m"))
CANDLES_COUNT = int(getattr(_trading_settings, "CANDLES_COUNT", 2))
PAYMENT_CURRENCY = str(getattr(_trading_settings, "PAYMENT_CURRENCY", "KRW"))
MARKET_PAYMENT_CURRENCY = {
    market: get_account_config(profile["account_id"])["payment_currency"]
    for market, profile in MARKET_PROFILES.items()
}

_broker_cache = {}


def broker_match(market: str):
    if market not in _broker_cache:
        _broker_cache[market] = create_market_runtime(MARKET_PROFILES.get(market, {}))
    return _broker_cache[market]


MIN_ORDER_AMOUNT = float(getattr(_trading_settings, "MIN_ORDER_AMOUNT", 5_000))
MAX_ORDER_AMOUNT = float(getattr(_trading_settings, "MAX_ORDER_AMOUNT", 1_000_000))
MAX_HOLDINGS = int(getattr(_trading_settings, "MAX_HOLDINGS", 20))
AUTO_LIMIT_SELL = bool(getattr(_trading_settings, "AUTO_LIMIT_SELL", False))
CHECK_INTERVAL = float(getattr(_trading_settings, "CHECK_INTERVAL", 60))
VERBOSE = bool(getattr(_trading_settings, "VERBOSE", True))
LOG_TO_FILE = bool(getattr(_trading_settings, "LOG_TO_FILE", True))
LOG_DIR = TRADING_LOGS_DIR
MAX_TRADES_PER_DAY = int(getattr(_trading_settings, "MAX_TRADES_PER_DAY", 100))
MAX_DAILY_LOSS = float(getattr(_trading_settings, "MAX_DAILY_LOSS", 100_000))
EMERGENCY_STOP_LOSS_RATE = float(getattr(_trading_settings, "EMERGENCY_STOP_LOSS_RATE", 0.10))
ENABLE_SHADOW_TEST_ENGINE = bool(getattr(_trading_settings, "ENABLE_SHADOW_TEST_ENGINE", True))
SHADOW_INIT_FROM_REAL_ASSETS = bool(getattr(_trading_settings, "SHADOW_INIT_FROM_REAL_ASSETS", False))
SHADOW_TEST_SLIPPAGE_RATE = float(getattr(_trading_settings, "SHADOW_TEST_SLIPPAGE_RATE", 0.0))
