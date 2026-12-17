"""Ensure fixed-ratio reports do not combine account currencies."""
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from j3_infrastructure.analysis_tools.step02_analyze import analyze_performance, analyze_risk
from j3_infrastructure.back_test_method.artifacts.html_blocks import build_summary_cards
from j3_infrastructure.back_test_method.console_summary import print_account_summary
from j3_infrastructure.back_test_method.artifacts.report_builder import _build_report_html


def test_mixed_currency_performance_reports_currency_scoped_values(capsys):
    accounts = pd.DataFrame([
        {
            "account": "krw_account",
            "payment_currency": "KRW",
            "initial": 1_000.0,
            "final": 1_100.0,
            "return": 10.0,
            "trades": 2,
            "win_rate": 50.0,
            "total_fees": 10.0,
        },
        {
            "account": "usd_account",
            "payment_currency": "USD",
            "initial": 100.0,
            "final": 90.0,
            "return": -10.0,
            "trades": 2,
            "win_rate": 50.0,
            "total_fees": 1.0,
        },
    ])
    portfolio = pd.DataFrame({
        "time": ["2026-01-01", "2026-01-02"],
        "total": [1_100.0, 1_190.0],
    })
    manifest = {
        "metrics": {
            "total_return": 999.0,
            "max_drawdown": -50.0,
            "total_fees": 11.0,
            "total_return_by_currency": {"KRW": 10.0, "USD": -10.0},
        }
    }

    performance = analyze_performance(portfolio, pd.DataFrame(), accounts, manifest)
    output = capsys.readouterr().out

    assert "total_return" not in performance
    assert "max_drawdown" not in performance
    assert "total_fees" not in performance
    assert performance["total_return_by_currency"] == {"KRW": 10.0, "USD": -10.0}
    assert performance["total_fees_by_currency"] == {"KRW": 10.0, "USD": 1.0}
    assert "1,000.00 KRW" in output
    assert "100.00 USD" in output
    assert "통화가 다른 계좌" in output


def test_mixed_currency_risk_uses_each_account_equity_curve(capsys):
    accounts = pd.DataFrame([
        {"account": "krw_account", "payment_currency": "KRW", "initial": 100.0},
        {"account": "usd_account", "payment_currency": "USD", "initial": 200.0},
    ])
    portfolio = pd.DataFrame({
        "time": ["2026-01-01", "2026-01-02", "2026-01-03"],
        "total": [300.0, 310.0, 285.0],
        "per_account_total": [
            "{'krw_account': 100.0, 'usd_account': 200.0}",
            "{'krw_account': 90.0, 'usd_account': 220.0}",
            "{'krw_account': 105.0, 'usd_account': 180.0}",
        ],
    })

    risk = analyze_risk(portfolio, pd.DataFrame(), accounts)
    output = capsys.readouterr().out

    assert set(risk["per_account"]) == {"krw_account", "usd_account"}
    assert risk["per_account"]["krw_account"]["mdd_pct"] == 10.0
    assert risk["per_account"]["usd_account"]["mdd_pct"] > 0
    assert "KRW" in output and "USD" in output


def test_mixed_currency_backtest_summary_omits_invalid_global_amounts():
    summary = build_summary_cards({
        "mixed_currency": True,
        "by_currency": {"total_return": {"KRW": 10.0, "USD": -5.0}},
        "per_account": {
            "krw_account": {"payment_currency": "KRW", "total_fees": 10.0},
            "usd_account": {"payment_currency": "USD", "total_fees": 1.0},
        },
        "trades": [],
        "win_rate": 50.0,
        "open_positions": 0,
    }, mdd=30.0)

    assert "Return (KRW)" in summary and "Return (USD)" in summary
    assert "Fees (KRW)" in summary and "Fees (USD)" in summary
    assert "Max Drawdown" not in summary
    assert "Total Return" not in summary


def test_console_summary_does_not_add_fees_across_currencies(capsys):
    print_account_summary({
        "per_account": {
            "krw_account": {
                "initial": 100.0, "final": 110.0, "return": 10.0,
                "trades": 1, "win_rate": 100.0, "payment_currency": "KRW",
                "total_fees": 10.0,
            },
            "usd_account": {
                "initial": 100.0, "final": 90.0, "return": -10.0,
                "trades": 1, "win_rate": 0.0, "payment_currency": "USD",
                "total_fees": 1.0,
            },
        },
        "trades": [],
        "mixed_currency": True,
    })

    output = capsys.readouterr().out
    assert "총 수수료 (KRW): 10.00" in output
    assert "총 수수료 (USD): 1.00" in output
    assert "원시합" not in output


def test_mixed_currency_report_hides_global_equity_curve():
    html = _build_report_html(
        result={"mixed_currency": True, "by_currency": {}, "per_account": {}, "trades": []},
        account_df=pd.DataFrame(),
        trade_df=pd.DataFrame(),
        portfolio_df=pd.DataFrame({"time": ["2026-01-01"], "total": [100.0]}),
        chart_links=[],
        created_at="2026-01-01",
        mdd=0.0,
    )

    assert "통화가 다른 계좌의 평가액은 합산하지 않습니다" in html
    assert "plotly-graph-div" not in html





