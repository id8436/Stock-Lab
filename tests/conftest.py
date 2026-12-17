"""
pytest 공용 fixture

모든 테스트에서 재사용되는 mock OHLCV 데이터, 더미 전략, 더미 브로커 등을 제공합니다.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import pytest

from j2_strategies.decision.base import StrategyBase, Signal, create_hold_signal


# ======================================================================
# 더미 전략 헬퍼
# ======================================================================

class _DummyStrategy(StrategyBase):
    """항상 BUY 시그널을 내는 전략 (테스트용)."""

    def __init__(self, signal: Optional[Signal] = None, **params):
        super().__init__(**params)
        self._signal = signal

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        return self._signal if self._signal is not None else create_hold_signal(reason="dummy")


# ======================================================================
# 더미 브로커
# ======================================================================

class _DummyBroker:
    """테스트용 TestBroker 모의 객체."""
    payment_currency = 'KRW'

    def __init__(self, cash: float = 1_000_000.0):
        self._cash = cash
        self._holdings: Dict[str, float] = {}
        self._buy_calls: List[Dict[str, Any]] = []
        self._sell_calls: List[Dict[str, Any]] = []

    def reset(self):
        self._cash = 1_000_000.0
        self._holdings = {}
        self._buy_calls = []
        self._sell_calls = []

    def get_cash(self) -> float:
        return self._cash

    def market_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        cost = qty * price
        fee = cost * 0.001
        if cost + fee > self._cash:
            return {"success": False, "error": "insufficient funds"}
        self._cash -= (cost + fee)
        self._holdings[ticker] = self._holdings.get(ticker, 0) + qty
        self._buy_calls.append({"ticker": ticker, "qty": qty, "price": price})
        return {"success": True, "order_id": "test_buy", "ticker": ticker,
                "qty": qty, "type": "market", "cost": cost, "fee": fee}

    def market_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        if ticker not in self._holdings or self._holdings[ticker] < qty:
            return {"success": False, "error": "insufficient shares"}
        revenue = qty * price
        fee = revenue * 0.001
        self._cash += (revenue - fee)
        self._holdings[ticker] -= qty
        if self._holdings[ticker] <= 0:
            del self._holdings[ticker]
        self._sell_calls.append({"ticker": ticker, "qty": qty, "price": price})
        return {"success": True, "order_id": "test_sell", "ticker": ticker,
                "qty": qty, "type": "market", "revenue": revenue, "fee": fee}


# ======================================================================
# OHLCV 데이터 fixture
# ======================================================================

@pytest.fixture
def ohlcv_1m_100() -> pd.DataFrame:
    """100개의 분봉 OHLCV 데이터."""
    idx = pd.date_range('2024-01-01', periods=100, freq='1min', name='Time')
    return pd.DataFrame({
        'Open': [100 + i * 0.1 for i in range(100)],
        'High': [102 + i * 0.1 for i in range(100)],
        'Low': [98 + i * 0.1 for i in range(100)],
        'Close': [101 + i * 0.1 for i in range(100)],
        'Volume': [1000 + i * 10 for i in range(100)],
    }, index=idx)


@pytest.fixture
def ohlcv_flat_50() -> pd.DataFrame:
    """50개 평탄한 OHLCV (변동 없는 가격)."""
    idx = pd.date_range('2024-01-01', periods=50, freq='1min', name='Time')
    return pd.DataFrame({
        'Open': [100.0] * 50,
        'High': [101.0] * 50,
        'Low': [99.0] * 50,
        'Close': [100.0] * 50,
        'Volume': [1000.0] * 50,
    }, index=idx)


@pytest.fixture
def ohlcv_up_trend_50() -> pd.DataFrame:
    """50개 상승 추세 OHLCV."""
    idx = pd.date_range('2024-01-01', periods=50, freq='1min', name='Time')
    return pd.DataFrame({
        'Open': [100 + i for i in range(50)],
        'High': [102 + i for i in range(50)],
        'Low': [98 + i for i in range(50)],
        'Close': [101 + i for i in range(50)],
        'Volume': [1000 + i * 10 for i in range(50)],
    }, index=idx)


# ======================================================================
# 전략/브로커 fixture
# ======================================================================

@pytest.fixture
def dummy_strategy_hold():
    """항상 HOLD를 반환하는 더미 전략."""
    return _DummyStrategy(signal=create_hold_signal(reason="test hold"))


@pytest.fixture
def dummy_broker() -> _DummyBroker:
    """더미 브로커."""
    return _DummyBroker(cash=1_000_000.0)


@pytest.fixture
def dummy_broker_factory():
    """더미 브로커 팩토리."""
    def _factory():
        return {"acc1": _DummyBroker(cash=1_000_000.0)}
    return _factory


@pytest.fixture
def sample_accounts() -> Dict[str, Dict[str, Any]]:
    """표준 샘플 계좌 설정."""
    return {
        "acc1": {
            "market": "KIS",
            "broker": "KISBroker",
            "budget": 1_000_000,
            "payment_currency": "KRW",
            "buy_watch_tickers": ["005930"],
            "max_holdings": 5,
        },
    }


@pytest.fixture
def sample_accounts_two_tickers() -> Dict[str, Dict[str, Any]]:
    """2개 티커를 가진 샘플 계좌."""
    return {
        "acc1": {
            "market": "KIS",
            "broker": "KISBroker",
            "budget": 2_000_000,
            "payment_currency": "KRW",
            "buy_watch_tickers": ["005930", "000660"],
            "max_holdings": 5,
        },
    }