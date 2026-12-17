"""Shared collect-data runner for phase02 backtest scenarios."""
from __future__ import annotations

from typing import Any, Dict

from j3_infrastructure.database.db_client.unified_db_client import UnifiedDBClient
from j3_infrastructure.database.db_logic.collect_minute_info import collect_all_data


def _build_ticker_and_broker_maps(
    config_module: Any,
    *,
    include_brokers: bool,
) -> tuple[Dict[str, list], Dict[str, Any]]:
    ticker_list: Dict[str, list] = {}
    market_broker: Dict[str, Any] = {}

    for acc_name, acc in config_module.accounts.items():
        market = acc["market"]
        buy_tickers = acc.get("buy_watch_tickers", [])
        sell_tickers = acc.get("sell_watch_tickers") or buy_tickers
        watch_tickers = list(dict.fromkeys(buy_tickers + sell_tickers))

        ticker_list.setdefault(market, []).extend(
            t for t in watch_tickers if t not in ticker_list.get(market, [])
        )

        if include_brokers and market not in market_broker:
            market_broker[market] = config_module.broker_match(acc_name)

    return ticker_list, market_broker


def collect_from_config(
    config_module: Any,
    *,
    dry_run: bool = False,
    db_config_getter=None,
) -> None:
    """Collect minute data using step01 account settings and optional step02 DB settings."""
    ticker_list, market_broker = _build_ticker_and_broker_maps(
        config_module,
        include_brokers=not dry_run,
    )

    if dry_run:
        timeframe = getattr(config_module, "collect_timeframe", "5m")
        print("[DRY RUN] ticker_list:")
        for market, tickers in ticker_list.items():
            print(f"  - {market}: {len(tickers)} tickers -> {tickers}")
        print(f"[DRY RUN] period: {config_module.start_time} ~ {config_module.end_time}")
        print(f"[DRY RUN] timeframe: {timeframe}")
        return

    db_config_getter = db_config_getter or config_module.get_db_config
    db_client = UnifiedDBClient(db_config_getter=db_config_getter)
    try:
        timeframe = getattr(config_module, "collect_timeframe", "5m")
        collect_all_data(
            ticker_list=ticker_list,
            start_time=config_module.start_time,
            end_time=config_module.end_time,
            db_client=db_client,
            broker_match=lambda market: market_broker.get(market),
            timeframe=timeframe,
        )
        print("데이터 수집 완료")
    finally:
        db_client.close()

