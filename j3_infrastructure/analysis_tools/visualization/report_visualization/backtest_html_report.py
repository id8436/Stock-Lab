"""
백테스트 결과를 HTML/CSV 아티팩트로 저장하는 유틸리티.

- 요약 리포트 HTML
- 종목별 캔들 차트 HTML
- trades / portfolio_history / account_summary CSV
"""
from __future__ import annotations

import html
import json
import re
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


BUY_MARKER = dict(color='lime', size=11, symbol='triangle-up')
SELL_MARKER = dict(color='red', size=11, symbol='triangle-down')


def _safe_name(text: str) -> str:
    return re.sub(r'[^0-9A-Za-z._-]+', '_', str(text)).strip('_') or 'item'


def _format_currency(value: Any) -> str:
    try:
        return f"{float(value):,.0f}원"
    except Exception:
        return str(value)


def _format_percent(value: Any) -> str:
    try:
        return f"{float(value):+.2f}%"
    except Exception:
        return str(value)


def _ensure_datetime_series(df: pd.DataFrame, column: str = 'time') -> pd.DataFrame:
    if column in df.columns and not df.empty:
        df = df.copy()
        df[column] = pd.to_datetime(df[column])
        df = df.sort_values(column)
    return df


def _normalize_price_df(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized.index = pd.to_datetime(normalized.index)
    normalized = normalized.sort_index()
    normalized = normalized.reset_index().rename(columns={'index': 'Time'})

    rename_map = {}
    for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
        if col not in normalized.columns and col.lower() in normalized.columns:
            rename_map[col.lower()] = col
    if rename_map:
        normalized = normalized.rename(columns=rename_map)

    if 'Volume' not in normalized.columns:
        normalized['Volume'] = 0

    return normalized


def _build_ticker_figure(price_df: pd.DataFrame, trade_df: Optional[pd.DataFrame], title: str) -> go.Figure:
    has_volume = 'Volume' in price_df.columns
    fig = make_subplots(
        rows=2 if has_volume else 1,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.72, 0.28] if has_volume else [1.0],
        subplot_titles=(title, 'Volume') if has_volume else (title,),
    )

    fig.add_trace(
        go.Candlestick(
            x=price_df['Time'],
            open=price_df['Open'],
            high=price_df['High'],
            low=price_df['Low'],
            close=price_df['Close'],
            name='Price',
        ),
        row=1,
        col=1,
    )

    if trade_df is not None and not trade_df.empty:
        buy_df = trade_df[trade_df['action'] == 'BUY']
        sell_df = trade_df[trade_df['action'] == 'SELL']

        if not buy_df.empty:
            fig.add_trace(
                go.Scatter(
                    x=buy_df['time'],
                    y=buy_df['price'],
                    mode='markers',
                    name='Buy',
                    marker=BUY_MARKER,
                    text=buy_df['account'],
                    hovertemplate='매수<br>%{x}<br>가격 %{y:,.2f}<br>계좌 %{text}<extra></extra>',
                ),
                row=1,
                col=1,
            )

        if not sell_df.empty:
            custom_data = sell_df[['account', 'profit_rate']] if 'profit_rate' in sell_df.columns else sell_df[['account']]
            hover = '매도<br>%{x}<br>가격 %{y:,.2f}<br>계좌 %{customdata[0]}'
            if 'profit_rate' in sell_df.columns:
                hover += '<br>수익률 %{customdata[1]:+.2f}%'
            hover += '<extra></extra>'
            fig.add_trace(
                go.Scatter(
                    x=sell_df['time'],
                    y=sell_df['price'],
                    mode='markers',
                    name='Sell',
                    marker=SELL_MARKER,
                    customdata=custom_data,
                    hovertemplate=hover,
                ),
                row=1,
                col=1,
            )

    if has_volume:
        colors = [
            '#2ca02c' if close >= open_ else '#d62728'
            for open_, close in zip(price_df['Open'], price_df['Close'])
        ]
        fig.add_trace(
            go.Bar(
                x=price_df['Time'],
                y=price_df['Volume'],
                name='Volume',
                marker=dict(color=colors),
                showlegend=False,
            ),
            row=2,
            col=1,
        )

    fig.update_layout(
        title=title,
        template='plotly_dark',
        height=900 if has_volume else 700,
        xaxis_rangeslider_visible=False,
        hovermode='x unified',
    )
    return fig


def _build_portfolio_figure(portfolio_df: pd.DataFrame) -> str:
    if portfolio_df.empty:
        return '<p>포트폴리오 기록이 없습니다.</p>'

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=portfolio_df['time'],
        y=portfolio_df['total'],
        mode='lines',
        name='총 자산',
        line=dict(color='#4caf50', width=2),
    ))

    if 'holdings' in portfolio_df.columns:
        fig.add_trace(go.Scatter(
            x=portfolio_df['time'],
            y=portfolio_df['holdings'],
            mode='lines',
            name='보유 종목 가치',
            line=dict(color='#ffa726', width=1),
        ))

    total_cash = None
    if 'cash' in portfolio_df.columns:
        try:
            total_cash = portfolio_df['cash'].apply(lambda x: sum((x or {}).values()) if isinstance(x, dict) else None)
        except Exception:
            total_cash = None
    if total_cash is not None and total_cash.notna().any():
        fig.add_trace(go.Scatter(
            x=portfolio_df['time'],
            y=total_cash,
            mode='lines',
            name='현금',
            line=dict(color='#42a5f5', width=1),
        ))

    fig.update_layout(
        title='전체 포트폴리오 자산 추이',
        template='plotly_dark',
        height=460,
        hovermode='x unified',
        xaxis_title='시간',
        yaxis_title='자산',
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def _color_class(value: float) -> str:
    """수익률 등 숫자에 색상 클래스 반환."""
    if value > 0:
        return 'positive'
    if value < 0:
        return 'negative'
    return ''


def _summary_cards(result: Dict[str, Any]) -> str:
    ret = float(result.get('total_return', 0))
    ret_class = _color_class(ret)
    cards = [
        ('초기 자산', _format_currency(result.get('total_init', 0)), ''),
        ('최종 자산', _format_currency(result.get('total_final_with_unrealized', 0)), ret_class),
        ('총 수익률', _format_percent(ret), ret_class),
        ('총 거래 수', f"{len(result.get('trades', [])):,}건", ''),
        ('승률', f"{float(result.get('win_rate', 0)):.1f}%", ''),
        ('평균 수익', f"{float(result.get('avg_profit', 0)):+.2f}%", _color_class(float(result.get('avg_profit', 0)))),
        ('총 수수료', _format_currency(result.get('total_fees', 0)), ''),
        ('미청산 포지션', f"{result.get('open_positions', 0)}건", ''),
        ('window_size', str(result.get('window_size', '-')), ''),
    ]
    return ''.join(
        f'<div class="card"><div class="label">{html.escape(label)}</div>'
        f'<div class="value {cls}">{html.escape(value)}</div></div>'
        for label, value, cls in cards
    )


def _account_summary_cards(name: str, info: Dict[str, Any]) -> str:
    ccy = info.get('payment_currency', 'KRW')
    init = float(info.get('initial', 0))
    final = float(info.get('final', 0))
    ret = float(info.get('return', 0))
    fees = float(info.get('total_fees', 0))
    win_rate = float(info.get('win_rate', 0))
    trades = info.get('trades', 0)
    avg_profit = float(info.get('avg_profit', 0)) if 'avg_profit' in info else 0.0
    max_dd = float(info.get('max_drawdown', 0)) if 'max_drawdown' in info else None
    unrealized = float(info.get('unrealized', 0)) if 'unrealized' in info else None
    open_pos = info.get('open_positions', None)
    take_profit = info.get('take_profit', None)
    stop_loss = info.get('stop_loss', None)

    def fmt_ccy(v):
        try:
            return f"{float(v):,.0f} {ccy}"
        except Exception:
            return str(v)

    cards = [
        ('초기 자산', fmt_ccy(init), ''),
        ('��종 자산', fmt_ccy(final), _color_class(ret)),
        ('수익률', _format_percent(ret), _color_class(ret)),
        ('총 거래', f"{trades}건", ''),
        ('승률', f"{win_rate:.1f}%", ''),
        ('평균 수익', f"{avg_profit:+.2f}%", _color_class(avg_profit)),
        ('총 수수료', fmt_ccy(fees), ''),
    ]
    if max_dd is not None:
        cards.append(('최대 낙폭(MDD)', f"{max_dd:+.2f}%", _color_class(-abs(max_dd))))
    if unrealized is not None:
        cards.append(('미청산 평가액', fmt_ccy(unrealized), ''))
    if open_pos is not None:
        cards.append(('미청산 포지션', f"{open_pos}건", ''))
    if take_profit is not None:
        cards.append(('익절 기준', f"{take_profit:+.1f}%", ''))
    if stop_loss is not None:
        cards.append(('손절 기준', f"{stop_loss:+.1f}%", ''))

    html_out = ''.join(
        f'<div class="card"><div class="label">{html.escape(label)}</div>'
        f'<div class="value {cls}">{html.escape(value)}</div></div>'
        for label, value, cls in cards
    )
    return f'<div class="cards">{html_out}</div>'


def _build_per_account_portfolio_figure(portfolio_df: pd.DataFrame, account: str) -> str:
    """특정 계좌의 포트폴리오 자산 추이 차트."""
    if portfolio_df.empty:
        return '<p>포트폴리오 기록이 없습니다.</p>'

    # account 컬럼이 있으면 필터
    if 'account' in portfolio_df.columns:
        df = portfolio_df[portfolio_df['account'] == account].copy()
    else:
        df = portfolio_df.copy()

    if df.empty:
        return '<p>해당 계좌의 포트폴리오 기록이 없습니다.</p>'

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['time'], y=df['total'],
        mode='lines', name='총 자산',
        line=dict(color='#4caf50', width=2),
    ))
    if 'holdings' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['holdings'],
            mode='lines', name='보유 종목 가치',
            line=dict(color='#ffa726', width=1),
        ))
    if 'cash' in df.columns:
        try:
            cash_vals = df['cash'].apply(lambda x: sum(x.values()) if isinstance(x, dict) else x)
            fig.add_trace(go.Scatter(
                x=df['time'], y=cash_vals,
                mode='lines', name='현금',
                line=dict(color='#42a5f5', width=1),
            ))
        except Exception:
            pass

    fig.update_layout(
        title=f'[{account}] 자산 추이',
        template='plotly_dark', height=400,
        hovermode='x unified',
        xaxis_title='시간', yaxis_title='자산',
        margin=dict(t=50, b=30),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def _build_account_tab_content(
    account_name: str,
    info: Dict[str, Any],
    trade_df: pd.DataFrame,
    portfolio_df: pd.DataFrame,
) -> str:
    """계좌 탭 내부 HTML 생성."""
    summary_html = _account_summary_cards(account_name, info)

    # 계좌별 거래 내역
    if not trade_df.empty and 'account' in trade_df.columns:
        acc_trades = trade_df[trade_df['account'] == account_name].copy()
    else:
        acc_trades = trade_df.copy()

    if not acc_trades.empty:
        display_cols = [c for c in ['time', 'market', 'ticker', 'action', 'price', 'quantity', 'amount', 'profit_rate', 'fee'] if c in acc_trades.columns]
        acc_trades = acc_trades[display_cols].sort_values('time', ascending=False)

        # 통계 계산
        buy_count = len(acc_trades[acc_trades['action'] == 'BUY']) if 'action' in acc_trades.columns else 0
        sell_count = len(acc_trades[acc_trades['action'] == 'SELL']) if 'action' in acc_trades.columns else 0
        win_trades = 0
        avg_hold = ''
        if 'profit_rate' in acc_trades.columns:
            sell_df = acc_trades[acc_trades['action'] == 'SELL'] if 'action' in acc_trades.columns else acc_trades
            if not sell_df.empty:
                win_trades = int((sell_df['profit_rate'] > 0).sum())
                best = sell_df['profit_rate'].max()
                worst = sell_df['profit_rate'].min()
            else:
                best = worst = 0.0
        else:
            best = worst = 0.0

        acc_trades = acc_trades.rename(columns={
            'time': '시간', 'market': '시장', 'ticker': '티커',
            'action': '구분', 'price': '가격', 'quantity': '수량',
            'amount': '거래금액', 'profit_rate': '수익률(%)', 'fee': '수수료',
        })
        trades_table = acc_trades.head(100).to_html(index=False, classes='table', border=0)
        stats_html = f"""
        <div class="sub-stats">
          <span>매수 {buy_count}회</span>
          <span>매도 {sell_count}회</span>
          <span>수익 거래 {win_trades}회</span>
          <span class="positive">최고 수익률 {best:+.2f}%</span>
          <span class="negative">최저 수익률 {worst:+.2f}%</span>
        </div>"""
    else:
        trades_table = '<p>거래 내역이 없습니다.</p>'
        stats_html = ''

    # 계좌별 포트폴리오 차트
    portfolio_chart = _build_per_account_portfolio_figure(portfolio_df, account_name)

    return f"""
    <div class="acc-section">
        <h3>📊 요약 지표</h3>
        {summary_html}
    </div>
    <div class="acc-section">
        <h3>📈 자산 추이</h3>
        {portfolio_chart}
    </div>
    <div class="acc-section">
        <h3>📋 거래 내역 (최대 100건)</h3>
        {stats_html}
        <div class="table-wrap">{trades_table}</div>
    </div>
"""


def _build_report_html(
    *,
    result: Dict[str, Any],
    account_df: pd.DataFrame,
    trade_df: pd.DataFrame,
    portfolio_df: pd.DataFrame,
    chart_links: Iterable[Tuple[str, str]],
    created_at: str,
) -> str:
    per_account = result.get('per_account', {})

    # 탭 헤더
    tab_buttons = ''
    tab_panels = ''
    for idx, (acc_name, acc_info) in enumerate(per_account.items()):
        safe_id = _safe_name(acc_name)
        active = 'active' if idx == 0 else ''
        tab_buttons += f'<button class="tab-btn {active}" onclick="switchTab(event,\'{safe_id}\')">{html.escape(acc_name)}</button>\n'
        content = _build_account_tab_content(acc_name, acc_info, trade_df, portfolio_df)
        tab_panels += f'<div class="tab-panel {active}" id="tab-{safe_id}">{content}</div>\n'

    if not tab_buttons:
        tab_buttons = '<span class="subtle">계좌 없음</span>'
        tab_panels = '<p>계좌 정보가 없습니다.</p>'

    # 전체 포트폴리오 차트 (account 컬럼 없이 total 기준)
    global_portfolio_html = _build_portfolio_figure(portfolio_df)

    # 종목 차트 링크
    links_html = ''.join(
        f'<li><a href="{html.escape(link)}" target="_blank">{html.escape(title)}</a></li>'
        for title, link in chart_links
    ) or '<li>생성된 종목 차트가 없습니다.</li>'

    # 전체 최근 거래 50건
    recent_trade_df = trade_df.copy()
    if not recent_trade_df.empty:
        display_cols = [c for c in ['time', 'account', 'market', 'ticker', 'action', 'price', 'quantity', 'amount', 'profit_rate', 'fee'] if c in recent_trade_df.columns]
        recent_trade_df = recent_trade_df[display_cols].sort_values('time', ascending=False).head(50)
        recent_trade_df = recent_trade_df.rename(columns={
            'time': '시간', 'account': '계좌', 'market': '시장', 'ticker': '티커',
            'action': '구분', 'price': '가격', 'quantity': '수량',
            'amount': '거래금액', 'profit_rate': '수익률(%)', 'fee': '수수료',
        })
    trades_table = recent_trade_df.to_html(index=False, classes='table', border=0) if not recent_trade_df.empty else '<p>거래 내역이 없습니다.</p>'

    # by_currency 요약
    by_currency = result.get('by_currency', {})
    init_map = by_currency.get('total_init', {})
    final_map = by_currency.get('total_final_with_unrealized', {})
    ret_map = by_currency.get('total_return', {})
    ccy_rows = ''
    if init_map:
        for ccy in sorted(init_map.keys()):
            ret_val = float(ret_map.get(ccy, 0))
            cls = _color_class(ret_val)
            ccy_rows += (
                f'<tr><td>{html.escape(ccy)}</td>'
                f'<td>{init_map.get(ccy, 0):,.0f}</td>'
                f'<td>{final_map.get(ccy, 0):,.0f}</td>'
                f'<td class="{cls}">{ret_val:+.2f}%</td></tr>'
            )
    ccy_table = f"""
    <table class="table"><thead><tr><th>통화</th><th>초기</th><th>최종</th><th>수익률</th></tr></thead>
    <tbody>{ccy_rows}</tbody></table>""" if ccy_rows else ''

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8" />
    <title>백테스트 리포트</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        *, *::before, *::after {{ box-sizing: border-box; }}
        body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #111827; color: #e5e7eb; }}
        .container {{ max-width: 1500px; margin: 0 auto; padding: 24px; }}
        h1, h2, h3 {{ margin-top: 0; }}
        .subtle {{ color: #9ca3af; }}
        .positive {{ color: #4ade80; }}
        .negative {{ color: #f87171; }}
        .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin: 16px 0 20px; }}
        .card {{ background: #1f2937; border-radius: 12px; padding: 14px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .label {{ color: #9ca3af; font-size: 12px; margin-bottom: 6px; }}
        .value {{ font-size: 22px; font-weight: 700; }}
        .panel {{ background: #1f2937; border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }}
        .table-wrap {{ overflow-x: auto; max-height: 420px; overflow-y: auto; border-radius: 8px; }}
        .table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
        .table th, .table td {{ padding: 9px 11px; border-bottom: 1px solid #374151; text-align: left; white-space: nowrap; }}
        .table th {{ position: sticky; top: 0; background: #111827; z-index: 1; }}
        .table tr:hover td {{ background: #283548; }}
        a {{ color: #93c5fd; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        ul {{ margin: 0; padding-left: 20px; }}

        /* Account Tabs */
        .tab-bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 0; border-bottom: 2px solid #374151; padding-bottom: 0; }}
        .tab-btn {{
            background: #1f2937; color: #9ca3af; border: none; border-radius: 8px 8px 0 0;
            padding: 10px 20px; cursor: pointer; font-size: 14px; font-weight: 600;
            transition: background 0.2s, color 0.2s;
            border-bottom: 2px solid transparent; margin-bottom: -2px;
        }}
        .tab-btn:hover {{ background: #374151; color: #e5e7eb; }}
        .tab-btn.active {{ background: #374151; color: #60a5fa; border-bottom: 2px solid #60a5fa; }}
        .tab-panel {{ display: none; padding: 20px 0 0; }}
        .tab-panel.active {{ display: block; }}
        .acc-section {{ margin-bottom: 24px; }}
        .sub-stats {{ display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 10px; font-size: 13px; color: #9ca3af; }}
        .sub-stats span {{ background: #111827; border-radius: 6px; padding: 4px 10px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🚀 백테스트 HTML 리포트</h1>
        <p class="subtle">생성 시각: {html.escape(created_at)}</p>

        <!-- 전체 요약 카드 -->
        <div class="panel">
            <h2>🌐 전체 요약</h2>
            <div class="cards">{_summary_cards(result)}</div>
            {ccy_table}
        </div>

        <!-- 전체 포트폴리오 추이 -->
        <div class="panel">
            <h2>📈 전체 포트폴리오 자산 추이</h2>
            {global_portfolio_html}
        </div>

        <!-- 계좌별 탭 -->
        <div class="panel">
            <h2>💰 계좌별 상세</h2>
            <div class="tab-bar">{tab_buttons}</div>
            {tab_panels}
        </div>

        <!-- 전체 최근 거래 -->
        <div class="panel">
            <h2>📋 전체 최근 거래 50건</h2>
            <div class="table-wrap">{trades_table}</div>
        </div>

        <!-- 종목 차트 링크 -->
        <div class="panel">
            <h2>📊 종목별 차트</h2>
            <ul>{links_html}</ul>
        </div>
    </div>

    <script>
    function switchTab(e, tabId) {{
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        e.currentTarget.classList.add('active');
        const panel = document.getElementById('tab-' + tabId);
        if (panel) {{ panel.classList.add('active'); }}
        // Plotly 차트가 숨겨진 상태에서 렌더될 때 크기 재조정
        if (window.Plotly) {{
            panel.querySelectorAll('.plotly-graph-div').forEach(el => {{
                Plotly.relayout(el, {{}});
            }});
        }}
    }}
    </script>
</body>
</html>
"""


def save_backtest_artifacts(
    all_data: Dict[tuple, Any],
    result: Dict[str, Any],
    output_root: str | Path,
    auto_open: bool = True,
) -> Dict[str, str]:
    """
    백테스트 결과를 CSV/HTML로 저장한다.

    Returns:
        생성된 주요 파일 경로 dict
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    root = Path(output_root) / f'backtest_{timestamp}'
    prices_dir = root / 'prices'
    charts_dir = root / 'charts'
    root.mkdir(parents=True, exist_ok=True)
    prices_dir.mkdir(exist_ok=True)
    charts_dir.mkdir(exist_ok=True)

    trade_df = pd.DataFrame(result.get('trades', []))
    trade_df = _ensure_datetime_series(trade_df, 'time')

    portfolio_df = pd.DataFrame(result.get('portfolio_history', []))
    portfolio_df = _ensure_datetime_series(portfolio_df, 'time')

    account_df = pd.DataFrame([
        {'account': name, **info}
        for name, info in result.get('per_account', {}).items()
    ])

    if not trade_df.empty:
        trade_df.to_csv(root / 'trades.csv', index=False, encoding='utf-8-sig')
    if not portfolio_df.empty:
        portfolio_df.to_csv(root / 'portfolio_history.csv', index=False, encoding='utf-8-sig')
    if not account_df.empty:
        account_df.to_csv(root / 'account_summary.csv', index=False, encoding='utf-8-sig')

    summary_payload = {
        'created_at': timestamp,
        'summary': {
            key: value
            for key, value in result.items()
            if key not in {'trades', 'portfolio_history', 'per_account'}
        },
    }
    with open(root / 'summary.json', 'w', encoding='utf-8') as fp:
        json.dump(summary_payload, fp, ensure_ascii=False, indent=2, default=str)

    chart_links = []
    for (market, ticker), df in sorted(all_data.items(), key=lambda x: (x[0][0], x[0][1])):
        price_df = _normalize_price_df(df)
        price_file = prices_dir / f'{_safe_name(market)}_{_safe_name(ticker)}.csv'
        price_df.to_csv(price_file, index=False, encoding='utf-8-sig')

        ticker_trade_df: Optional[pd.DataFrame] = None
        if not trade_df.empty:
            mask = (trade_df['market'] == market) & (trade_df['ticker'] == ticker)
            ticker_trade_df = pd.DataFrame(trade_df.loc[mask, :].copy())
            ticker_trade_df = _ensure_datetime_series(ticker_trade_df, 'time')

        title = f'{market} / {ticker} 백테스트 차트'
        fig = _build_ticker_figure(price_df, ticker_trade_df, title)
        chart_file = charts_dir / f'{_safe_name(market)}_{_safe_name(ticker)}.html'
        fig.write_html(str(chart_file), include_plotlyjs='cdn')
        chart_links.append((title, f'charts/{chart_file.name}'))

    report_html = _build_report_html(
        result=result,
        account_df=account_df,
        trade_df=trade_df,
        portfolio_df=portfolio_df,
        chart_links=chart_links,
        created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    )
    report_path = root / 'report.html'
    report_path.write_text(report_html, encoding='utf-8')

    # MDD 계산 (포트폴리오 전체 기준)
    mdd = None
    if not portfolio_df.empty and 'total' in portfolio_df.columns:
        try:
            total_series = portfolio_df['total'].astype(float)
            rolling_max = total_series.cummax()
            drawdown = (total_series - rolling_max) / rolling_max * 100
            mdd = float(drawdown.min())
        except Exception:
            pass

    manifest = {
        'created_at': timestamp,
        'output_dir': str(root.resolve()),
        'report_html': str(report_path.resolve()),
        'metrics': {
            'total_return': result.get('total_return'),
            'win_rate': result.get('win_rate'),
            'total_trades': len(result.get('trades', [])),
            'open_positions': result.get('open_positions'),
            'max_drawdown': mdd,
        },
    }
    manifest_path = root / 'latest_manifest.json'
    with open(manifest_path, 'w', encoding='utf-8') as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2, default=str)

    # output_root에도 latest_manifest.json 복사 (step04에서 읽는 용도)
    latest_manifest_path = Path(output_root) / 'latest_manifest.json'
    with open(latest_manifest_path, 'w', encoding='utf-8') as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2, default=str)

    if auto_open:
        webbrowser.open(f'file://{report_path.resolve()}')

    return {
        'output_dir': str(root.resolve()),
        'report_html': str(report_path.resolve()),
        'trades_csv': str((root / 'trades.csv').resolve()) if not trade_df.empty else '',
        'portfolio_csv': str((root / 'portfolio_history.csv').resolve()) if not portfolio_df.empty else '',
        'account_csv': str((root / 'account_summary.csv').resolve()) if not account_df.empty else '',
        'latest_manifest': str(latest_manifest_path.resolve()),
    }

