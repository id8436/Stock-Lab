import json
from html import unescape
from typing import cast

import pandas as pd
import pytest

from j3_infrastructure.back_test_method import run_portfolio_rebalancing_backtest
from j3_infrastructure import TestBroker as SimulatedBroker
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j4_do_strategies.rebalancing_fixed import step09_walk_forward as walk_forward


class SourceBroker:
    def get_trading_rules(self):
        return {
            "commission_rate": 0.0,
            "flat_fee": 0.0,
            "minimum_fee": 0.0,
            "price_unit_rules": [],
            "coin_unit_rules": [],
        }


def test_walk_forward_uses_non_overlapping_test_windows_and_carries_account_equity(
    monkeypatch, tmp_path
):
    account = {
        "market": "TEST",
        "payment_currency": "KRW",
        "budget": 1_000.0,
        "buy_watch_tickers": ["AAA"],
        "sell_watch_tickers": ["AAA"],
        "rebalance": {
            "enabled": True,
            "strategy": "fixed_ratio",
            "invested_ratio": 0.8,
            "target_weights": {"AAA": 1.0},
            "trigger": {
                "mode": "time",
                "schedule": {"unit": "month", "interval": 1},
                "drift_threshold_pct": 5.0,
                "both_policy": "any",
            },
        },
    }
    accounts = {"account": account}
    index = pd.date_range("2026-04-01", periods=188, freq="D", name="Time")
    closes = [100.0 + index_value for index_value in range(188)]
    data = {
        ("TEST", "AAA"): pd.DataFrame(
            {
                "Open": [value - 0.5 for value in closes],
                "High": [value + 1.0 for value in closes],
                "Low": [value - 1.0 for value in closes],
                "Close": closes,
                "Volume": [1_000.0] * len(closes),
            },
            index=index,
        )
    }
    source = SourceBroker()
    broker_factory_calls = []

    def broker_factory():
        broker_factory_calls.append(True)
        return {"account": SimulatedBroker(cast(BrokerBase, cast(object, source)), budget=1_000.0)}

    class TuningConfig:
        STUDY_NAME = "test"

        def configure_account_tuning(self, target_weights):
            self.target_weights = dict(target_weights)

        def decode_tuned_params(self, params, tickers):
            return {**params, "target_weights": {ticker: 1.0 for ticker in tickers}}

        def execute_backtest(
            self,
            *,
            params,
            backtest_data,
            test_brokers,
            backtest_config,
            verbose=False,
            reset_brokers=True,
            initial_state=None,
            initial_values=None,
            initial_prices=None,
        ):
            local_accounts = {name: dict(cfg) for name, cfg in backtest_config.accounts.items()}
            local_accounts["account"] = {
                **account,
                "rebalance": {
                    **account["rebalance"],
                    "invested_ratio": params["invested_ratio"],
                    "target_weights": params["target_weights"],
                    "trigger": {
                        **account["rebalance"]["trigger"],
                        "mode": params["trigger_mode"],
                        "schedule": {
                            "unit": params["schedule_unit"],
                            "interval": params["schedule_interval"],
                        },
                    },
                },
            }
            return run_portfolio_rebalancing_backtest(
                all_data=backtest_data,
                accounts=local_accounts,
                test_brokers=test_brokers,
                verbose=verbose,
                reset_brokers=reset_brokers,
                initial_state=initial_state,
                initial_values=initial_values,
                initial_prices=initial_prices,
            )

        @staticmethod
        def calculate_objective_from_result(result):
            info = result["per_account"]["account"]
            return info["final"] / info["initial"] * 100.0

    def fake_tuning(**kwargs):
        return {
            "best_params": {
                "invested_ratio": 0.8,
                "trigger_mode": "time",
                "schedule_unit": "month",
                "schedule_interval": 1,
                "drift_threshold_pct": 5.0,
                "both_policy": "any",
            },
            "best_value": 100.0,
            "n_trials": 1,
            "study": None,
            "study_name": kwargs["scoped_study_name"],
            "trials_df": None,
        }

    monkeypatch.setattr(walk_forward, "run_tuning_once", fake_tuning)

    summary = walk_forward.run_fixed_ratio_walk_forward(
        accounts=accounts,
        backtest_data=data,
        test_broker_factory=broker_factory,
        tuning_config=TuningConfig(),
        tuning_method="optuna",
        output_dir=tmp_path,
        training_period={"value": 3, "unit": "month"},
        test_period={"value": 1, "unit": "month"},
        start_time="2026-04-01 00:00:00",
        end_time="2026-10-05 23:59:59",
        n_trials=1,
        now="2026-10-11 23:59:59",
    )

    sections = summary["sections"]
    completed = [section for section in sections if section["status"].startswith("completed")]
    assert len(completed) == 3
    assert completed[0]["test_window"]["end_time_exclusive"] == completed[1]["test_window"]["start_time"]
    assert completed[0]["test_final_value"] == pytest.approx(completed[1]["test_initial_value"])
    assert completed[1]["test_final_value"] == pytest.approx(completed[2]["test_initial_value"])
    assert broker_factory_calls == [True, True, True, True]
    assert summary["state_policy"].startswith("carry_cash_holdings")
    assert summary["account_summary"]["account"]["completed_sections"] == 3
    assert summary["account_summary"]["account"]["independent_completed_sections"] == 3
    assert summary["final_parameters_selected"] is False
    assert all((tmp_path / section["test_report"]).is_file() for section in completed)
    report = (tmp_path / "walk_forward_overview.html").read_text(encoding="utf-8")
    assert "훈련 구간에서 선택된 파라미터" in report
    assert '"invested_ratio": 0.8' in unescape(report)
    assert "테스트 성과 순위로 파라미터를 선택하지 않습니다" in report
    persisted_summary = json.loads((tmp_path / "walk_forward_summary.json").read_text(encoding="utf-8"))
    assert persisted_summary["account_summary"]["account"]["completed_sections"] == 3
    assert persisted_summary["final_parameters_selected"] is False
    assert persisted_summary["summary_json"] == summary["summary_json"]


def test_walk_forward_classifies_out_of_sample_execution_failure(monkeypatch, tmp_path):
    account = {
        "market": "TEST",
        "rebalance": {"target_weights": {"AAA": 1.0}},
    }
    data = {
        ("TEST", "AAA"): pd.DataFrame(
            {"Close": [100.0] * 120},
            index=pd.date_range("2026-01-01", periods=120, freq="D", name="Time"),
        )
    }

    class TuningConfig:
        STUDY_NAME = "test"

        def __init__(self):
            self.execution_calls = 0

        def configure_account_tuning(self, _target_weights):
            pass

        def decode_tuned_params(self, params, tickers):
            return params

        def execute_backtest(self, **_kwargs):
            self.execution_calls += 1
            if self.execution_calls == 1:
                return {"per_account": {"account": {"initial": 1_000.0, "final": 1_000.0}}}
            raise RuntimeError("simulated out-of-sample failure")

        @staticmethod
        def calculate_objective_from_result(_result):
            return 100.0

    monkeypatch.setattr(
        walk_forward,
        "run_tuning_once",
        lambda **kwargs: {
            "best_params": {"invested_ratio": 0.8},
            "study_name": kwargs["scoped_study_name"],
        },
    )
    summary = walk_forward.run_fixed_ratio_walk_forward(
        accounts={"account": account},
        backtest_data=data,
        test_broker_factory=lambda: {"account": object()},
        tuning_config=TuningConfig(),
        tuning_method="optuna",
        output_dir=tmp_path,
        training_period={"value": 2, "unit": "month"},
        test_period={"value": 1, "unit": "month"},
        start_time="2026-01-01 00:00:00",
        end_time="2026-04-30 23:59:59",
        n_trials=1,
        now="2026-05-01 00:00:00",
    )

    assert summary["sections"][0]["status"] == "test_failed", summary["sections"][0].get("error")
    assert summary["sections"][0]["error"] == "simulated out-of-sample failure"


def test_walk_forward_marks_unfinished_test_window_pending(monkeypatch, tmp_path):
    monkeypatch.setattr(
        walk_forward,
        "run_tuning_once",
        lambda **_kwargs: pytest.fail("future test windows must not be tuned"),
    )
    summary = walk_forward.run_fixed_ratio_walk_forward(
        accounts={
            "account": {
                "market": "TEST",
                "rebalance": {"target_weights": {"AAA": 1.0}},
            }
        },
        backtest_data={
            ("TEST", "AAA"): pd.DataFrame(
                {"Close": [100.0] * 120},
                index=pd.date_range("2026-01-01", periods=120, freq="D", name="Time"),
            )
        },
        test_broker_factory=lambda: {"account": object()},
        tuning_config=object(),
        tuning_method="optuna",
        output_dir=tmp_path,
        training_period={"value": 2, "unit": "month"},
        test_period={"value": 1, "unit": "month"},
        start_time="2026-01-01 00:00:00",
        end_time="2026-04-30 23:59:59",
        n_trials=1,
        now="2026-03-15 00:00:00",
    )

    assert summary["sections"][0]["status"] == "pending_future"


def test_standalone_wfo_builds_test_brokers_without_connecting_to_provider_apis(monkeypatch):
    from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker

    accounts = {
        "offline": {
            "broker": KISBroker,
            "account_id": "test_account",
            "budget": 1_000.0,
            "payment_currency": "KRW",
        }
    }
    monkeypatch.setattr(walk_forward, "get_account_config", lambda _account_id: {"fees": {}})

    brokers = walk_forward._build_offline_test_brokers(accounts)

    assert set(brokers) == set(accounts)
    assert all(isinstance(broker, SimulatedBroker) for broker in brokers.values())
    assert all(broker._source.get_trading_rules() for broker in brokers.values())









