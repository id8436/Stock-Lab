"""
백테스트 결과 분석 실행

백테스트 결과(portfolio_history.csv, trades.csv)를 읽어서
성과 지표 · 리스크 지표를 계산하고 콘솔과 HTML로 출력합니다.

실행 방법:
    python -m j3_infrastructure.analysis_tools.step02_analyze
"""
from __future__ import annotations

import ast
import json
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Optional
import sys

import pandas as pd

# 프로젝트 루트 경로 추가
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))

from j3_infrastructure.analysis_tools import step01_config as config
from j3_infrastructure.analysis_tools.risk_analysis import RiskAnalyzer


# ─────────────────────────────────────────────────────────────────────
# 데이터 로드
# ─────────────────────────────────────────────────────────────────────

def _load_manifest() -> dict | None:
    """latest_manifest.json 로드"""
    path = Path(config.MANIFEST_PATH)
    if not path.exists():
        print(f"⚠️  manifest 파일을 찾을 수 없습니다: {path}")
        return None
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_backtest_results():
    """
    설정에 따라 백테스트 결과 DataFrame들을 로드한다.

    Returns:
        portfolio_df : 포트폴리오 이력 (time, total, holdings, cash)
        trade_df     : 거래 내역 (time, action, price, profit_rate, fee, ...)
        account_df   : 계좌별 요약 (account, initial, final, return, ...)
        manifest     : manifest dict (없으면 None)
    """
    portfolio_df = trade_df = account_df = manifest = None

    if config.USE_LATEST_MANIFEST:
        manifest = _load_manifest()
        if manifest is None:
            print("ℹ️  MANIFEST_PATH를 설정하거나 USE_LATEST_MANIFEST=False로 바꾸세요.")
            return None, None, None, None

        def _read(key: str) -> Optional[pd.DataFrame]:
            p = manifest.get(key, '')
            if p and Path(p).exists():
                return pd.read_csv(p)
            return None

        portfolio_df = _read('portfolio_csv')
        trade_df     = _read('trades_csv')
        account_df   = _read('account_csv')
    else:
        if not config.BACKTEST_RESULT_CSV:
            print("⚠️  BACKTEST_RESULT_CSV가 설정되지 않았습니다.")
            return None, None, None, None
        portfolio_df = pd.read_csv(config.BACKTEST_RESULT_CSV)
        if config.TRADE_LOG_CSV:
            trade_df = pd.read_csv(config.TRADE_LOG_CSV)

    return portfolio_df, trade_df, account_df, manifest


def _parse_mapping(value):
    """Parse mappings serialized to CSV while accepting already-loaded dicts."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _account_portfolio_curve(portfolio_df: pd.DataFrame, account: str) -> pd.DataFrame:
    """Extract an account's own-currency equity curve from portfolio snapshots."""
    if portfolio_df is None or portfolio_df.empty or "per_account_total" not in portfolio_df:
        return pd.DataFrame(columns=["time", "total"])
    values = portfolio_df["per_account_total"].map(lambda raw: _parse_mapping(raw).get(account))
    curve = pd.DataFrame({"time": portfolio_df.get("time"), "total": values})
    curve["total"] = pd.to_numeric(curve["total"], errors="coerce")
    return curve.dropna(subset=["total"]).reset_index(drop=True)


# ───────────────────────────────────────────────────────────���─────────
# 성과 분석
# ─────────────────────────────────────────────────────────────────────

def analyze_performance(portfolio_df: pd.DataFrame, trade_df: pd.DataFrame,
                        account_df: pd.DataFrame, manifest: dict | None) -> dict:
    """성과 지표 계산 및 출력"""
    print("\n📊 성과 리포트")
    print("─" * 60)

    perf = {}
    currencies = (
        set(account_df["payment_currency"].dropna().astype(str))
        if account_df is not None and not account_df.empty and "payment_currency" in account_df
        else set()
    )
    mixed_currency = len(currencies) > 1
    perf["mixed_currency"] = mixed_currency
    if mixed_currency and {"payment_currency", "initial", "final"}.issubset(account_df.columns):
        currency_returns = {}
        for currency, group in account_df.groupby("payment_currency"):
            initial = pd.to_numeric(group["initial"], errors="coerce").sum()
            final = pd.to_numeric(group["final"], errors="coerce").sum()
            currency_returns[str(currency)] = (final / initial - 1.0) * 100.0 if initial else 0.0
        perf["total_return_by_currency"] = currency_returns

    # ── 기 계산된 메트릭(manifest에서 가져오기) ──
    if manifest and 'metrics' in manifest:
        m = manifest['metrics']
        if not mixed_currency:
            perf['total_return'] = m.get('total_return', 0)
            perf['max_drawdown'] = m.get('max_drawdown', 0)
        else:
            perf['total_return_by_currency'] = m.get('total_return_by_currency', {})
        perf['win_rate']      = m.get('win_rate', 0)
        if not mixed_currency:
            perf['total_fees'] = m.get('total_fees', 0)

    # ── 거래 수준 지표 ──
    if trade_df is not None and not trade_df.empty:
        sells = trade_df[trade_df['action'] == 'SELL'] if 'action' in trade_df.columns else pd.DataFrame()
        buys  = trade_df[trade_df['action'] == 'BUY']  if 'action' in trade_df.columns else pd.DataFrame()

        perf['total_trades']  = len(trade_df)
        perf['buy_count']     = len(buys)
        perf['sell_count']    = len(sells)

        if not sells.empty and 'profit_rate' in sells.columns:
            pr = pd.to_numeric(sells['profit_rate'], errors='coerce').dropna()
            wins   = pr[pr > 0]
            losses = pr[pr <= 0]
            perf.setdefault('win_rate', (len(wins) / len(pr) * 100) if len(pr) else 0)
            perf['avg_profit']     = float(wins.mean())   if not wins.empty   else 0.0
            perf['avg_loss']       = float(losses.mean()) if not losses.empty else 0.0
            perf['profit_factor']  = (
                abs(wins.sum() / losses.sum()) if not losses.empty and losses.sum() != 0 else float('inf')
            )
            perf['max_single_profit'] = float(pr.max())
            perf['max_single_loss']   = float(pr.min())

        if 'fee' in trade_df.columns and not mixed_currency:
            perf.setdefault('total_fees', float(pd.to_numeric(trade_df['fee'], errors='coerce').sum()))

    # ── 포트폴리오 수준 지표 ──
    if not mixed_currency and portfolio_df is not None and not portfolio_df.empty and 'total' in portfolio_df.columns:
        total = pd.to_numeric(portfolio_df['total'], errors='coerce').dropna()
        if len(total) >= 2:
            perf['initial_asset'] = float(total.iloc[0])
            perf['final_asset']   = float(total.iloc[-1])
            perf.setdefault('total_return', (total.iloc[-1] / total.iloc[0] - 1) * 100)

    # ── 계좌별 요약 출력 ──
    if account_df is not None and not account_df.empty:
        print("\n  [계좌별 요약]")
        for _, row in account_df.iterrows():
            name = row.get('account', '-')
            init = row.get('initial', 0)
            final = row.get('final', 0)
            ret  = row.get('return', 0)
            trades_n = row.get('trades', '-')
            wr = row.get('win_rate', 0)
            currency = str(row.get('payment_currency', 'KRW'))
            print(f"    [{name}]  {init:>12,.2f} {currency} → {final:>12,.2f} {currency}  ({ret:+.2f}%)"
                  f"  거래 {trades_n}건  승률 {wr:.1f}%")

    # ── 콘솔 요약 ──
    print()
    _fmt = lambda v, pct=False: (f"{v:+.2f}%" if pct else f"{v:,.0f}원") if isinstance(v, (int, float)) else str(v)
    labels = [
        ("총 수익률",          perf.get('total_return', '-'), True),
        ("최대 낙폭(MDD)",     perf.get('max_drawdown', '-'), True),
        ("전체 거래",          perf.get('total_trades', '-'), False),
        ("승률",               perf.get('win_rate', '-'),     True),
        ("손익비",             perf.get('profit_factor', '-'), False),
        ("평균 수익",          perf.get('avg_profit', '-'),   True),
        ("평균 손실",          perf.get('avg_loss', '-'),     True),
        ("총 수수료",          perf.get('total_fees', '-'),   False),
    ]
    for label, val, is_pct in labels:
        if val == '-' or val is None:
            continue
        try:
            display = f"{float(val):+.2f}%" if is_pct else f"{float(val):,.2f}"
        except (TypeError, ValueError):
            display = str(val)
        print(f"  {label:<16}: {display}")

    if mixed_currency:
        print("  참고: 통화가 다른 계좌의 금액·수익률·리스크는 합산하지 않았습니다.")
        returns_by_currency = perf.get('total_return_by_currency', {})
        for currency, value in returns_by_currency.items():
            print(f"  {currency} 수익률      : {float(value):+.2f}%")
        if account_df is not None and not account_df.empty and 'total_fees' in account_df:
            fees_by_currency = account_df.groupby('payment_currency')['total_fees'].sum()
            perf['total_fees_by_currency'] = fees_by_currency.to_dict()
            for currency, value in fees_by_currency.items():
                print(f"  {currency} 수수료      : {float(value):,.2f}")

    return perf


# ─────────────────────────────────────────────────────────────────────
# 리스크 분석
# ──────────────────────────────────────────────────────���──────────────

def analyze_risk(
    portfolio_df: pd.DataFrame,
    trade_df: pd.DataFrame,
    account_df: pd.DataFrame = None,
) -> dict:
    """리스크 분석 (RiskAnalyzer 위임)"""
    if portfolio_df is None or portfolio_df.empty:
        print("⚠️  포트폴리오 데이터가 없어 리스크 분석을 건너뜁니다.")
        return {}
    if (
        account_df is not None
        and not account_df.empty
        and "payment_currency" in account_df
        and account_df["payment_currency"].dropna().astype(str).nunique() > 1
    ):
        per_account = {}
        for _, row in account_df.iterrows():
            account = str(row.get("account", ""))
            currency = str(row.get("payment_currency", "KRW"))
            curve = _account_portfolio_curve(portfolio_df, account)
            if curve.empty:
                continue
            account_trades = (
                trade_df[trade_df["account"].astype(str) == account]
                if trade_df is not None and not trade_df.empty and "account" in trade_df
                else pd.DataFrame()
            )
            print(f"\n[계좌별 리스크: {account} ({currency})]")
            per_account[account] = RiskAnalyzer(
                portfolio_df=curve,
                trades_df=account_trades,
                payment_currency=currency,
            ).analyze()
        return {"per_account": per_account}
    currency = "KRW"
    if account_df is not None and not account_df.empty and "payment_currency" in account_df:
        configured_currencies = account_df["payment_currency"].dropna().astype(str).unique()
        if len(configured_currencies) == 1:
            currency = configured_currencies[0]
    analyzer = RiskAnalyzer(
        portfolio_df=portfolio_df,
        trades_df=trade_df,
        payment_currency=currency,
    )
    return analyzer.analyze()


# ─────────────────────────────────────────────────────────────────────
# 거래 분석
# ─────────────────────────────────────────────────────────────────────

def analyze_trades(trade_df: pd.DataFrame) -> dict:
    """거래 패턴 분석"""
    if trade_df is None or trade_df.empty:
        return {}

    print("\n💼 거래 분석")
    print("─" * 60)

    stats: dict = {}

    if 'action' in trade_df.columns:
        sells = trade_df[trade_df['action'] == 'SELL']
        buys  = trade_df[trade_df['action'] == 'BUY']
        stats['buy_count']  = len(buys)
        stats['sell_count'] = len(sells)

        if not sells.empty and 'profit_rate' in sells.columns:
            pr = pd.to_numeric(sells['profit_rate'], errors='coerce').dropna()
            stats['win_count']  = int((pr > 0).sum())
            stats['loss_count'] = int((pr <= 0).sum())
            stats['best_trade'] = float(pr.max()) if not pr.empty else 0
            stats['worst_trade']= float(pr.min()) if not pr.empty else 0

    if 'account' in trade_df.columns:
        print("\n  [계좌별 거래 횟수]")
        for acc, grp in trade_df.groupby('account'):
            sells_n = len(grp[grp['action'] == 'SELL']) if 'action' in grp.columns else '-'
            print(f"    {acc}: 전체 {len(grp)}건  (매도 {sells_n}건)")

    if 'ticker' in trade_df.columns:
        print("\n  [종목별 거래 횟수 Top 10]")
        top = trade_df['ticker'].value_counts().head(10)
        for ticker, cnt in top.items():
            print(f"    {ticker}: {cnt}건")

    for k, v in stats.items():
        try:
            display = f"{float(v):+.2f}%" if 'rate' in k or 'trade' in k else f"{v}"
        except (TypeError, ValueError):
            display = str(v)
        print(f"  {k:<20}: {display}")

    return stats


# ────────────────────────────────────��────────────────────────────────
# HTML 리포트 저장
# ─────────────────────────────────────────────────────────────────────

def save_html_report(perf: dict, risk: dict, trade_stats: dict,
                     manifest: dict | None, output_dir: Path) -> Path:
    """분석 결과를 단순 HTML 파일로 저장한다."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"analysis_{timestamp}.html"

    def _row(label: str, value) -> str:
        if value is None:
            return ''
        try:
            v = float(value)
            if 'return' in label.lower() or 'rate' in label.lower() or 'mdd' in label.lower() \
                    or 'drawdown' in label.lower() or 'profit' in label.lower() \
                    or 'loss' in label.lower() or 'win' in label.lower() or 'sharpe' in label.lower() \
                    or 'sortino' in label.lower() or 'volatility' in label.lower():
                color = 'color:#10b981' if v > 0 else ('color:#ef4444' if v < 0 else '')
                display = f"<span style='{color}'>{v:+.2f}%</span>" if '%' in label else \
                          f"<span style='{color}'>{v:.3f}</span>"
            else:
                display = f"{v:,.0f}"
        except (TypeError, ValueError):
            display = str(value)
        return f"<tr><td>{label}</td><td>{display}</td></tr>"

    created_at = manifest.get('created_at', '-') if manifest else '-'
    backtest_dir = manifest.get('latest_run_dir', '-') if manifest else '-'
    report_link = manifest.get('report_html', '') if manifest else ''
    report_link_html = (f'<a href="file:///{report_link}" target="_blank">백테스트 리포트 열기</a>'
                        if report_link else '')

    perf_rows = ''.join([
        _row("총 수익률 (%)",       perf.get('total_return')),
        _row("최대 낙폭 MDD (%)",   perf.get('max_drawdown')),
        _row("초기 자산",             perf.get('initial_asset')),
        _row("최종 자산",             perf.get('final_asset')),
        _row("통화별 수익률",         perf.get('total_return_by_currency')),
        _row("전체 거래",            perf.get('total_trades')),
        _row("승률 (%)",             perf.get('win_rate')),
        _row("손익비",               perf.get('profit_factor')),
        _row("평균 수익 (%)",        perf.get('avg_profit')),
        _row("평균 손실 (%)",        perf.get('avg_loss')),
        _row("최대 단일 수익 (%)",   perf.get('max_single_profit')),
        _row("최대 단일 손실 (%)",   perf.get('max_single_loss')),
        _row("총 수수료",             perf.get('total_fees')),
        _row("통화별 수수료",         perf.get('total_fees_by_currency')),
    ])

    risk_rows = ''.join([
        _row("MDD (%)",              risk.get('mdd_pct')),
        _row("샤프 비율",            risk.get('sharpe')),
        _row("소티노 비율",          risk.get('sortino')),
        _row("변동성 (%)",           risk.get('volatility')),
        _row("최대 연속 손실 (회)",  risk.get('max_consecutive_losses')),
        _row("리스크 등급",          risk.get('risk_grade')),
        _row("계좌별 리스크",        risk.get('per_account')),
    ])

    trade_rows = ''.join([
        _row("매수 횟수",  trade_stats.get('buy_count')),
        _row("매도 횟수",  trade_stats.get('sell_count')),
        _row("수익 거래",  trade_stats.get('win_count')),
        _row("손실 거래",  trade_stats.get('loss_count')),
        _row("최고 거래 (%)", trade_stats.get('best_trade')),
        _row("최악 거래 (%)", trade_stats.get('worst_trade')),
    ])

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8"/>
  <title>백테스트 분석 리포트</title>
  <style>
    body {{ font-family:'Segoe UI',Arial,sans-serif; background:#111827; color:#e5e7eb; margin:0; padding:24px; }}
    h1   {{ color:#93c5fd; }}
    h2   {{ color:#a78bfa; border-bottom:1px solid #374151; padding-bottom:6px; }}
    .meta{{ color:#9ca3af; font-size:13px; margin-bottom:24px; }}
    .grid{{ display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:20px; }}
    .card{{ background:#1f2937; border-radius:10px; padding:20px; }}
    table{{ width:100%; border-collapse:collapse; }}
    td   {{ padding:8px 12px; border-bottom:1px solid #374151; }}
    td:first-child{{ color:#9ca3af; width:55%; }}
    a    {{ color:#60a5fa; }}
  </style>
</head>
<body>
  <h1>📊 백테스트 분석 리포트</h1>
  <div class="meta">
    생성일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} &nbsp;|&nbsp;
    백테스트 실행일시: {created_at} &nbsp;|&nbsp;
    결과 폴더: {backtest_dir}<br/>
    {report_link_html}
  </div>

  <div class="grid">
    <div class="card">
      <h2>📈 성과 지표</h2>
      <table>{perf_rows}</table>
    </div>
    <div class="card">
      <h2>⚠️ 리스크 지표</h2>
      <table>{risk_rows}</table>
    </div>
    <div class="card">
      <h2>💼 거래 통계</h2>
      <table>{trade_rows}</table>
    </div>
  </div>
</body>
</html>"""

    path.write_text(html, encoding='utf-8')
    print(f"\n✅ HTML 리포트 저장: {path}")
    return path


# ─────────────────────────────────────────────────────────────────────
# 메인
# ─────────────────────────────────────────────────────────────────────

def main(*, manifest_path=None, output_dir=None, config_module=None):
    global config
    if config_module is not None:
        config = config_module
    print("\n" + "=" * 80)
    print("📊 백테스트 결과 분석")
    print("=" * 80 + "\n")

    if manifest_path is not None:
        config.MANIFEST_PATH = Path(manifest_path)
    if output_dir is not None:
        config.OUTPUT_DIR = Path(output_dir)

    portfolio_df, trade_df, account_df, manifest = load_backtest_results()

    if portfolio_df is None and trade_df is None:
        print("❌ 분석할 데이터가 없습니다.")
        return

    if portfolio_df is not None:
        print(f"✅ 포트폴리오 이력: {len(portfolio_df):,}행")
    if trade_df is not None:
        print(f"✅ 거래 내역: {len(trade_df):,}건")
    if account_df is not None:
        print(f"✅ 계좌 요약: {len(account_df)}개 계좌")

    analysis: dict = {}

    if config.GENERATE_PERFORMANCE_REPORT:
        analysis['performance'] = analyze_performance(portfolio_df, trade_df, account_df, manifest)

    if config.GENERATE_RISK_ANALYSIS:
        analysis['risk'] = analyze_risk(portfolio_df, trade_df, account_df)

    if config.GENERATE_TRADE_ANALYSIS and trade_df is not None:
        analysis['trade'] = analyze_trades(trade_df)

    # HTML 저장
    report_path = save_html_report(
        perf=analysis.get('performance', {}),
        risk=analysis.get('risk', {}),
        trade_stats=analysis.get('trade', {}),
        manifest=manifest,
        output_dir=Path(config.OUTPUT_DIR),
    )

    if config.AUTO_OPEN and report_path.exists():
        webbrowser.open(f"file:///{report_path.resolve()}")

    print("\n" + "=" * 80)
    print("✅ 분석 완료")
    print("=" * 80)


if __name__ == "__main__":
    main()
