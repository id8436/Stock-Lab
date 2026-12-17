import pandas as pd
import pytest

from j3_infrastructure import (
    build_walk_forward_windows,
    build_validation_windows,
    inspect_data_coverage,
    overlaps_previously_inspected_period,
    slice_backtest_data,
    validation_window_is_complete,
)
from j3_infrastructure.tuning.validation import normalize_duration


def test_duration_requires_explicit_month_or_minute_unit():
    assert normalize_duration({"value": 1, "unit": "month"}) == {
        "value": 1,
        "unit": "month",
    }
    assert normalize_duration({"value": 5, "unit": "minutes"}) == {
        "value": 5,
        "unit": "minute",
    }
    with pytest.raises(ValueError, match="지원하지 않는 기간 단위"):
        normalize_duration({"value": 1, "unit": "m"})


def test_calendar_month_windows_have_no_shared_boundary_timestamp():
    windows = build_validation_windows(
        start_time="2026-01-01 00:00:00",
        end_time="2026-04-30 23:59:59",
        tuning_period={"value": 2, "unit": "month"},
        validation_period={"value": 1, "unit": "month"},
    )

    assert windows["training_end_exclusive"] == pd.Timestamp("2026-03-01 00:00:00")
    assert windows["validation_start"] == windows["training_end_exclusive"]
    assert windows["validation_end_exclusive"] == pd.Timestamp("2026-04-01 00:00:00")


def test_explicit_dates_override_durations_and_keep_cutoff_out_of_training_data():
    windows = build_validation_windows(
        start_time="2026-04-01 00:00:00",
        end_time="2026-10-05 23:59:59",
        tuning_period={"value": 1, "unit": "day"},
        validation_period={"value": 1, "unit": "day"},
        training_start_time="2026-04-15 00:00:00",
        training_cutoff_time="2026-09-01 00:00:00",
        validation_end_time="2026-10-01 00:00:00",
    )
    index = pd.to_datetime([
        "2026-08-31 00:00:00",
        "2026-09-01 00:00:00",
        "2026-09-30 00:00:00",
        "2026-10-01 00:00:00",
    ])
    source = {("KOSPI", "AAA"): pd.DataFrame({"Close": [1, 2, 3, 4]}, index=index)}

    training = slice_backtest_data(
        source,
        start_time=windows["training_start"],
        end_time_exclusive=windows["training_end_exclusive"],
    )
    validation = slice_backtest_data(
        source,
        start_time=windows["validation_start"],
        end_time_exclusive=windows["validation_end_exclusive"],
    )

    assert windows["split_mode"] == "absolute_dates"
    assert windows["training_start"] == pd.Timestamp("2026-04-15")
    assert windows["training_end_exclusive"] == windows["validation_start"] == pd.Timestamp("2026-09-01")
    assert windows["validation_end_exclusive"] == pd.Timestamp("2026-10-01")
    assert training[("KOSPI", "AAA")]["Close"].tolist() == [1]
    assert validation[("KOSPI", "AAA")]["Close"].tolist() == [2, 3]


@pytest.mark.parametrize(
    ("date_overrides", "message"),
    [
        ({"training_start_time": "2026-03-31"}, "training_start_time"),
        ({"training_cutoff_time": "2026-04-01"}, "training cutoff"),
        ({"validation_end_time": "2026-08-31"}, "validation end"),
        ({"validation_end_time": "2026-10-07"}, "does not contain the complete"),
    ],
)
def test_explicit_date_windows_reject_invalid_order_and_range(date_overrides, message):
    arguments = {
        "start_time": "2026-04-01 00:00:00",
        "end_time": "2026-10-05 23:59:59",
        "tuning_period": {"value": 5, "unit": "month"},
        "validation_period": {"value": 1, "unit": "month"},
        "training_cutoff_time": "2026-09-01 00:00:00",
    }
    arguments.update(date_overrides)
    with pytest.raises(ValueError, match=message):
        build_validation_windows(**arguments)


def test_window_builder_rejects_a_period_that_exceeds_the_configured_data_range():
    with pytest.raises(ValueError, match="does not contain the complete"):
        build_validation_windows(
            start_time="2026-01-01",
            end_time="2026-02-15 23:59:59",
            tuning_period={"value": 1, "unit": "month"},
            validation_period={"value": 1, "unit": "month"},
        )


def test_walk_forward_windows_are_adjacent_and_non_overlapping():
    windows = build_walk_forward_windows(
        start_time="2026-01-01 00:00:00",
        end_time="2026-06-30 23:59:59",
        training_period={"value": 2, "unit": "month"},
        test_period={"value": 1, "unit": "month"},
    )

    assert len(windows) == 4
    assert windows[0]["training_start"] == pd.Timestamp("2026-01-01")
    assert windows[0]["training_end_exclusive"] == pd.Timestamp("2026-03-01")
    assert windows[0]["test_start"] == windows[0]["training_end_exclusive"]
    assert windows[0]["test_end_exclusive"] == windows[1]["test_start"]
    assert windows[1]["training_start"] == pd.Timestamp("2026-02-01")
    assert windows[-1]["test_end_exclusive"] == pd.Timestamp("2026-07-01")


def test_data_slice_excludes_training_boundary_and_includes_validation_start():
    index = pd.to_datetime(["2026-02-28", "2026-03-01", "2026-03-02"])
    source = {("KOSPI", "AAA"): pd.DataFrame({"Close": [1, 2, 3]}, index=index)}

    training = slice_backtest_data(
        source,
        start_time="2026-02-01",
        end_time_exclusive="2026-03-01",
    )
    validation = slice_backtest_data(
        source,
        start_time="2026-03-01",
        end_time_exclusive="2026-04-01",
    )

    assert training[("KOSPI", "AAA")]["Close"].tolist() == [1]
    assert validation[("KOSPI", "AAA")]["Close"].tolist() == [2, 3]


def test_validation_maturity_and_inspected_period_overlap_are_explicit():
    assert validation_window_is_complete("2026-10-01", now="2026-10-02")
    assert not validation_window_is_complete("2026-10-01", now="2026-09-30")
    assert overlaps_previously_inspected_period(
        "2026-09-01",
        "2026-10-01",
        [{"start_time": "2026-04-01", "end_time": "2026-10-05 23:59:59"}],
    )
    assert not overlaps_previously_inspected_period(
        "2026-10-06",
        "2026-11-06",
        [{"start_time": "2026-04-01", "end_time": "2026-10-05 23:59:59"}],
    )


def test_coverage_accepts_weekend_between_daily_equity_bars():
    frame = pd.DataFrame(
        {"Close": [100.0, 101.0]},
        index=pd.to_datetime(["2026-10-09 00:00:00", "2026-10-12 00:00:00"]),
    )
    accounts = {
        "account": {
            "market": "KOSPI",
            "rebalance": {"target_weights": {"AAA": 1.0}},
        }
    }

    issues = inspect_data_coverage(
        accounts=accounts,
        backtest_data={("KOSPI", "AAA"): frame},
        start_time="2026-10-09 00:00:00",
        end_time="2026-10-12 23:59:59",
        timeframe="1d",
        now="2026-10-13 00:00:00",
    )

    assert issues == []


def test_coverage_reports_missing_ticker_and_obvious_intraday_gap():
    accounts = {
        "account": {
            "market": "KOSPI",
            "rebalance": {"target_weights": {"AAA": 0.5, "BBB": 0.5}},
        }
    }
    frame = pd.DataFrame(
        {"Close": [100.0, 101.0, 102.0]},
        index=pd.to_datetime([
            "2026-10-12 09:00:00",
            "2026-10-12 09:05:00",
            "2026-10-12 10:30:00",
        ]),
    )

    issues = inspect_data_coverage(
        accounts=accounts,
        backtest_data={("KOSPI", "AAA"): frame},
        start_time="2026-10-12 09:00:00",
        end_time="2026-10-12 10:30:00",
        timeframe="5m",
        now="2026-10-13 00:00:00",
    )

    assert len(issues) == 2
    assert any(issue["ticker"] == "BBB" and "no rows loaded" in issue["reason"] for issue in issues)
    assert any(issue["ticker"] == "AAA" and "internal gap" in issue["reason"] for issue in issues)


