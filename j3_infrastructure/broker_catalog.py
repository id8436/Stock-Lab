"""Shared broker instantiation helpers.

J5 profiles may select a private account by account_id; the broker is derived
from that account's broker_type. Legacy/J3 configurations may still pass an
explicit broker factory.
"""
from __future__ import annotations

from typing import Any, Optional


BrokerType = Any


def _build_instance(target: Any, **kwargs) -> Optional[Any]:
    """Instantiate a configured class/factory, or return the object as-is."""
    if target is None:
        return None
    if isinstance(target, type):
        return target(**kwargs)
    if callable(target):
        return target(**kwargs)
    return target


def create_account_runtime(account_id: str) -> Optional[BrokerType]:
    """Instantiate the broker selected by an account's private configuration."""
    from j0_config.infrastructure.runtime_config import get_account_config

    account = get_account_config(account_id)
    broker_type = account.get("broker_type")
    if broker_type == "kis_domestic":
        from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker

        broker_class = KISBroker
    elif broker_type == "kis_overseas":
        from j1_data_pipeline.phase01_trading_engine.KIS.overseas_client import KISOverseasBroker

        broker_class = KISOverseasBroker
    elif broker_type == "bithumb":
        from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker

        broker_class = BithumbBroker
    else:
        raise ValueError(f"Unsupported broker_type for account {account_id!r}: {broker_type!r}")
    return _build_instance(broker_class, account_id=account_id)


def create_market_runtime(market_profile: dict) -> Optional[BrokerType]:
    """Instantiate the selected account broker, retaining legacy explicit factories."""
    account_id = market_profile.get("account_id")
    if not market_profile.get("broker") and isinstance(account_id, str) and account_id:
        return create_account_runtime(account_id)
    return _build_instance(
        market_profile.get("broker"),
        **({"account_id": account_id} if account_id else {}),
    )


def create_account_broker(account: dict) -> Optional[BrokerType]:
    """Instantiate broker from an explicit j3 account config."""
    account_id = account.get("account_id")
    return _build_instance(
        account.get("broker"),
        **({"account_id": account_id} if account_id else {}),
    )


