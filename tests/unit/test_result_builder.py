"""
백테스트 결과 빌더 단위 테스트

테스트 대상: build_empty_result, build_per_account, build_final_result, calc_return_pct, BacktestResult dataclass
"""
from __future__ import annotations

import pytest

from j3_do_strategies.infrastructure import (
    build_empty_result, build_per_account, build_final_result,
    calc_return_pct, )
from j3_do_strategies.infrastructure import (
    BacktestResult, PerAccountResult, expected_top_keys, expected_by_currency_keys, expected_per_account_keys,
)


# ======================================================================
# calc_return_pct
# ======================================================================

class TestCalcReturnPct:

    def test_positive_return(self):
        assert calc_return_pct(1000, 1200) == 20.0  # 20% 수익

    def test_negative_return(self):
        assert calc_return_pct(1000, 800) == -20.0  # 20% 손실

    def test_zero_return(self):
        assert calc_return_pct(1000, 1000) == 0.0

    def test_init_zero(self):
        """초기값이 0이면 0 반환 (ZeroDivision 방지)."""
        assert calc_return_pct(0, 1000) == 0.0


# ======================================================================
# build_empty_result
# ======================================================================

class TestBuildEmptyResult:

    def test_empty_accounts(self):
        """계좌가 없으면 total_init=0."""
        res = build_empty_result(accounts={}, test_brokers={}, window_size=10)
        assert res['total_init'] == 0.0
        assert res['total_final'] == 0.0
        assert res['total_return'] == 0.0
        assert res['win_rate'] == 0.0
        assert res['window_size'] == 10

    def test_single_account(self, sample_accounts, dummy_broker):
        """단일 계좌로 정상 결과 생성."""
        brokers = {'acc1': dummy_broker}
        res = build_empty_result(accounts=sample_accounts, test_brokers=brokers, window_size=20)
        assert res['total_init'] == 1_000_000
        assert res['total_final'] == 1_000_000  # 거래 없음 → 초기 자본 유지
        assert res['total_return'] == 0.0
        assert res['window_size'] == 20
        assert res['open_positions'] == 0

    def test_schema_keys_present(self, sample_accounts, dummy_broker):
        """결과 dict에 모든 필수 키가 있어야 함."""
        brokers = {'acc1': dummy_broker}
        res = build_empty_result(accounts=sample_accounts, test_brokers=brokers, window_size=0)
        expected = expected_top_keys()
        actual = set(res.keys())
        missing = expected - actual
        assert not missing, f"누락 키: {missing}"

    def test_by_currency_schema(self, sample_accounts, dummy_broker):
        """by_currency 서브 dict에 모든 필수 키가 있어야 함."""
        brokers = {'acc1': dummy_broker}
        res = build_empty_result(accounts=sample_accounts, test_brokers=brokers, window_size=0)
        expected = expected_by_currency_keys()
        actual = set(res['by_currency'].keys())
        missing = expected - actual
        assert not missing, f"by_currency 누락 키: {missing}"


# ======================================================================
# build_per_account
# ======================================================================

class TestBuildPerAccount:

    def test_no_trades(self, sample_accounts, dummy_broker):
        """거래 없이 기본 정보 생성."""
        brokers = {'acc1': dummy_broker}
        result = build_per_account(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=[],
            last_close_fn=lambda m, t: 0.0,
        )
        assert 'acc1' in result
        acc = result['acc1']
        assert acc['initial'] == 1_000_000
        assert acc['final_cash'] == 1_000_000
        assert acc['trades'] == 0
        assert acc['win_rate'] == 0.0
        assert acc['open_positions'] == 0

    def test_with_trades(self, sample_accounts, dummy_broker):
        """매도 거래가 있을 때 win_rate, avg_profit 계산."""
        brokers = {'acc1': dummy_broker}
        trades = [
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': 5.0, 'fee': 100},
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': -2.0, 'fee': 100},
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': 3.0, 'fee': 100},
        ]
        result = build_per_account(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=trades,
            last_close_fn=lambda m, t: 0.0,
        )
        acc = result['acc1']
        assert acc['trades'] == 3
        assert acc['win_rate'] == pytest.approx(2 / 3 * 100)  # 2승 1패
        assert acc['avg_profit'] == pytest.approx((5.0 - 2.0 + 3.0) / 3)

    def test_all_losses(self, sample_accounts, dummy_broker):
        """모든 거래가 손실이면 win_rate=0."""
        brokers = {'acc1': dummy_broker}
        trades = [
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': -1.0, 'fee': 100},
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': -5.0, 'fee': 100},
        ]
        result = build_per_account(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=trades,
            last_close_fn=lambda m, t: 0.0,
        )
        assert result['acc1']['win_rate'] == 0.0

    def test_per_account_keys(self, sample_accounts, dummy_broker):
        """per_account dict가 모든 필요한 키를 포함."""
        brokers = {'acc1': dummy_broker}
        result = build_per_account(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=[],
            last_close_fn=lambda m, t: 0.0,
        )
        expected = expected_per_account_keys()
        actual = set(result['acc1'].keys())
        missing = expected - actual
        assert not missing, f"per_account 누락 키: {missing}"


# ======================================================================
# build_final_result
# ======================================================================

class TestBuildFinalResult:

    def test_no_trades(self, sample_accounts, dummy_broker):
        """거래 없이 기본 정보 생성."""
        brokers = {'acc1': dummy_broker}
        result = build_final_result(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=[],
            portfolio_history=[],
            last_close_fn=lambda m, t: 0.0,
            window_size=10,
        )
        assert result['total_init'] == 1_000_000
        assert result['total_final'] == 1_000_000
        assert result['total_return'] == 0.0
        assert result['win_rate'] == 0.0

    def test_with_profitable_trades(self, sample_accounts, dummy_broker):
        """수익 거래로 total_return 계산."""
        brokers = {'acc1': dummy_broker}
        trades = [
            {'account': 'acc1', 'action': 'SELL', 'profit_rate': 10.0, 'fee': 100},
        ]
        result = build_final_result(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=trades,
            portfolio_history=[],
            last_close_fn=lambda m, t: 0.0,
            window_size=5,
        )
        assert result['total_fees'] == 100
        assert result['win_rate'] == 100.0  # 1승 0패
        assert result['window_size'] == 5
        assert result['mixed_currency'] is False

    def test_top_schema_preserved(self, sample_accounts, dummy_broker):
        """build_final_result가 전체 스키마를 유지."""
        brokers = {'acc1': dummy_broker}
        result = build_final_result(
            accounts=sample_accounts,
            test_brokers=brokers,
            holdings={},
            trades=[],
            portfolio_history=[],
            last_close_fn=lambda m, t: 0.0,
            window_size=0,
        )
        expected = expected_top_keys()
        actual = set(result.keys())
        missing = expected - actual
        assert not missing, f"누락 키: {missing}"


# ======================================================================
# BacktestResult dataclass
# ======================================================================

class TestBacktestResultDataclass:

    def test_from_dict(self, sample_accounts, dummy_broker):
        """dict에서 BacktestResult dataclass 로드."""
        brokers = {'acc1': dummy_broker}
        d = build_empty_result(accounts=sample_accounts, test_brokers=brokers, window_size=15)
        bt = BacktestResult.from_dict(d)
        assert bt.total_init == 1_000_000
        assert bt.window_size == 15
        assert bt.mixed_currency is False

    def test_as_dict_roundtrip(self, sample_accounts, dummy_broker):
        """BacktestResult → as_dict() → BacktestResult.from_dict() 일치."""
        brokers = {'acc1': dummy_broker}
        d = build_empty_result(accounts=sample_accounts, test_brokers=brokers, window_size=10)
        bt = BacktestResult.from_dict(d)
        round_trip = bt.as_dict()
        assert round_trip['total_init'] == d['total_init']
        assert round_trip['window_size'] == d['window_size']
        assert round_trip['win_rate'] == d['win_rate']

    def test_dataclass_key_drift_detection(self):
        """BacktestResult dataclass 키와 smoke 테스트가 하드코딩한 키가 일치."""
        bt_keys = expected_top_keys()
        assert 'total_init' in bt_keys
        assert 'per_account' in bt_keys
        assert 'by_currency' in bt_keys
        assert 'window_size' in bt_keys

    def test_per_account_result_as_dict(self):
        """PerAccountResult as_dict()가 'return' 키를 올바르게 복원."""
        par = PerAccountResult(
            market='KIS', payment_currency='KRW',
            initial=1000, final_cash=1100, unrealized=0, final=1100,
            return_=10.0, trades=1, win_rate=100.0, avg_profit=10.0,
            total_fees=10, open_positions=0,
        )
        d = par.as_dict()
        assert d['return'] == 10.0
        assert 'return_' not in d