import pandas as pd
import pytest

from j3_do_strategies.infrastructure import (
    UnifiedDBClient,
)


class RecordingClient:
    def __init__(self):
        self.read_tables = []
        self.written_tables = []

    def get_data(self, table_name, start_time=None, end_time=None):
        self.read_tables.append(table_name)
        return pd.DataFrame({"Close": [1.0]})

    def upsert_data(self, table_name, frame):
        self.written_tables.append(table_name)


def make_db_client():
    db = UnifiedDBClient.__new__(UnifiedDBClient)
    db.client = RecordingClient()
    db.db_type = "test"
    return db


def test_table_name_contains_normalized_timeframe():
    assert UnifiedDBClient._build_table_name("KOSPI", "005930", "1D") == "KOSPI_005930_1d"
    assert UnifiedDBClient._build_table_name("CRYPTO", "BTC", "5m") == "CRYPTO_BTC_5m"


def test_legacy_table_name_is_preserved_when_timeframe_is_omitted():
    assert UnifiedDBClient._build_table_name("KOSPI", "005930") == "KOSPI_005930"


def test_invalid_timeframe_is_rejected():
    with pytest.raises(ValueError, match="잘못된 데이터 간격"):
        UnifiedDBClient._build_table_name("KOSPI", "005930", "1 d")


def test_upsert_and_backtest_load_use_the_selected_timeframe_table():
    db = make_db_client()
    frame = pd.DataFrame({"Close": [1.0]})

    db.upsert_data("KOSPI", "005930", frame, timeframe="1d")
    loaded = db.load_backtest_data(
        accounts={
            "domestic": {
                "market": "KOSPI",
                "buy_watch_tickers": ["005930"],
            }
        },
        timeframe="1d",
        verbose=False,
    )

    assert db.client.written_tables == ["KOSPI_005930_1d"]
    assert db.client.read_tables == ["KOSPI_005930_1d"]
    assert ("KOSPI", "005930") in loaded
