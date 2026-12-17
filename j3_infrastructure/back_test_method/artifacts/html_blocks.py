"""HTML 부분 빌더 + 메트릭/필터 헬퍼 (구 backtest_artifacts.py Section 4~5)."""
from __future__ import annotations

import html
from typing import Any, Dict, Iterable, Optional

import pandas as pd

from .formatters import format_money, format_money_with_ccy, format_percent


# ----------------------------------------------------------------------
# Section 4: 메트릭/필터 헬퍼
# ----------------------------------------------------------------------

def _map_value(raw: Any, account: str) -> Optional[float]:
    if isinstance(raw, dict):
        val = raw.get(account)
        return float(val) if val is not None else None
    return None


def extract_account_portfolio_df(portfolio_df: pd.DataFrame, account: str) -> pd.DataFrame:
    """Build account-level portfolio curve from per_account_* snapshots if available."""
    if portfolio_df.empty or "time" not in portfolio_df.columns:
        return pd.DataFrame(columns=["time", "cash", "holdings", "total"])

    if "per_account_total" in portfolio_df.columns:
        out = pd.DataFrame({"time": portfolio_df["time"]})
        out["total"] = portfolio_df["per_account_total"].apply(lambda x: _map_value(x, account))
        out["cash"] = portfolio_df["per_account_cash"].apply(lambda x: _map_value(x, account)) if "per_account_cash" in portfolio_df.columns else None
        out["holdings"] = portfolio_df["per_account_holdings"].apply(lambda x: _map_value(x, account)) if "per_account_holdings" in portfolio_df.columns else None
        out = out.dropna(subset=["total"]).copy()
        return out

    # Fallback for legacy payloads: only global curve exists.
    cols = [c for c in ["time", "cash", "holdings", "total"] if c in portfolio_df.columns]
    if not cols:
        return pd.DataFrame(columns=["time", "cash", "holdings", "total"])
    return portfolio_df[cols].copy()


def calculate_mdd(portfolio_df: pd.DataFrame) -> float:
    if portfolio_df.empty or "total" not in portfolio_df.columns:
        return 0.0
    curve = pd.to_numeric(portfolio_df["total"], errors="coerce").dropna()
    if curve.empty:
        return 0.0
    running_max = curve.cummax()
    drawdown = (curve / running_max - 1.0) * 100.0
    return float(drawdown.min())


# ----------------------------------------------------------------------
# Section 5: HTML 부분 빌더 (조각)
# ----------------------------------------------------------------------

def build_summary_cards(result: Dict[str, Any], mdd: float) -> str:
    cards = []
    mixed_currency = bool(result.get('mixed_currency')) if isinstance(result, dict) else False

    if not mixed_currency:
        cards.extend([
            ("Initial", format_money(result.get("total_init", 0))),
            ("Final", format_money(result.get("total_final_with_unrealized", 0))),
            ("Total Return", format_percent(result.get("total_return", 0))),
            ("Max Drawdown", format_percent(mdd)),
            ("Fees", format_money(result.get("total_fees", 0))),
        ])
    else:
        currencies = result.get("by_currency", {}).get("total_return", {})
        per_account = result.get("per_account", {})
        fees_by_currency = {}
        for info in per_account.values():
            currency = str(info.get("payment_currency", "KRW"))
            fees_by_currency[currency] = fees_by_currency.get(currency, 0.0) + float(
                info.get("total_fees", 0.0)
            )
        cards.extend(
            (f"Return ({currency})", format_percent(value))
            for currency, value in sorted(currencies.items())
        )
        cards.extend(
            (f"Fees ({currency})", format_money_with_ccy(value, currency))
            for currency, value in sorted(fees_by_currency.items())
        )

    cards.extend([
        ("Trades", f"{len(result.get('trades', [])):,}"),
        ("Win Rate", f"{float(result.get('win_rate', 0)):.1f}%"),
        ("Open Positions", str(result.get("open_positions", 0))),
    ])
    return "".join(
        f'<div class="card"><div class="label">{html.escape(k)}</div><div class="value">{html.escape(v)}</div></div>'
        for k, v in cards
    )


def build_currency_table_html(result: Dict[str, Any]) -> str:
    """통화별 합계 테이블 HTML 생성."""
    by_currency = result.get('by_currency', {}) if isinstance(result, dict) else {}
    init_map = by_currency.get('total_init', {}) if isinstance(by_currency, dict) else {}
    if not init_map:
        return '<p>No currency breakdown available.</p>'

    final_map = by_currency.get('total_final_with_unrealized', {})
    unreal_map = by_currency.get('total_unrealized', {})
    ret_map = by_currency.get('total_return', {})
    rows = []
    for ccy in sorted(init_map.keys()):
        rows.append({
            'Currency': ccy,
            'Initial': format_money_with_ccy(init_map.get(ccy, 0), ccy),
            'Final': format_money_with_ccy(final_map.get(ccy, 0), ccy),
            'Unrealized': format_money_with_ccy(unreal_map.get(ccy, 0), ccy),
            'Return': format_percent(ret_map.get(ccy, 0)),
        })

    return pd.DataFrame(rows).to_html(index=False, classes='table', border=0)


def build_account_summary_cards(
    account: str,
    info: Dict[str, Any],
    account_trade_df: pd.DataFrame,
    account_portfolio_df: pd.DataFrame,
    benchmark_info: Optional[Dict[str, Any]] = None,
) -> str:
    ccy = info.get("payment_currency", "KRW")
    mdd = calculate_mdd(account_portfolio_df)
    cards = [
        (f"Initial ({ccy})", format_money_with_ccy(info.get("initial", 0), ccy)),
        (f"Final ({ccy})", format_money_with_ccy(info.get("final", 0), ccy)),
        (f"Return ({ccy})", format_percent(info.get("return", 0))),
        ("Max Drawdown", format_percent(mdd)),
        ("Trades", f"{len(account_trade_df):,}"),
        ("Win Rate", f"{float(info.get('win_rate', 0)):.1f}%"),
        ("Avg Profit", f"{float(info.get('avg_profit', 0)):+.2f}%"),
        ("Fees", format_money_with_ccy(info.get("total_fees", 0), ccy)),
        ("Open Positions", str(info.get("open_positions", 0))),
    ]
    if benchmark_info:
        cards += [
            ("Market Return", format_percent(benchmark_info.get("market_return", 0))),
            ("Strategy Return", format_percent(benchmark_info.get("strategy_return", 0))),
            ("Alpha (vs Market)", format_percent(benchmark_info.get("alpha", 0))),
        ]
    return "".join(
        f'<div class="card"><div class="label">{html.escape(k)}</div><div class="value">{html.escape(v)}</div></div>'
        for k, v in cards
    )


def filter_account_chart_links(chart_links: Iterable[Dict[str, str]], info: Dict[str, Any]) -> Iterable[Dict[str, str]]:
    market = str(info.get("market", ""))
    buy_watch = info.get("buy_watch_tickers", []) or []
    sell_watch = info.get("sell_watch_tickers", []) or []
    tickers = set(str(t) for t in (buy_watch + sell_watch))

    out = []
    for item in chart_links:
        item_market = str(item.get("market", ""))
        item_ticker = str(item.get("ticker", ""))
        if market and item_market != market:
            continue
        if tickers and item_ticker not in tickers:
            continue
        out.append(item)
    return out


def build_benchmark_section_html(benchmark_info: Optional[Dict[str, Any]]) -> str:
    """계좌별 벤치마크 비교 섹션을 작성한다."""
    if not benchmark_info:
        return ""
    ticker_returns = benchmark_info.get("ticker_returns", {})
    missing = benchmark_info.get("missing_tickers", [])
    rows = [
        {"Ticker": t, "Market Return (%)": f"{r:+.2f}%"}
        for t, r in ticker_returns.items()
    ]
    table_html = (
        pd.DataFrame(rows).to_html(index=False, classes="table", border=0)
        if rows
        else "<p>티커 데이터 없음.</p>"
    )
    missing_html = f'<p style="color:#f59e0b">데이터 누락 티커: {html.escape(str(missing))}</p>' if missing else ""
    return f"""
    <h3>📈 시장 벤치마크 비교</h3>
    <div class="cards">
        <div class="card"><div class="label">시장 수익률 (평균)</div><div class="value">{html.escape(format_percent(benchmark_info.get("market_return", 0)))}</div></div>
        <div class="card"><div class="label">전략 수익률</div><div class="value">{html.escape(format_percent(benchmark_info.get("strategy_return", 0)))}</div></div>
        <div class="card"><div class="label">Alpha (초과수익)</div><div class="value">{html.escape(format_percent(benchmark_info.get("alpha", 0)))}</div></div>
    </div>
    {table_html}
    {missing_html}
    """

