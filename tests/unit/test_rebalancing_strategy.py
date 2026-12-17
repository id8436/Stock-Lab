from datetime import datetime, timedelta
from logging import getLogger
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from typing import cast

import pandas as pd
import pytest

from j2_strategies.rebalancing_strategy import (
    RebalanceAction,
    ThresholdRebalancingStrategy,
)
from j3_infrastructure.back_test_method import (
    run_portfolio_rebalancing_backtest,
)
from j3_infrastructure import TestBroker as BacktestBroker
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j3_infrastructure.trading.rebalance_manager import RebalanceManager
from j3_infrastructure.trading.runtime_support import run_single_cycle
from j3_infrastructure.trading.trading_engine import TradingEngine
from j3_infrastructure.trading.trading_state import TradingState
from j3_infrastructure import trading
from j3_infrastructure.trading import trading_engine
from j4_do_strategies import rebalancing_fixed


class SourceBroker:
    def get_trading_rules(self):
        return {
            "commission_rate": 0.0,
            "flat_fee": 0.0,
            "minimum_fee": 0.0,
            "price_unit_rules": [],
            "coin_unit_rules": [],
        }


@pytest.fixture
def strategy():
    return ThresholdRebalancingStrategy(
        target_weights={"AAA": 0.6, "BBB": 0.4},
        invested_ratio=0.8,
        trigger_mode="both",
        schedule_unit="day",
        schedule_interval=1,
        drift_threshold_pct=5.0,
        both_policy="any",
        min_order_amount=1.0,
    )


def test_target_weight_validation():
    with pytest.raises(ValueError):
        ThresholdRebalancingStrategy(target_weights={"AAA": 0.7})


def test_order_calculation_sells_before_buys(strategy):
    orders = strategy.calculate_orders(
        holdings={"AAA": 8.0},
        prices={"AAA": 100.0, "BBB": 100.0},
        cash=200.0,
    )
    assert [order.action for order in orders] == [RebalanceAction.SELL, RebalanceAction.BUY]
    sell, buy = orders
    assert sell.ticker == "AAA"
    assert sell.amount == pytest.approx(320.0)
    assert buy.ticker == "BBB"
    assert buy.amount == pytest.approx(320.0)
    assert sell.target_weight == pytest.approx(0.48)
    assert buy.target_weight == pytest.approx(0.32)


def test_trigger_modes_and_schedule(strategy):
    now = datetime(2026, 8, 25, 12, 0)
    balanced_holdings = {"AAA": 4.8, "BBB": 3.2}
    prices = {"AAA": 100.0, "BBB": 100.0}
    assert strategy.should_trigger(
        now=now,
        last_rebalanced_at=now - timedelta(days=1),
        holdings=balanced_holdings,
        prices=prices,
        cash=200.0,
    )

    threshold_only = ThresholdRebalancingStrategy(
        target_weights={"AAA": 1.0},
        trigger_mode="threshold",
        drift_threshold_pct=5.0,
    )
    assert not threshold_only.should_trigger(
        now=now,
        last_rebalanced_at=None,
        holdings={"AAA": 10.0},
        prices={"AAA": 100.0},
        cash=0.0,
    )
    assert threshold_only.should_trigger(
        now=now,
        last_rebalanced_at=now,
        holdings={},
        prices={"AAA": 100.0},
        cash=1_000.0,
    )


def test_month_schedule():
    strategy = ThresholdRebalancingStrategy(
        target_weights={"AAA": 1.0},
        trigger_mode="time",
        schedule_unit="month",
        schedule_interval=2,
    )
    assert not strategy.is_time_due(datetime(2026, 2, 28), datetime(2026, 1, 31))
    assert strategy.is_time_due(datetime(2026, 3, 1), datetime(2026, 1, 31))


def test_week_schedule_uses_monday_calendar_boundaries():
    weekly = ThresholdRebalancingStrategy(
        target_weights={"AAA": 1.0},
        trigger_mode="time",
        schedule_unit="week",
        schedule_interval=1,
    )
    last_monday = datetime(2026, 10, 5, 9, 0)

    assert not weekly.is_time_due(datetime(2026, 10, 11, 23, 59), last_monday)
    assert weekly.is_time_due(datetime(2026, 10, 12, 0, 0), last_monday)
    assert not weekly.is_time_due(datetime(2026, 10, 12, 12, 0), datetime(2026, 10, 12, 9, 0))

    biweekly = ThresholdRebalancingStrategy(
        target_weights={"AAA": 1.0},
        trigger_mode="time",
        schedule_unit="week",
        schedule_interval=2,
    )
    assert not biweekly.is_time_due(datetime(2026, 10, 12), last_monday)
    assert biweekly.is_time_due(datetime(2026, 10, 19), last_monday)


def test_rebalancing_backtest_initial_allocation():
    index = pd.date_range("2026-01-01", periods=3, freq="D", name="Time")
    all_data = {
        ("TEST", "AAA"): pd.DataFrame({"Close": [100.0, 100.0, 100.0]}, index=index),
        ("TEST", "BBB"): pd.DataFrame({"Close": [100.0, 100.0, 100.0]}, index=index),
    }
    accounts = {
        "account": {
            "market": "TEST",
            "payment_currency": "KRW",
            "budget": 1_000.0,
            "buy_watch_tickers": ["AAA", "BBB"],
            "sell_watch_tickers": ["AAA", "BBB"],
            "rebalance": {
                "enabled": True,
                "invested_ratio": 0.8,
                "target_weights": {"AAA": 0.6, "BBB": 0.4},
                "trigger": {
                    "mode": "time",
                    "schedule": {"unit": "month", "interval": 1},
                },
            },
        }
    }
    broker = BacktestBroker(cast(BrokerBase, cast(object, SourceBroker())), budget=1_000.0)
    result = run_portfolio_rebalancing_backtest(
        all_data=all_data,
        accounts=accounts,
        test_brokers={"account": broker},
        verbose=False,
    )
    assert len(result["trades"]) == 2
    assert broker.get_sellable_qty("AAA") == pytest.approx(4.8)
    assert broker.get_sellable_qty("BBB") == pytest.approx(3.2)
    assert broker.get_cash() == pytest.approx(200.0)
    assert result["total_final_with_unrealized"] == pytest.approx(1_000.0)


def test_weekly_backtest_skips_market_holiday_timestamp_with_stale_prices():
    account = {
        "market": "KOSPI",
        "payment_currency": "KRW",
        "budget": 1_000.0,
        "rebalance": {
            "enabled": True,
            "strategy": "fixed_ratio",
            "invested_ratio": 0.8,
            "target_weights": {"AAA": 0.5, "BBB": 0.5},
            "trigger": {
                "mode": "time",
                "schedule": {"unit": "week", "interval": 1},
            },
        },
    }
    friday = pd.Timestamp("2026-04-10")
    monday_holiday = pd.Timestamp("2026-04-13")
    tuesday = pd.Timestamp("2026-04-14")
    all_data = {
        ("KOSPI", "AAA"): pd.DataFrame({"Close": [100.0, 200.0]}, index=[friday, tuesday]),
        ("KOSPI", "BBB"): pd.DataFrame({"Close": [100.0, 100.0]}, index=[friday, tuesday]),
        ("CRYPTO", "BTC"): pd.DataFrame({"Close": [100.0]}, index=[monday_holiday]),
    }
    broker = BacktestBroker(cast(BrokerBase, cast(object, SourceBroker())), budget=1_000.0)

    result = run_portfolio_rebalancing_backtest(
        all_data=all_data,
        accounts={"account": account},
        test_brokers={"account": broker},
        verbose=False,
    )

    trade_dates = {pd.Timestamp(trade["time"]).normalize() for trade in result["trades"]}
    assert friday in trade_dates
    assert monday_holiday not in trade_dates
    assert tuesday in trade_dates


def test_rebalancing_backtest_can_carry_broker_and_strategy_state_between_windows():
    account = {
        "market": "TEST",
        "payment_currency": "KRW",
        "budget": 1_000.0,
        "buy_watch_tickers": ["AAA"],
        "sell_watch_tickers": ["AAA"],
        "rebalance": {
            "enabled": True,
            "invested_ratio": 0.8,
            "target_weights": {"AAA": 1.0},
            "trigger": {
                "mode": "time",
                "schedule": {"unit": "month", "interval": 1},
            },
        },
    }
    broker = BacktestBroker(cast(BrokerBase, cast(object, SourceBroker())), budget=1_000.0)
    first = run_portfolio_rebalancing_backtest(
        all_data={
            ("TEST", "AAA"): pd.DataFrame(
                {"Close": [100.0]},
                index=pd.DatetimeIndex(["2026-01-01"], name="Time"),
            )
        },
        accounts={"account": account},
        test_brokers={"account": broker},
        verbose=False,
    )
    first_final = first["per_account"]["account"]["final"]

    second = run_portfolio_rebalancing_backtest(
        all_data={
            ("TEST", "AAA"): pd.DataFrame(
                {"Close": [200.0]},
                index=pd.DatetimeIndex(["2026-01-02"], name="Time"),
            )
        },
        accounts={"account": account},
        test_brokers={"account": broker},
        verbose=False,
        reset_brokers=False,
        initial_state=first["_engine_state"],
        initial_values={"account": first_final},
        initial_prices={("TEST", "AAA"): 100.0},
    )

    assert second["per_account"]["account"]["initial"] == pytest.approx(first_final)
    assert second["per_account"]["account"]["final"] == pytest.approx(1_800.0)
    assert second["trades"] == []
    assert broker.get_sellable_qty("AAA") == pytest.approx(8.0)


def test_j5_manager_generates_common_order_dict():
    broker = BacktestBroker(cast(BrokerBase, cast(object, SourceBroker())), budget=1_000.0)
    config = SimpleNamespace(
        ENABLE_REBALANCING=True,
        MARKET_PROFILES={
            "TEST": {
                "payment_currency": "KRW",
                "rebalance": {
                    "enabled": True,
                    "invested_ratio": 0.8,
                    "target_weights": {"AAA": 0.6, "BBB": 0.4},
                    "trigger": {"mode": "threshold", "drift_threshold_pct": 5.0},
                },
            }
        },
        PAYMENT_CURRENCY="KRW",
    )

    class Shadow:
        @staticmethod
        def is_enabled():
            return False

    class Engine:
        def __init__(self):
            self.config = config
            self.shadow = Shadow()

        @staticmethod
        def log(*args, **kwargs):
            return None

        @staticmethod
        def _get_broker_for_market(market):
            return broker

    manager = RebalanceManager(Engine())
    index = pd.date_range("2026-01-01", periods=1, name="Time")
    market_data = {
        "AAA": {"market": "TEST", "raw": pd.DataFrame({"Close": [100.0]}, index=index)},
        "BBB": {"market": "TEST", "raw": pd.DataFrame({"Close": [100.0]}, index=index)},
    }
    signals = manager.generate_signals(market_data, now=datetime(2026, 1, 1))
    assert [signal["ticker"] for signal in signals] == ["AAA", "BBB"]
    assert all(signal["trade_type"] == "REBALANCE" for signal in signals)
    assert all(signal["action"] == "BUY" for signal in signals)


def test_j4_paper_cycle_restores_assets_and_daily_limits_after_restart(tmp_path):
    index = pd.date_range("2026-01-01", periods=2, freq="min", name="Time")

    class FakeBroker(SourceBroker):
        def get_minute_candles(self, ticker, **kwargs):
            return pd.DataFrame({
                "Open": [100.0, 100.0], "High": [100.0, 100.0],
                "Low": [100.0, 100.0], "Close": [100.0, 100.0],
                "Volume": [1.0, 1.0],
            }, index=index)

        @staticmethod
        def get_ticker_info(ticker, **kwargs):
            return {"data": {"closing_price": 100.0}}

        @staticmethod
        def get_balance():
            return pd.DataFrame()

        @staticmethod
        def get_sellable_qty(ticker):
            return 0.0

        @staticmethod
        def normalize_order(target_price, qty):
            return target_price, qty

    broker = FakeBroker()
    config = SimpleNamespace(
        EXECUTION_MODE="paper", ENABLE_STRATEGY_TRADING=False,
        ENABLE_REBALANCING=True, ENABLE_SHADOW_TEST_ENGINE=True,
        SHADOW_INIT_FROM_REAL_ASSETS=False, SHADOW_TEST_SLIPPAGE_RATE=0.0,
        tickers_block={"TEST": ["AAA", "BBB"]},
        MARKET_PROFILES={
            "TEST": {
                "account_id": "test-account", "payment_currency": "KRW", "shadow_budget": 1_000.0,
                "rebalance": {
                    "enabled": True, "invested_ratio": 0.8,
                    "target_weights": {"AAA": 0.6, "BBB": 0.4},
                    "trigger": {"mode": "threshold", "drift_threshold_pct": 5.0},
                },
            }
        },
        MARKET_PAYMENT_CURRENCY={"TEST": "KRW"}, PAYMENT_CURRENCY="KRW",
        broker_match=lambda market: broker, INTERVAL="1m", CANDLES_COUNT=2,
        AUTO_LIMIT_SELL=False, MAX_TRADES_PER_DAY=10, MAX_DAILY_LOSS=1_000.0,
        EMERGENCY_STOP_LOSS_RATE=0.1, MAX_ORDER_AMOUNT=1_000.0,
        MAX_HOLDINGS=2, VERBOSE=False, LOG_TO_FILE=False, LOG_DIR=tmp_path,
        TRADING_STATE_DIR=tmp_path / "state",
    )

    class Logger:
        def info(self, *args, **kwargs):
            pass

        def error(self, *args, **kwargs):
            pass

    engine = TradingEngine(config)
    assert run_single_cycle(engine, Logger(), config)
    shadow = engine.shadow._shadow_brokers["TEST"]
    assert shadow.get_sellable_qty("AAA") == pytest.approx(4.8)
    assert shadow.get_sellable_qty("BBB") == pytest.approx(3.2)
    assert shadow.get_cash() == pytest.approx(200.0)

    restarted = TradingEngine(config)
    assert run_single_cycle(restarted, Logger(), config)
    assert restarted.shadow._shadow_brokers["TEST"].get_cash() == pytest.approx(200.0)
    assert len(restarted.daily_trades) == 2

    restarted.config.MAX_TRADES_PER_DAY = 2
    assert not restarted._check_safety()

    other_account = {"TEST": {**config.MARKET_PROFILES["TEST"], "account_id": "another-account"}}
    for mode, profiles in [("paper", other_account), ("live", config.MARKET_PROFILES)]:
        isolated = TradingEngine(SimpleNamespace(**(vars(config) | {"EXECUTION_MODE": mode, "MARKET_PROFILES": profiles})))
        isolated.restore_trading_state()
        assert not isolated.daily_trades
        assert not isolated.rebalance._last_rebalanced_at


def test_live_cycle_blocks_concurrent_execution_and_unconfirmed_retry(tmp_path):
    profiles = {"TEST": {"account_id": "test-account"}}
    state = TradingState(tmp_path, "live", profiles)
    config = SimpleNamespace(EXECUTION_MODE="live", ENABLE_STRATEGY_TRADING=False, tickers_block={})
    logger = getLogger(__name__)
    orders = []
    signal = {
        "market": "TEST", "ticker": "AAA", "action": "BUY", "quantity": 1,
        "timestamp": "2026-10-12T09:00:00",
    }
    engine = SimpleNamespace(
        trading_state=state,
        restore_trading_state=state.load,
        collect_data=lambda _: {"AAA": {}},
        generate_rebalance_signals=lambda *args, **kwargs: [signal, {**signal, "ticker": "BBB"}],
        rebalance=SimpleNamespace(failed_markets=[], mark_executed=lambda results: None),
    )

    def execute_orders(signals, dry_run):
        assert not dry_run
        for order in signals:
            state.begin_order(order, order["quantity"])
        orders.extend(signals)
        return [{"success": True}, {"success": False}]

    engine.execute_orders = execute_orders
    with state.lock():
        assert not run_single_cycle(engine, logger, config)
    assert orders == []
    assert not run_single_cycle(engine, logger, config)
    assert len(orders) == 2

    restarted = TradingState(tmp_path, "live", profiles)
    engine.trading_state = restarted
    engine.restore_trading_state = restarted.load
    assert not run_single_cycle(engine, logger, config)
    assert len(orders) == 2
    assert restarted.pending_orders[0]["ticker"] == "AAA"


@pytest.mark.parametrize(("cycle_success", "exit_code"), [(True, 0), (False, 1)])
def test_scheduled_entrypoint_returns_cycle_status(monkeypatch, tmp_path, cycle_success, exit_code):
    config = SimpleNamespace(LOG_DIR=tmp_path)
    monkeypatch.setattr(rebalancing_fixed, "step10_trading_config", config, raising=False)
    monkeypatch.setattr(trading, "setup_console_encoding", lambda: None)
    monkeypatch.setattr(trading, "setup_logger", lambda path: getLogger(__name__))
    monkeypatch.setattr(trading, "build_runtime_config", lambda *args: config)
    monkeypatch.setattr(trading, "print_trading_info", lambda *args: None)
    monkeypatch.setattr(trading, "run_single_cycle", lambda *args: cycle_success)
    monkeypatch.setattr(trading_engine, "TradingEngine", lambda _: object())

    script = Path(rebalancing_fixed.__file__).with_name("step12_run_trading(once).py")
    with pytest.raises(SystemExit) as result:
        run_path(str(script), run_name="__main__")
    assert result.value.code == exit_code


def test_j5_weekly_rebalance_time_survives_engine_restart(tmp_path):
    engine = SimpleNamespace(logs_dir=tmp_path, log=lambda *args, **kwargs: None)
    first_manager = RebalanceManager(engine)
    first_manager._pending_counts["TEST"] = 1
    first_manager.mark_executed(
        [{"success": True, "trade_type": "REBALANCE", "market": "TEST"}],
        now=datetime(2026, 10, 12, 9, 0),
    )

    restarted_manager = RebalanceManager(engine)
    restored_time = restarted_manager._last_rebalanced_at["TEST"]
    weekly = ThresholdRebalancingStrategy(
        target_weights={"AAA": 1.0},
        trigger_mode="time",
        schedule_unit="week",
        schedule_interval=1,
    )

    assert restored_time == datetime(2026, 10, 12, 9, 0)
    assert not weekly.is_time_due(datetime(2026, 10, 18, 23, 59), restored_time)
    assert weekly.is_time_due(datetime(2026, 10, 19, 9, 0), restored_time)


