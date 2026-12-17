"""HTML 리포트 통합 빌더 + save_backtest_artifacts 진입점 (구 backtest_artifacts.py Section 6~7)."""
from __future__ import annotations

import html
import json
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

import pandas as pd

from .formatters import (
    safe_name,
    ensure_datetime,
    normalize_price_df,
)
from .figures import build_ticker_figure, build_portfolio_figure
from .html_blocks import (
    extract_account_portfolio_df,
    calculate_mdd,
    build_summary_cards,
    build_account_summary_cards,
    filter_account_chart_links,
    build_benchmark_section_html,
)


# ----------------------------------------------------------------------
# Section 6: HTML 리포트 통합 빌더
# ----------------------------------------------------------------------

def _build_report_html(
    *,
    result: Dict[str, Any],
    account_df: pd.DataFrame,
    trade_df: pd.DataFrame,
    portfolio_df: pd.DataFrame,
    chart_links: Iterable[Dict[str, str]],
    created_at: str,
    mdd: float,
    market_comparison: Optional[Dict[str, Any]] = None,
) -> str:
    all_trade_df = pd.DataFrame()
    if not trade_df.empty:
        cols = [c for c in ["time", "account", "market", "ticker", "action", "price", "quantity", "profit_rate", "fee"] if c in trade_df.columns]
        all_trade_df = trade_df[cols].sort_values("time", ascending=False)

    per_account = result.get("per_account", {}) if isinstance(result, dict) else {}
    account_names = [str(name) for name in per_account.keys()]
    per_account_benchmark = (market_comparison or {}).get("per_account", {})

    tab_buttons = []
    tab_panels = []
    for idx, account in enumerate(account_names):
        info = per_account.get(account, {})
        bench = per_account_benchmark.get(account)
        tab_id = f"tab-{idx}-{safe_name(account)}"
        is_active = " active" if idx == 0 else ""
        tab_buttons.append(
            f'<button class="tab-btn{is_active}" data-tab-target="{html.escape(tab_id)}">{html.escape(account)}</button>'
        )

        one_acc_trades = pd.DataFrame()
        if not all_trade_df.empty and "account" in all_trade_df.columns:
            one_acc_trades = all_trade_df[all_trade_df["account"].astype(str) == account]

        one_acc_portfolio_df = extract_account_portfolio_df(portfolio_df, account)
        one_acc_summary_cards = build_account_summary_cards(account, info, one_acc_trades, one_acc_portfolio_df, bench)
        one_acc_portfolio_html = build_portfolio_figure(one_acc_portfolio_df, title=f"{account} Portfolio Equity Curve")
        one_acc_trades_table = one_acc_trades.to_html(index=False, classes="table", border=0) if not one_acc_trades.empty else "<p>No trades for this account.</p>"
        one_acc_benchmark_html = build_benchmark_section_html(bench)

        one_acc_chart_links = filter_account_chart_links(chart_links, info)
        one_acc_links_html = "".join(
            f'<li><a href="{html.escape(item.get("path", ""))}" target="_blank">{html.escape(item.get("title", ""))}</a></li>'
            for item in one_acc_chart_links
        ) or "<li>No ticker chart for this account.</li>"

        tab_panels.append(
            f'''
            <div class="tab-panel{is_active}" id="{html.escape(tab_id)}">
                <h3>{html.escape(account)} Summary</h3>
                <div class="cards">{one_acc_summary_cards}</div>
                {one_acc_benchmark_html}
                <h3>{html.escape(account)} Portfolio</h3>
                {one_acc_portfolio_html}
                <h3>{html.escape(account)} Trades ({len(one_acc_trades)} rows)</h3>
                {one_acc_trades_table}
                <h3>{html.escape(account)} Ticker Charts</h3>
                <ul>{one_acc_links_html}</ul>
            </div>
            '''
        )

    tabs_html = "".join(tab_buttons) if tab_buttons else '<span class="subtle">No account tabs available.</span>'
    panels_html = "".join(tab_panels) if tab_panels else '<p>No account data available.</p>'

    account_table = account_df.to_html(index=False, classes="table", border=0) if not account_df.empty else "<p>No account summary table.</p>"
    global_portfolio_html = (
        "<p>통화가 다른 계좌의 평가액은 합산하지 않습니다. 계좌별 탭에서 확인하세요.</p>"
        if result.get("mixed_currency")
        else build_portfolio_figure(portfolio_df)
    )
    all_links_html = "".join(
        f'<li><a href="{html.escape(item.get("path", ""))}" target="_blank">{html.escape(item.get("title", ""))}</a></li>'
        for item in chart_links
    ) or "<li>No ticker chart generated.</li>"

    return f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
    <meta charset=\"UTF-8\" />
    <title>Backtest Report</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #111827; color: #e5e7eb; }}
        .container {{ max-width: 1400px; margin: 0 auto; padding: 24px; }}
        .subtle {{ color: #9ca3af; }}
        .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 20px 0 28px; }}
        .card {{ background: #1f2937; border-radius: 12px; padding: 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .label {{ color: #9ca3af; font-size: 13px; margin-bottom: 8px; }}
        .value {{ font-size: 22px; font-weight: 700; }}
        .panel {{ background: #1f2937; border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .tab-wrap {{ margin-top: 8px; }}
        .tab-buttons {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
        .tab-btn {{ background: #111827; color: #e5e7eb; border: 1px solid #374151; border-radius: 8px; padding: 8px 12px; cursor: pointer; }}
        .tab-btn.active {{ background: #2563eb; border-color: #2563eb; }}
        .tab-panel {{ display: none; }}
        .tab-panel.active {{ display: block; }}
        .table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
        .table th, .table td {{ padding: 10px 12px; border-bottom: 1px solid #374151; text-align: left; }}
        .table th {{ position: sticky; top: 0; background: #111827; }}
        a {{ color: #93c5fd; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <div class=\"container\">
        <h1>Backtest HTML Report</h1>
        <p class=\"subtle\">Generated at: {html.escape(created_at)}</p>
        <div class="panel">
            <h2>Account Tabs</h2>
            <div class="tab-wrap">
                <div class="tab-buttons">{tabs_html}</div>
                {panels_html}
            </div>
        </div>

        <div class=\"panel\">
            <h2>Overall Summary (All Accounts)</h2>
            <div class="cards">{build_summary_cards(result, mdd)}</div>
            {account_table}
        </div>

        <div class="panel">
            <h2>Overall Portfolio</h2>
            {global_portfolio_html}
        </div>

        <div class=\"panel\">
            <h2>All Ticker Charts</h2>
            <ul>{all_links_html}</ul>
        </div>
    </div>
    <script>
        (function () {{
            const buttons = document.querySelectorAll('.tab-btn');
            const panels = document.querySelectorAll('.tab-panel');
            function activate(targetId) {{
                buttons.forEach(btn => btn.classList.toggle('active', btn.getAttribute('data-tab-target') === targetId));
                panels.forEach(panel => panel.classList.toggle('active', panel.id === targetId));
            }}
            buttons.forEach(btn => {{
                btn.addEventListener('click', function () {{
                    activate(this.getAttribute('data-tab-target'));
                }});
            }});
            if (buttons.length > 0) {{
                activate(buttons[0].getAttribute('data-tab-target'));
            }}
        }})();
    </script>
</body>
</html>
"""


def _build_single_account_report_html(
    *,
    account: str,
    info: Dict[str, Any],
    trade_df: pd.DataFrame,
    portfolio_df: pd.DataFrame,
    chart_links: Iterable[Dict[str, str]],
    created_at: str,
) -> str:
    one_acc_trades = pd.DataFrame()
    if not trade_df.empty and "account" in trade_df.columns:
        one_acc_trades = trade_df[trade_df["account"].astype(str) == account].copy()
        if "time" in one_acc_trades.columns:
            one_acc_trades = one_acc_trades.sort_values("time", ascending=False)

    one_acc_portfolio_df = extract_account_portfolio_df(portfolio_df, account)
    one_acc_summary_cards = build_account_summary_cards(account, info, one_acc_trades, one_acc_portfolio_df)
    one_acc_portfolio_html = build_portfolio_figure(one_acc_portfolio_df, title=f"{account} Portfolio Equity Curve")

    show_cols = [
        c for c in ["time", "market", "ticker", "action", "price", "quantity", "profit_rate", "fee"]
        if c in one_acc_trades.columns
    ]
    one_acc_trades_table = (
        one_acc_trades[show_cols].to_html(index=False, classes="table", border=0)
        if not one_acc_trades.empty
        else "<p>No trades for this account.</p>"
    )

    one_acc_chart_links = filter_account_chart_links(chart_links, info)
    one_acc_links_html = "".join(
        f'<li><a href="{html.escape(item.get("path", ""))}" target="_blank">{html.escape(item.get("title", ""))}</a></li>'
        for item in one_acc_chart_links
    ) or "<li>No ticker chart for this account.</li>"

    return f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
    <meta charset=\"UTF-8\" />
    <title>Backtest Account Report - {html.escape(account)}</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #111827; color: #e5e7eb; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 24px; }}
        .subtle {{ color: #9ca3af; }}
        .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 20px 0 28px; }}
        .card {{ background: #1f2937; border-radius: 12px; padding: 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .label {{ color: #9ca3af; font-size: 13px; margin-bottom: 8px; }}
        .value {{ font-size: 22px; font-weight: 700; }}
        .panel {{ background: #1f2937; border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
        .table th, .table td {{ padding: 10px 12px; border-bottom: 1px solid #374151; text-align: left; }}
        .table th {{ position: sticky; top: 0; background: #111827; }}
        a {{ color: #93c5fd; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <div class=\"container\">
        <h1>Backtest Account Report</h1>
        <h2>{html.escape(account)}</h2>
        <p class=\"subtle\">Generated at: {html.escape(created_at)}</p>

        <div class=\"panel\">
            <h3>Summary</h3>
            <div class=\"cards\">{one_acc_summary_cards}</div>
        </div>

        <div class=\"panel\">
            <h3>Portfolio</h3>
            {one_acc_portfolio_html}
        </div>

        <div class=\"panel\">
            <h3>Trades ({len(one_acc_trades)} rows)</h3>
            {one_acc_trades_table}
        </div>

        <div class=\"panel\">
            <h3>Ticker Charts</h3>
            <ul>{one_acc_links_html}</ul>
        </div>
    </div>
</body>
</html>
"""


# ----------------------------------------------------------------------
# Section 7: 메인 진입점 (외부 export)
# ----------------------------------------------------------------------

def save_backtest_artifacts(
    all_data: Dict[tuple, Any],
    result: Dict[str, Any],
    output_root,
    auto_open: bool = True,
    market_comparison: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Save backtest artifacts as CSV and HTML files.

    Extra feature:
    - Writes `latest_manifest.json` into output_root for quick access to newest report.
    - `market_comparison`: build_market_return_comparison() 반환값을 전달하면
      HTML 리포트 각 계좌 탭에 시장 대비 수익률 비교가 함께 표시된다.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    root = Path(output_root) / f"backtest_{timestamp}"
    prices_dir = root / "prices"
    charts_dir = root / "charts"
    root.mkdir(parents=True, exist_ok=True)
    prices_dir.mkdir(exist_ok=True)
    charts_dir.mkdir(exist_ok=True)

    trade_df = ensure_datetime(pd.DataFrame(result.get("trades", [])), "time")
    portfolio_df = ensure_datetime(pd.DataFrame(result.get("portfolio_history", [])), "time")
    account_df = pd.DataFrame([{"account": name, **info} for name, info in result.get("per_account", {}).items()])

    trades_csv = root / "trades.csv"
    portfolio_csv = root / "portfolio_history.csv"
    account_csv = root / "account_summary.csv"
    summary_json = root / "summary.json"

    if not trade_df.empty:
        trade_df.to_csv(trades_csv, index=False, encoding="utf-8-sig")
    if not portfolio_df.empty:
        portfolio_df.to_csv(portfolio_csv, index=False, encoding="utf-8-sig")
    if not account_df.empty:
        account_df.to_csv(account_csv, index=False, encoding="utf-8-sig")

    summary_payload = {
        "created_at": timestamp,
        "summary": {
            k: v
            for k, v in result.items()
            if k not in {"trades", "portfolio_history", "per_account", "_engine_state"}
        },
    }
    with open(summary_json, "w", encoding="utf-8") as fp:
        json.dump(summary_payload, fp, ensure_ascii=False, indent=2, default=str)

    chart_links = []
    for (market, ticker), df in sorted(all_data.items(), key=lambda x: (x[0][0], x[0][1])):
        price_df = normalize_price_df(df)
        price_df.to_csv(prices_dir / f"{safe_name(market)}_{safe_name(ticker)}.csv", index=False, encoding="utf-8-sig")

        ticker_trade_df: Optional[pd.DataFrame] = None
        if not trade_df.empty:
            mask = (trade_df["market"] == market) & (trade_df["ticker"] == ticker)
            ticker_trade_df = ensure_datetime(pd.DataFrame(trade_df.loc[mask, :].copy()), "time")

        title = f"{market} / {ticker}"
        fig = build_ticker_figure(price_df, ticker_trade_df, title)
        chart_file = charts_dir / f"{safe_name(market)}_{safe_name(ticker)}.html"
        fig.write_html(str(chart_file), include_plotlyjs="cdn")
        chart_links.append({
            "title": title,
            "path": f"charts/{chart_file.name}",
            "market": market,
            "ticker": ticker,
        })

    mixed_currency = bool(result.get("mixed_currency"))
    mdd = calculate_mdd(portfolio_df)
    report_html = _build_report_html(
        result=result,
        account_df=account_df,
        trade_df=trade_df,
        portfolio_df=portfolio_df,
        chart_links=chart_links,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        mdd=mdd,
        market_comparison=market_comparison,
    )
    report_path = root / "report.html"
    report_path.write_text(report_html, encoding="utf-8")

    per_account_report_html: Dict[str, str] = {}
    for account_name, info in result.get("per_account", {}).items():
        account_report_html = _build_single_account_report_html(
            account=str(account_name),
            info=info,
            trade_df=trade_df,
            portfolio_df=portfolio_df,
            chart_links=chart_links,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        account_report_path = root / f"report_account_{safe_name(account_name)}.html"
        account_report_path.write_text(account_report_html, encoding="utf-8")
        per_account_report_html[str(account_name)] = str(account_report_path.resolve())

    output = {
        "output_dir": str(root.resolve()),
        "report_html": str(report_path.resolve()),
        "per_account_report_html": per_account_report_html,
        "trades_csv": str(trades_csv.resolve()) if not trade_df.empty else "",
        "portfolio_csv": str(portfolio_csv.resolve()) if not portfolio_df.empty else "",
        "account_csv": str(account_csv.resolve()) if not account_df.empty else "",
    }

    latest_manifest = {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "latest_run_dir": output["output_dir"],
        "report_html": output["report_html"],
        "trades_csv": output["trades_csv"],
        "portfolio_csv": output["portfolio_csv"],
        "account_csv": output["account_csv"],
        "per_account_report_html": output["per_account_report_html"],
        "metrics": {
            "total_return": result.get("total_return", 0),
            "total_return_by_currency": result.get("by_currency", {}).get("total_return", {}),
            "win_rate": result.get("win_rate", 0),
            "total_fees": result.get("total_fees", 0),
            "max_drawdown": None if mixed_currency else mdd,
            "mixed_currency": mixed_currency,
        },
        "market_comparison": market_comparison or {},
    }
    latest_manifest_path = Path(output_root) / "latest_manifest.json"
    with open(latest_manifest_path, "w", encoding="utf-8") as fp:
        json.dump(latest_manifest, fp, ensure_ascii=False, indent=2, default=str)
    output["latest_manifest"] = str(latest_manifest_path.resolve())

    if auto_open:
        webbrowser.open(f"file://{report_path.resolve()}")

    return output

