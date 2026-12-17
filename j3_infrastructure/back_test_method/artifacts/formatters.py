"""포맷터 + DataFrame 정규화 헬퍼 (구 backtest_artifacts.py Section 1~2)."""
from __future__ import annotations

import re
from typing import Any

import pandas as pd


def safe_name(text: str) -> str:
    """파일/시트명용 안전 문자열로 변환."""
    return re.sub(r"[^0-9A-Za-z._-]+", "_", str(text)).strip("_") or "item"


def format_money(value: Any) -> str:
    try:
        return f"{float(value):,.0f}"
    except Exception:
        return str(value)


def format_money_with_ccy(value: Any, ccy: str) -> str:
    return f"{format_money(value)} {ccy}"


def format_percent(value: Any) -> str:
    try:
        return f"{float(value):+.2f}%"
    except Exception:
        return str(value)


def ensure_datetime(df: pd.DataFrame, column: str = "time") -> pd.DataFrame:
    if column in df.columns and not df.empty:
        out = df.copy()
        out[column] = pd.to_datetime(out[column])
        out = out.sort_values(column)
        return out
    return df


def normalize_price_df(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.index = pd.to_datetime(out.index)
    out = out.sort_index().reset_index().rename(columns={"index": "Time"})

    rename_map = {}
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col not in out.columns and col.lower() in out.columns:
            rename_map[col.lower()] = col
    if rename_map:
        out = out.rename(columns=rename_map)

    if "Volume" not in out.columns:
        out["Volume"] = 0

    return out

