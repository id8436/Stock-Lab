"""Utilities for j3 backtest/tuning step01 config modules."""
from __future__ import annotations

from typing import Callable, Dict

from j0_config import step02_fill_account_info
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j3_infrastructure.broker_catalog import create_account_broker


def resolve_account_broker(accounts: dict, acc_name: str, broker_cache: dict):
    """Return cached real broker instance for an account."""
    if acc_name not in broker_cache:
        acc = accounts[acc_name]
        broker_cache[acc_name] = create_account_broker(acc)
    return broker_cache[acc_name]


def build_test_brokers(accounts: dict, broker_match_fn: Callable, test_broker_cls) -> Dict[str, object]:
    """Build independent offline TestBrokers; never instantiate authenticated clients."""
    test_brokers = {}
    for acc_name, acc in accounts.items():
        broker_class = acc.get("broker")
        if not isinstance(broker_class, type) or not issubclass(broker_class, BrokerBase):
            raise TypeError(f"{acc_name}: a BrokerBase subclass is required for offline backtesting")

        account_id = acc.get("account_id")
        account_fees = getattr(step02_fill_account_info, "accounts").get(account_id, {}).get("fees", {})
        account_fees = {**account_fees, **acc.get("fees", {})}
        source = object.__new__(broker_class)
        BrokerBase.__init__(
            source,
            commission_rate=float(account_fees.get("commission_rate", 0.0025)),
            flat_fee=float(account_fees.get("flat_fee", 0.0)),
            minimum_fee=float(account_fees.get("minimum_fee", 0.0)),
            minimum_order=float(account_fees.get("minimum_order", 0.0)),
            price_unit_rules=getattr(broker_class, "_DEFAULT_PRICE_UNIT_RULES", None),
            coin_unit_rules=getattr(broker_class, "_DEFAULT_COIN_UNIT_RULES", None),
        )
        test_brokers[acc_name] = test_broker_cls(
            source_broker=source,
            budget=acc["budget"],
            payment_currency=acc.get("payment_currency", "KRW"),
        )
    return test_brokers

