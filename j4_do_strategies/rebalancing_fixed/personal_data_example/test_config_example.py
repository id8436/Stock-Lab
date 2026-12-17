"""Copy this file to personal_data/test_config.py and edit the values below."""

# Data period, inclusive timestamps; this is the backtest/collection window.
START_TIME = "2026-04-01 00:00:00"
END_TIME = "2026-10-05 23:59:59"
COLLECT_TIMEFRAME = "1d"

# account_id selects the J0 account for backtest/data collection. trading_config
# independently selects its J0 account and points to this profile by strategy_account.
# Use IDs defined in j0_config. Never put API keys/secrets in this file.
# target_weights is the single source of truth for tickers and weights.
# Weights must be positive and sum to 1.0; budgets use each account's currency.
ACCOUNTS = {
    "국내주식_계좌": {
        "account_id": "REPLACE_WITH_J0_ACCOUNT_ID",
        "market": "KOSPI",
        "broker_type": "kis_domestic",
        "payment_currency": "KRW",
        "backtest": {"enabled": True, "budget": 10_000_000},
        "rebalance": {
            "enabled": True,
            "strategy": "fixed_ratio",
            "invested_ratio": 0.95,
            "target_weights": {
                "005930": 0.20,
                "000660": 0.20,
                "003550": 0.20,
                "000270": 0.20,
                "005490": 0.20,
            },
            "trigger": {
                "mode": "time",
                "schedule": {"unit": "week", "interval": 1},
                "drift_threshold_pct": 5.0,
                "both_policy": "any",
            },
            "min_order_amount": 10_000,
        },
    },
}

