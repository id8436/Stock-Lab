"""Step01 adapter for local fixed-ratio backtest settings."""
from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from j4_do_strategies.rebalancing_fixed.config_runtime import (
    build_backtest_accounts,
    load_personal_settings,
)
from j3_infrastructure import TestBroker, build_test_brokers, resolve_account_broker

_settings = load_personal_settings()
start_time = _settings.START_TIME
end_time = _settings.END_TIME
collect_timeframe = _settings.COLLECT_TIMEFRAME
accounts = build_backtest_accounts(_settings)

_broker_cache = {}


def broker_match(account_name: str):
    return resolve_account_broker(accounts, account_name, _broker_cache)


def get_test_brokers():
    return build_test_brokers(accounts, broker_match, TestBroker)

