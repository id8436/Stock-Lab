"""Time-window and data-coverage helpers for fixed-period validation."""
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

import pandas as pd


_ENDPOINT_TICK = pd.Timedelta(seconds=1)
_DURATION_ALIASES = {
    "minute": "minute",
    "minutes": "minute",
    "hour": "hour",
    "hours": "hour",
    "day": "day",
    "days": "day",
    "week": "week",
    "weeks": "week",
    "month": "month",
    "months": "month",
}
_TIMEFRAME_PATTERN = re.compile(
    r"^(?P<count>\d+)\s*(?P<unit>minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|w)$",
    re.IGNORECASE,
)


def _naive_timestamp(value: Any, label: str) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if pd.isna(timestamp):
        raise ValueError(f"{label} must be a valid timestamp: {value!r}")
    if timestamp.tzinfo is not None:
        raise ValueError(f"{label} must not include a timezone; use the project's local-naive time")
    return timestamp


def normalize_duration(duration: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a duration expressed as ``{'value': 1, 'unit': 'month'}``.

    Short forms such as ``m`` are intentionally rejected because they can mean
    either minutes or months depending on the data-interval convention.
    """
    if not isinstance(duration, Mapping):
        raise ValueError("기간은 {'value': 양의 정수, 'unit': 'day' 등} 형태여야 합니다.")

    value = duration.get("value")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"기간 value는 양의 정수여야 합니다: {value!r}")

    raw_unit = str(duration.get("unit", "")).strip().lower()
    unit = _DURATION_ALIASES.get(raw_unit)
    if unit is None:
        raise ValueError(
            f"지원하지 않는 기간 단위: {raw_unit!r}; minute/hour/day/week/month를 사용하세요."
        )
    return {"value": value, "unit": unit}


def add_duration(start: Any, duration: Mapping[str, Any]) -> pd.Timestamp:
    """Add a duration using calendar arithmetic for months and elapsed time otherwise."""
    start_timestamp = _naive_timestamp(start, "start")
    normalized = normalize_duration(duration)
    value = normalized["value"]
    unit = normalized["unit"]
    if unit == "month":
        return start_timestamp + pd.DateOffset(months=value)
    return start_timestamp + pd.Timedelta(**{f"{unit}s": value})


def build_validation_windows(
    *,
    start_time: Any,
    end_time: Any,
    tuning_period: Mapping[str, Any],
    validation_period: Mapping[str, Any],
    training_start_time: Any = None,
    training_cutoff_time: Any = None,
    validation_end_time: Any = None,
) -> dict[str, pd.Timestamp]:
    """Build non-overlapping train/validation windows from inclusive data dates.

    Absolute boundaries, when supplied, override duration arithmetic individually.
    The training interval is ``[training_start, training_cutoff)`` and the holdout
    interval is ``[training_cutoff, validation_end)``. Configured ``end_time`` is
    inclusive, matching the existing database query contract; the returned window
    ends are exclusive.
    """
    data_start = _naive_timestamp(start_time, "start_time")
    data_end = _naive_timestamp(end_time, "end_time")
    if data_end < data_start:
        raise ValueError("end_time must be on or after start_time")

    training_start = (
        data_start
        if training_start_time is None
        else _naive_timestamp(training_start_time, "training_start_time")
    )
    if training_start < data_start or training_start > data_end:
        raise ValueError("training_start_time must fall within the configured data range")

    validation_start = (
        add_duration(training_start, tuning_period)
        if training_cutoff_time is None
        else _naive_timestamp(training_cutoff_time, "training_cutoff_time")
    )
    validation_end = (
        add_duration(validation_start, validation_period)
        if validation_end_time is None
        else _naive_timestamp(validation_end_time, "validation_end_time")
    )
    if validation_start <= training_start:
        raise ValueError("training cutoff must be later than training start")
    if validation_end <= validation_start:
        raise ValueError("validation end must be later than the training cutoff")
    if validation_end - _ENDPOINT_TICK > data_end:
        raise ValueError(
            "configured data range does not contain the complete tuning and validation windows"
        )

    return {
        "data_start": data_start,
        "data_end": data_end,
        "training_start": training_start,
        "training_end_exclusive": validation_start,
        "validation_start": validation_start,
        "validation_end_exclusive": validation_end,
        "split_mode": (
            "durations"
            if training_start_time is None
            and training_cutoff_time is None
            and validation_end_time is None
            else "absolute_dates"
            if training_cutoff_time is not None and validation_end_time is not None
            else "mixed_dates_and_durations"
        ),
    }


def build_walk_forward_windows(
    *,
    start_time: Any,
    end_time: Any,
    training_period: Mapping[str, Any],
    test_period: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Build rolling train/test windows; test windows are adjacent, not overlapping."""
    data_start = _naive_timestamp(start_time, "start_time")
    data_end = _naive_timestamp(end_time, "end_time")
    if data_end < data_start:
        raise ValueError("end_time must be on or after start_time")
    training = normalize_duration(training_period)
    testing = normalize_duration(test_period)

    first_test_start = add_duration(data_start, training)
    windows = []
    test_start = first_test_start
    section_idx = 0
    while add_duration(test_start, testing) - _ENDPOINT_TICK <= data_end:
        test_end = add_duration(test_start, testing)
        train_start = (
            data_start
            if section_idx == 0
            else test_start - pd.DateOffset(**{f"{training['unit']}s": training["value"]})
        )
        windows.append({
            "section_idx": section_idx,
            "training_start": train_start,
            "training_end_exclusive": test_start,
            "test_start": test_start,
            "test_end_exclusive": test_end,
        })
        test_start = test_end
        section_idx += 1
    return windows


def _normalized_index(index: pd.Index) -> pd.DatetimeIndex:
    timestamps = pd.DatetimeIndex(pd.to_datetime(index, errors="coerce"))
    if timestamps.tz is not None:
        timestamps = timestamps.tz_convert("Asia/Seoul").tz_localize(None)
    return timestamps


def slice_backtest_data(
    backtest_data: Mapping[Any, pd.DataFrame],
    *,
    start_time: Any,
    end_time_exclusive: Any,
) -> dict[Any, pd.DataFrame]:
    """Return copied OHLCV frames restricted to ``[start_time, end_time_exclusive)``."""
    start = _naive_timestamp(start_time, "window start")
    end = _naive_timestamp(end_time_exclusive, "window end")
    if end <= start:
        raise ValueError("window end must be later than window start")

    sliced: dict[Any, pd.DataFrame] = {}
    for key, frame in backtest_data.items():
        if frame is None or frame.empty:
            sliced[key] = frame.copy() if frame is not None else pd.DataFrame()
            continue
        timestamps = _normalized_index(frame.index)
        mask = (~timestamps.isna()) & (timestamps >= start) & (timestamps < end)
        selected = frame.iloc[mask].copy()
        selected.sort_index(inplace=True)
        sliced[key] = selected
    return sliced


def validation_window_is_complete(end_time_exclusive: Any, *, now: Any = None) -> bool:
    """Whether the exclusive end of a holdout has elapsed as of ``now``."""
    end = _naive_timestamp(end_time_exclusive, "validation end")
    current_time = _naive_timestamp(now if now is not None else pd.Timestamp.now(), "now")
    return end <= current_time


def overlaps_previously_inspected_period(
    start_time: Any,
    end_time_exclusive: Any,
    inspected_ranges: list[Mapping[str, Any]] | tuple[Mapping[str, Any], ...],
) -> bool:
    """Return true when a proposed holdout intersects a known inspected date range."""
    start = _naive_timestamp(start_time, "validation start")
    end = _naive_timestamp(end_time_exclusive, "validation end")
    for inspected in inspected_ranges:
        inspected_start = _naive_timestamp(inspected["start_time"], "inspected start")
        inspected_end = _naive_timestamp(inspected["end_time"], "inspected end")
        if inspected_end < inspected_start:
            raise ValueError("an inspected range ends before it starts")
        if start < inspected_end + _ENDPOINT_TICK and end > inspected_start:
            return True
    return False


def _timeframe_delta(timeframe: str) -> pd.Timedelta:
    match = _TIMEFRAME_PATTERN.fullmatch(str(timeframe).strip())
    if not match:
        raise ValueError(f"cannot estimate coverage for timeframe {timeframe!r}")
    count = int(match.group("count"))
    unit = match.group("unit").lower()
    if unit in {"m", "min", "mins", "minute", "minutes"}:
        return pd.Timedelta(minutes=count)
    if unit in {"h", "hr", "hour", "hours"}:
        return pd.Timedelta(hours=count)
    if unit in {"d", "day", "days"}:
        return pd.Timedelta(days=count)
    return pd.Timedelta(weeks=count)


def _coverage_tolerance(market: str, timeframe_delta: pd.Timedelta) -> pd.Timedelta:
    if str(market).upper() == "CRYPTO":
        return max(timeframe_delta * 1.75, pd.Timedelta(seconds=1))
    if timeframe_delta >= pd.Timedelta(days=1):
        # Weekends and multi-day exchange holidays are normal for daily equity bars.
        return max(timeframe_delta * 1.75, pd.Timedelta(days=4))
    # Permit a weekend or holiday at the requested range boundaries.
    return pd.Timedelta(days=4)


def _internal_gap_reason(
    timestamps: pd.DatetimeIndex,
    *,
    market: str,
    timeframe_delta: pd.Timedelta,
) -> str | None:
    if len(timestamps) < 2:
        return None

    deltas = timestamps[1:] - timestamps[:-1]
    is_crypto = str(market).upper() == "CRYPTO"
    if is_crypto:
        threshold = max(timeframe_delta * 1.75, pd.Timedelta(seconds=1))
        bad_gaps = deltas > threshold
    elif timeframe_delta >= pd.Timedelta(days=1):
        # This conservative daily-bar heuristic avoids treating weekends and
        # ordinary exchange holidays as missing candles.
        threshold = max(timeframe_delta * 1.75, pd.Timedelta(days=7))
        bad_gaps = deltas > threshold
    else:
        same_local_day = timestamps[1:].normalize() == timestamps[:-1].normalize()
        threshold = max(timeframe_delta * 5, pd.Timedelta(hours=1))
        bad_gaps = same_local_day & (deltas > threshold)

    if not bad_gaps.any():
        return None
    largest_gap = max(deltas[bad_gaps])
    return f"{int(bad_gaps.sum())} internal gap(s); largest observed gap is {largest_gap}"


def inspect_data_coverage(
    *,
    accounts: Mapping[str, Mapping[str, Any]],
    backtest_data: Mapping[tuple[str, str], pd.DataFrame],
    start_time: Any,
    end_time: Any,
    timeframe: str,
    now: Any = None,
) -> list[dict[str, str]]:
    """Check configured ticker boundary coverage and obvious internal data gaps.

    ``end_time`` is inclusive. For a configured future end date, only data through
    ``now`` is required; callers must still mark any future holdout as pending.
    Exchange calendars differ, so equity gap detection deliberately tolerates
    weekends and multi-day holidays instead of claiming every absent bar is a gap.
    """
    start = _naive_timestamp(start_time, "start_time")
    requested_end = _naive_timestamp(end_time, "end_time")
    current_time = _naive_timestamp(now if now is not None else pd.Timestamp.now(), "now")
    effective_end = min(requested_end, current_time)
    if effective_end < start:
        return [{
            "market": "",
            "ticker": "",
            "reason": "the configured data range has not started yet",
        }]

    timeframe_delta = _timeframe_delta(timeframe)
    issues: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    market_timestamps: dict[str, set[pd.Timestamp]] = {}
    for (market_value, _ticker), frame in backtest_data.items():
        if frame is None or frame.empty:
            continue
        timestamps = _normalized_index(frame.index)
        market_timestamps.setdefault(str(market_value), set()).update(
            timestamp
            for timestamp in timestamps
            if not pd.isna(timestamp) and start <= timestamp <= effective_end
        )

    for account_name, account in accounts.items():
        market = str(account.get("market", ""))
        rebalance = account.get("rebalance", {})
        tickers = list(rebalance.get("target_weights", {}))
        if not tickers:
            tickers = list(account.get("buy_watch_tickers", []))
        for ticker_value in tickers:
            ticker = str(ticker_value)
            key = (market, ticker)
            if key in seen:
                continue
            seen.add(key)

            frame = backtest_data.get(key)
            if frame is None or frame.empty:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": f"{account_name}: no rows loaded for the requested timeframe",
                })
                continue

            timestamps = _normalized_index(frame.index)
            in_range = timestamps[(~timestamps.isna()) & (timestamps >= start) & (timestamps <= effective_end)]
            if in_range.empty:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": f"{account_name}: no rows between {start} and {effective_end}",
                })
                continue

            in_range = in_range.drop_duplicates().sort_values()
            expected_timestamps = market_timestamps.get(market, set())
            missing_market_timestamps = expected_timestamps.difference(set(in_range))
            if missing_market_timestamps:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": (
                        f"{account_name}: {len(missing_market_timestamps)} timestamp(s) "
                        "present in peer market instruments are missing"
                    ),
                })

            tolerance = _coverage_tolerance(market, timeframe_delta)
            first_gap = in_range[0] - start
            last_gap = effective_end - in_range[-1]
            if first_gap > tolerance:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": f"{account_name}: first row is {first_gap} after the requested start",
                })
            if last_gap > tolerance:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": f"{account_name}: last row is {last_gap} before the available end",
                })

            gap_reason = _internal_gap_reason(
                in_range,
                market=market,
                timeframe_delta=timeframe_delta,
            )
            if gap_reason:
                issues.append({
                    "market": market,
                    "ticker": ticker,
                    "reason": f"{account_name}: {gap_reason}",
                })

    return issues






