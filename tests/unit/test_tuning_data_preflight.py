from types import SimpleNamespace

import pandas as pd

from j3_infrastructure import SQLiteClient
from j4_do_strategies.rebalancing_fixed import step08_run_tuning


def test_preflight_collects_missing_data_then_reloads_and_rechecks(monkeypatch):
    index = pd.to_datetime(["2026-04-01", "2026-04-02"])
    frame = pd.DataFrame({"Close": [100.0, 101.0]}, index=index)
    accounts = {
        "account": {
            "market": "KOSPI",
            "rebalance": {"target_weights": {"AAA": 1.0}},
        }
    }
    backtest_config = SimpleNamespace(
        accounts=accounts,
        start_time="2026-04-01 00:00:00",
        end_time="2026-04-02 23:59:59",
        collect_timeframe="1d",
        broker_match={},
        get_db_config=lambda: {"type": "sqlite", "config": {}},
    )
    calls = {"loads": 0, "collects": 0}

    def fake_load(_config):
        calls["loads"] += 1
        if calls["loads"] == 1:
            return None
        return ({("KOSPI", "AAA"): frame}, {"account": object()})

    def fake_collect(config, *, db_config_getter):
        calls["collects"] += 1
        assert config.start_time == backtest_config.start_time
        assert config.end_time == backtest_config.end_time
        assert config.collect_timeframe == backtest_config.collect_timeframe
        assert config.accounts["account"]["buy_watch_tickers"] == ["AAA"]
        assert config.accounts["account"]["sell_watch_tickers"] == ["AAA"]
        assert db_config_getter is backtest_config.get_db_config

    monkeypatch.setattr(step08_run_tuning, "load_backtest_inputs", fake_load)
    monkeypatch.setattr(step08_run_tuning, "collect_from_config", fake_collect)
    monkeypatch.setattr(
        step08_run_tuning,
        "inspect_data_coverage",
        lambda **kwargs: [] if calls["loads"] > 1 else [{
            "market": "KOSPI",
            "ticker": "AAA",
            "reason": "not loaded",
        }],
    )

    loaded = step08_run_tuning._load_data_with_preflight(
        backtest_config,
        SimpleNamespace(AUTO_COLLECT_MISSING_DATA=True),
    )

    assert loaded[0][("KOSPI", "AAA")].equals(frame)
    assert calls == {"loads": 2, "collects": 1}


def test_sqlite_upsert_preserves_old_bars_and_updates_duplicate_timestamp(tmp_path):
    client = SQLiteClient({"database_path": str(tmp_path / "prices.sqlite")})
    first = pd.DataFrame(
        {"Open": [10.0, 20.0], "Close": [11.0, 21.0]},
        index=pd.to_datetime(["2026-04-01", "2026-04-02"]),
    )
    first.index.name = "Time"
    second = pd.DataFrame(
        {"Open": [22.0, 30.0], "Close": [23.0, 31.0]},
        index=pd.to_datetime(["2026-04-02", "2026-04-03"]),
    )
    second.index.name = "Time"

    try:
        client.upsert_data("KOSPI_AAA_1d", first)
        client.upsert_data("KOSPI_AAA_1d", second)
        result = client.get_data("KOSPI_AAA_1d")
    finally:
        client.db_engine.dispose()

    assert len(result) == 3
    assert result["Close"].tolist() == [11.0, 23.0, 31.0]



