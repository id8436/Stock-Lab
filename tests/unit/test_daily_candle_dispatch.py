from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd

from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker
from j1_data_pipeline.phase01_trading_engine.KIS.overseas_client import KISOverseasBroker
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0 import bithumb_get_request
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.bithumb_get_request import (
    BithumbGetClient,
)
from j1_data_pipeline.phase01_trading_engine.yfinance.client import YFinanceBroker


def test_kis_domestic_daily_request_uses_korean_yahoo_symbol(monkeypatch):
    requested = {}

    def fake_fetch(self, **kwargs):
        requested.update(kwargs)
        return pd.DataFrame({"Close": [1.0]})

    monkeypatch.setattr(YFinanceBroker, "get_minute_candles", fake_fetch)
    result = KISBroker.__new__(KISBroker).get_minute_candles(
        ticker="005930",
        timeframe="1d",
        from_date="2026-04-01",
        to_date="2026-10-05 23:59:59",
    )

    assert not result.empty
    assert requested["ticker"] == "005930.KS"
    assert requested["timeframe"] == "1d"


def test_kis_overseas_daily_request_uses_yfinance_daily_interval():
    requested = {}

    class FakeYFinanceBroker:
        def get_minute_candles(self, **kwargs):
            requested.update(kwargs)
            return pd.DataFrame({"Close": [1.0]})

    broker = KISOverseasBroker.__new__(KISOverseasBroker)
    broker._get_yf_broker = lambda **kwargs: FakeYFinanceBroker()
    result = broker.get_minute_candles(
        ticker="AAPL", timeframe="1d", from_date="2026-04-01", to_date="2026-10-05"
    )

    assert not result.empty
    assert requested["ticker"] == "AAPL"
    assert requested["timeframe"] == "1d"


def test_bithumb_daily_endpoint_normalizes_and_filters_candles(monkeypatch):
    timestamps = [
        int(datetime(2026, 4, day, tzinfo=timezone.utc).timestamp() * 1000)
        for day in (1, 2, 3)
    ]
    response = SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {
            "status": "0000",
            "data": [[ts, "10", "11", "12", "9", "100"] for ts in timestamps],
        },
    )
    monkeypatch.setattr(bithumb_get_request.requests, "get", lambda *args, **kwargs: response)

    client = BithumbGetClient.__new__(BithumbGetClient)
    client.base_url = "https://example.test"
    frame = client.get_daily_candlestick(
        currency="BTC",
        payment_currency="KRW",
        from_date="2026-04-02",
        to_date="2026-04-02 23:59:59",
    )

    assert len(frame) == 1
    assert frame.index.name == "Time"
    assert frame.index[0] == pd.Timestamp("2026-04-02 09:00:00")
    assert list(frame.columns) == ["Open", "Close", "High", "Low", "Volume"]
