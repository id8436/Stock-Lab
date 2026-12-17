import importlib
from types import SimpleNamespace

import pytest

from j0_config.infrastructure import runtime_config
from j4_do_strategies.rebalancing_fixed import config_runtime


def _profile():
    return {
        "account_id": "test_account",
        "backtest": {"enabled": True, "budget": 12_000},
        "rebalance": {
            "enabled": True,
            "strategy": "fixed_ratio",
            "invested_ratio": 0.9,
            "target_weights": {"AAA": 0.6, "BBB": 0.4},
            "trigger": {"mode": "time", "schedule": {"unit": "week", "interval": 1}},
            "min_order_amount": 10,
        },
        "trading": {
            "enabled": True,
            "shadow_budget": 5_000,
            "max_order_amount": 2_000,
            "rebalance_overrides": {
                "target_weights": {"AAA": 0.25, "BBB": 0.75},
                "trigger": {"schedule": {"interval": 2}},
            },
        },
    }


def _settings(**overrides):
    values = {
        "START_TIME": "2026-01-01 00:00:00",
        "END_TIME": "2026-03-01 00:00:00",
        "COLLECT_TIMEFRAME": "1d",
        "ACCOUNTS": {"test": _profile()},
        "ENABLE_CRYPTO_PROFILE": False,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_backtest_profiles_resolve_account_metadata_without_copying_private_fields(monkeypatch):
    monkeypatch.setattr(
        runtime_config,
        "get_account_config",
        lambda account_id: {
            "broker_type": "kis_domestic",
            "market": "KOSPI",
            "payment_currency": "KRW",
            "account_number": "private-value",
            "credentials": {"api_key": "private-value"},
            "fees": {"commission_rate": 0.001},
        },
    )

    accounts = config_runtime.build_backtest_accounts(_settings())
    account = accounts["test"]

    assert account["account_id"] == "test_account"
    assert account["market"] == "KOSPI"
    assert account["payment_currency"] == "KRW"
    assert account["buy_watch_tickers"] == ["AAA", "BBB"]
    assert account["budget"] == 12_000
    assert "credentials" not in account
    assert "account_number" not in account


def test_trading_profiles_do_not_read_embedded_legacy_trading_settings(monkeypatch):
    monkeypatch.setattr(
        runtime_config,
        "get_account_config",
        lambda _account_id: {"market": "KOSPI", "payment_currency": "KRW"},
    )

    with pytest.raises(ValueError, match="거래 계좌"):
        config_runtime.build_trading_profiles(
            _settings(), SimpleNamespace(TRADING_ACCOUNTS={})
        )


def test_separate_trading_settings_inherit_test_weights_and_apply_only_overrides(monkeypatch):
    monkeypatch.setattr(
        runtime_config,
        "get_account_config",
        lambda _account_id: {"market": "KOSPI", "payment_currency": "KRW"},
    )
    trading_settings = SimpleNamespace(
        ENABLE_CRYPTO_PROFILE=False,
        MAX_ORDER_AMOUNT=9_000,
        TRADING_ACCOUNTS={
            "domestic_trading": {
                "enabled": True,
                "j0_account_name": "trading_account",
                "strategy_account": "test",
                "shadow_budget": 5_000,
                "rebalance_overrides": {"invested_ratio": 0.8},
            }
        },
    )

    profile = config_runtime.build_trading_profiles(_settings(), trading_settings)["KOSPI"]

    assert profile["account_id"] == "trading_account"
    assert profile["rebalance"]["target_weights"] == {"AAA": 0.6, "BBB": 0.4}
    assert profile["rebalance"]["invested_ratio"] == 0.8
    assert profile["rebalance"]["max_order_amount"] == 9_000


def test_invalid_target_weight_sum_is_rejected(monkeypatch):
    monkeypatch.setattr(
        runtime_config,
        "get_account_config",
        lambda _account_id: {
            "broker_type": "kis_domestic",
            "market": "KOSPI",
            "payment_currency": "KRW",
        },
    )
    settings = _settings()
    settings.ACCOUNTS["test"]["rebalance"]["target_weights"] = {"AAA": 0.5, "BBB": 0.4}

    with pytest.raises(ValueError, match="합은 1.0"):
        config_runtime.build_backtest_accounts(settings)


def test_missing_local_settings_loads_tracked_example(monkeypatch, tmp_path):
    monkeypatch.setattr(config_runtime, "CONFIG_PATH", tmp_path / "missing_config.py")
    monkeypatch.setattr(config_runtime, "_PERSONAL_SETTINGS", None)

    settings = config_runtime.load_personal_settings(reload=True)

    assert settings.START_TIME
    assert settings.ACCOUNTS
    assert not hasattr(config_runtime, "LEGACY_CONFIG_PATH")


def test_runtime_data_paths_are_scoped_under_strategy_personal_data():
    for path in (
        config_runtime.CONFIG_PATH,
        config_runtime.TUNING_CONFIG_PATH,
        config_runtime.TRADING_CONFIG_PATH,
        config_runtime.DATABASE_PATH,
        config_runtime.BACKTEST_RESULTS_DIR,
        config_runtime.TUNING_RESULTS_DIR,
        config_runtime.ANALYSIS_RESULTS_DIR,
        config_runtime.TRADING_LOGS_DIR,
    ):
        assert path.is_relative_to(config_runtime.PERSONAL_DATA_DIR)


def test_tuning_and_trading_settings_load_from_their_example_files(monkeypatch, tmp_path):
    monkeypatch.setattr(config_runtime, "TUNING_CONFIG_PATH", tmp_path / "missing_tuning.py")
    monkeypatch.setattr(config_runtime, "TRADING_CONFIG_PATH", tmp_path / "missing_trading.py")
    monkeypatch.setattr(config_runtime, "_TUNING_SETTINGS", None)
    monkeypatch.setattr(config_runtime, "_TRADING_SETTINGS", None)

    tuning_settings = config_runtime.load_tuning_settings(reload=True)
    trading_settings = config_runtime.load_trading_settings(reload=True)

    assert tuning_settings.N_TRIALS > 0
    assert trading_settings.EXECUTION_MODE == "paper"
    assert not hasattr(trading_settings, "START_TIME")


def test_trading_profile_refuses_placeholder_j0_account_id():
    with pytest.raises(ValueError, match="실제 J0 계좌 ID"):
        config_runtime.build_trading_profiles(
            _settings(),
            SimpleNamespace(
                TRADING_ACCOUNTS={
                    "domestic_trading": {
                        "enabled": True,
                        "j0_account_name": "REPLACE_WITH_J0_ACCOUNT_ID",
                        "strategy_account": "test",
                        "shadow_budget": 5_000,
                    }
                }
            ),
        )


def test_step10_adapter_builds_runtime_profiles_from_local_settings(monkeypatch):
    settings = _settings()
    settings.ACCOUNTS["test"]["market"] = "KOSPI"
    settings.ACCOUNTS["test"]["broker_type"] = "kis_domestic"
    account_info = {
        "broker_type": "kis_domestic",
        "market": "KOSPI",
        "payment_currency": "KRW",
        "fees": {},
    }
    monkeypatch.setattr(runtime_config, "get_account_config", lambda _account_id: account_info)
    monkeypatch.setattr(config_runtime, "load_personal_settings", lambda: settings)
    monkeypatch.setattr(
        config_runtime,
        "load_trading_settings",
        lambda: SimpleNamespace(
            EXECUTION_MODE="paper",
            ENABLE_CRYPTO_PROFILE=False,
            TRADING_ACCOUNTS={
                "domestic_trading": {
                    "enabled": True,
                    "j0_account_name": "test_account",
                    "strategy_account": "test",
                    "shadow_budget": 5_000,
                    "max_order_amount": 2_000,
                }
            },
        ),
    )

    module = importlib.import_module("j4_do_strategies.rebalancing_fixed.step10_trading_config")
    module = importlib.reload(module)

    assert module.EXECUTION_MODE == "paper"
    assert module.tickers_block == {"KOSPI": ["AAA", "BBB"]}
    assert module.MARKET_PAYMENT_CURRENCY == {"KOSPI": "KRW"}
    assert module.LOG_DIR == config_runtime.TRADING_LOGS_DIR




