"""
순차 백테스트 엔진 단위 테스트

테스트 대상: sequential_backtest.run_backtest() + 내부 헬퍼 함수
"""
from __future__ import annotations

import pytest
import pandas as pd

from j3_do_strategies.infrastructure import (
    run_backtest, _scalar, _resolve_window_size, _ensure_test_brokers,
    _build_routing_tables, _make_last_close_fn,
)
from j3_do_strategies.infrastructure import (
    expected_top_keys,
)
from j2_strategy.decision.base import (
    StrategyBase, create_buy_signal, create_hold_signal,
    Signal, SignalType,
)


# ======================================================================
# 헬퍼 전략
# ======================================================================

class AlwaysBuyStrategy(StrategyBase):
    """항상 BUY 시그널을 생성하는 전략."""

    def __init__(self, confidence: float = 0.8, **kwargs):
        super().__init__(**kwargs)
        self._confidence = confidence

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        return create_buy_signal(confidence=self._confidence, reason="always buy in test")

    def calculate_position(self, sig, cash, price):
        from j2_strategy.position_sizing_strategy import PositionSize
        ratio = 0.1  # 항상 10%
        amount = cash * ratio
        qty = amount / price if price > 0 else 0
        return PositionSize(amount=amount, ratio=ratio, quantity=qty)

    def get_required_data_length(self) -> int:
        return 1


class AlwaysHoldStrategy(StrategyBase):
    """항상 HOLD 시그널을 생성하는 전략."""

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        return create_hold_signal(reason="always hold in test")

    def calculate_position(self, sig, cash, price):
        from j2_strategy.position_sizing_strategy import PositionSize
        return PositionSize(amount=0, ratio=0, quantity=0)

    def get_required_data_length(self) -> int:
        return 1


# ======================================================================
# 헬퍼 함수
# ======================================================================

class TestScalar:

    def test_float_passthrough(self):
        assert _scalar(42.0) == 42.0

    def test_int_passthrough(self):
        assert _scalar(42) == 42


class TestResolveWindowSize:

    def test_explicit_value(self):
        """명시적 window_size가 우선."""
        class FakeStrategy:
            def get_required_data_length(self):
                return 100
        result = _resolve_window_size(FakeStrategy(), explicit_window_size=50)
        assert result == 50

    def test_from_strategy(self):
        """window_size=None이면 전략의 get_required_data_length() 사용."""
        class FakeStrategy:
            def get_required_data_length(self):
                return 30
        result = _resolve_window_size(FakeStrategy(), explicit_window_size=None)
        assert result == 30

    def test_default_to_one(self):
        """메서드가 없으면 기본값 1."""
        class FakeStrategy:
            pass
        result = _resolve_window_size(FakeStrategy(), explicit_window_size=None)
        assert result == 1


class TestEnsureTestBrokers:
    """_ensure_test_brokers 테스트."""

    def test_none_with_factory(self, dummy_broker_factory):
        """test_brokers=None, factory 제공 시 factory 호출."""
        brokers = _ensure_test_brokers(None, dummy_broker_factory)
        assert 'acc1' in brokers

    def test_none_without_factory_raises(self):
        """test_brokers=None, factory=None -> ValueError."""
        with pytest.raises(ValueError, match="test_brokers 또는 test_broker_factory"):
            _ensure_test_brokers(None, None)

    def test_existing_brokers_reset(self, dummy_broker):
        """기존 brokers가 있으면 reset 호출."""
        brokers = {'acc1': dummy_broker}
        result = _ensure_test_brokers(brokers, None)
        assert result is brokers
        # reset 후 현금 초기값 확인 (DummyBroker.reset은 1_000_000)
        assert result['acc1'].get_cash() == 1_000_000


class TestBuildRoutingTables:

    def test_buy_tickers(self, sample_accounts):
        buy_map, sell_map = _build_routing_tables(sample_accounts)
        assert ('KIS', '005930') in buy_map
        assert buy_map[('KIS', '005930')] == 'acc1'

    def test_sell_tickers_falls_back_to_buy(self, sample_accounts):
        """sell_watch_tickers가 없으면 buy_watch_tickers 사용."""
        buy_map, sell_map = _build_routing_tables(sample_accounts)
        assert ('KIS', '005930') in sell_map

    def test_multiple_tickers(self, sample_accounts_two_tickers):
        buy_map, sell_map = _build_routing_tables(sample_accounts_two_tickers)
        assert ('KIS', '005930') in buy_map
        assert ('KIS', '000660') in buy_map


class TestMakeLastCloseFn:

    def test_returns_close(self, ohlcv_flat_50):
        all_data = {('KIS', '005930'): ohlcv_flat_50}
        fn = _make_last_close_fn(all_data)
        assert fn('KIS', '005930') == 100.0

    def test_missing_ticker_returns_zero(self):
        fn = _make_last_close_fn({})
        assert fn('KIS', 'NONEXIST') == 0.0


# ======================================================================
# run_backtest E2E
# ======================================================================

class TestRunBacktest:

    def test_empty_data_returns_empty_result(self, sample_accounts):
        """all_data가 비어 있으면 build_empty_result 반환."""
        result = run_backtest(
            all_data={},
            strategy_params={},
            strategy_factory=AlwaysBuyStrategy,
            accounts=sample_accounts,
            test_broker_factory=lambda: {'acc1': None},
            verbose=False,
            window_size=10,
        )
        assert result['total_init'] == 1_000_000
        assert result['total_return'] == 0.0
        assert result['window_size'] == 10

    def test_schema_keys_present(self, sample_accounts, ohlcv_flat_50):
        """결과가 모든 표준 스키마 키를 포함."""
        all_data = {('KIS', '005930'): ohlcv_flat_50}
        test_brokers = None

        def factory():
            from tests.conftest import _DummyBroker
            return {'acc1': _DummyBroker(cash=1_000_000)}

        result = run_backtest(
            all_data=all_data,
            strategy_params={},
            strategy_factory=AlwaysBuyStrategy,
            accounts=sample_accounts,
            test_broker_factory=factory,
            verbose=False,
        )
        expected = expected_top_keys()
        actual = set(result.keys())
        missing = expected - actual
        assert not missing, f"누락 키: {missing}"

    def test_buy_signal_generates_trade(self, sample_accounts):
        """BUY 전략으로 실제 매수 발생."""
        idx = pd.date_range('2024-01-01', periods=10, freq='1min', name='Time')
        df = pd.DataFrame({
            'Open': [100.0] * 10, 'High': [101.0] * 10,
            'Low': [99.0] * 10, 'Close': [100.0] * 10,
            'Volume': [1000.0] * 10,
        }, index=idx)
        all_data = {('KIS', '005930'): df}

        from tests.conftest import _DummyBroker
        broker = _DummyBroker(cash=1_000_000)

        result = run_backtest(
            all_data=all_data,
            strategy_params={},
            strategy_factory=AlwaysBuyStrategy,
            accounts=sample_accounts,
            test_brokers={'acc1': broker},
            verbose=False,
        )
        # AlwaysBuyStrategy가 BUY를 내고 10% 비율로 매수
        assert len(result['trades']) > 0
        assert any(t['action'] == 'BUY' for t in result['trades'])
        assert result['total_init'] == 1_000_000

    def test_hold_signal_no_trade(self, sample_accounts, ohlcv_flat_50):
        """HOLD 전략으로 거래 없음."""
        all_data = {('KIS', '005930'): ohlcv_flat_50}

        from tests.conftest import _DummyBroker
        broker = _DummyBroker(cash=1_000_000)

        result = run_backtest(
            all_data=all_data,
            strategy_params={},
            strategy_factory=AlwaysHoldStrategy,
            accounts=sample_accounts,
            test_brokers={'acc1': broker},
            verbose=False,
        )
        assert len(result['trades']) == 0

    def test_stop_loss_triggers_sell(self, sample_accounts):
        """가격 하락 시 손절매가 트리거되어야 함."""
        # 상승 후 급락하는 데이터
        idx = pd.date_range('2024-01-01', periods=20, freq='1min', name='Time')
        prices = [100.0] * 3 + [101.0] * 3 + [102.0] * 3 + [98.0] * 3 + [95.0] * 3 + [90.0] * 5
        df = pd.DataFrame({
            'Open': prices, 'High': [p + 1 for p in prices],
            'Low': [p - 1 for p in prices], 'Close': prices,
            'Volume': [1000.0] * 20,
        }, index=idx)
        all_data = {('KIS', '005930'): df}

        from tests.conftest import _DummyBroker
        broker = _DummyBroker(cash=1_000_000)

        result = run_backtest(
            all_data=all_data,
            strategy_params={},
            strategy_factory=AlwaysBuyStrategy,
            accounts=sample_accounts,
            test_brokers={'acc1': broker},
            verbose=False,
            take_profit=5.0,
            stop_loss=-3.0,
        )
        sells = [t for t in result['trades'] if t['action'] == 'SELL']
        assert len(sells) > 0  # 손절매 발생

    def test_portfolio_history_recorded(self, sample_accounts, ohlcv_flat_50):
        """portfolio_history가 각 타임스탬프마다 기록되어야 함."""
        all_data = {('KIS', '005930'): ohlcv_flat_50}

        from tests.conftest import _DummyBroker
        broker = _DummyBroker(cash=1_000_000)

        result = run_backtest(
            all_data=all_data,
            strategy_params={},
            strategy_factory=AlwaysHoldStrategy,
            accounts=sample_accounts,
            test_brokers={'acc1': broker},
            verbose=False,
        )
        assert len(result['portfolio_history']) == len(ohlcv_flat_50)