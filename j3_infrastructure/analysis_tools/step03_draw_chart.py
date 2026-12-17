"""
백테스트 결과 시각화

백테스트 결과를 읽어서 매수/매도 포인트를 포함한 차트를 생성합니다.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import webbrowser
from pathlib import Path

import step01_config as config


def load_backtest_results():
    """백테스트 결과 로드"""
    if config.BACKTEST_RESULT_CSV is None:
        print("⚠️  BACKTEST_RESULT_CSV가 설정되지 않았습니다.")
        print("    step01_config.py에서 백테스트 결과 파일 경로를 설정하세요.")
        return None, None

    # 가격 데이터
    price_df = pd.read_csv(config.BACKTEST_RESULT_CSV)

    # 거래 로그
    trade_df = None
    if config.TRADE_LOG_CSV:
        trade_df = pd.read_csv(config.TRADE_LOG_CSV)

    return price_df, trade_df


def calculate_moving_averages(df, periods):
    """이동평균선 계산"""
    for period in periods:
        df[f'MA_{period}'] = df['Close'].rolling(window=period).mean()
    return df


def create_candlestick_chart(price_df, trade_df=None, *, config_module=None):
    """
    캔들스틱 차트 + 매수/매도 포인트 생성

    Args:
        price_df: 가격 데이터 (OHLCV)
        trade_df: 거래 로그 (매수/매도 정보)
    """
    config_module = config_module or config

    # 서브플롯 생성 (가격 차트 + 거래량)
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        subplot_titles=('Price', 'Volume'),
        row_heights=[0.7, 0.3]
    )

    # 캔들스틱 차트
    fig.add_trace(
        go.Candlestick(
            x=price_df['Time'],
            open=price_df['Open'],
            high=price_df['High'],
            low=price_df['Low'],
            close=price_df['Close'],
            name='Price'
        ),
        row=1, col=1
    )

    # 이동평균선 추가
    if config_module.SHOW_MOVING_AVERAGE:
        price_df = calculate_moving_averages(price_df, config_module.MA_PERIODS)
        colors = ['orange', 'blue', 'purple']
        for period, color in zip(config_module.MA_PERIODS, colors):
            fig.add_trace(
                go.Scatter(
                    x=price_df['Time'],
                    y=price_df[f'MA_{period}'],
                    name=f'MA {period}',
                    line=dict(color=color, width=1)
                ),
                row=1, col=1
            )

    # 매수/매도 포인트 추가
    if trade_df is not None:
        # 매수 포인트
        if config_module.SHOW_BUY_SIGNALS:
            buy_trades = trade_df[trade_df['Type'] == 'BUY']
            fig.add_trace(
                go.Scatter(
                    x=buy_trades['Time'],
                    y=buy_trades['Price'],
                    mode='markers',
                    name='Buy',
                    marker=config_module.BUY_MARKER
                ),
                row=1, col=1
            )

        # 매도 포인트
        if config_module.SHOW_SELL_SIGNALS:
            sell_trades = trade_df[trade_df['Type'] == 'SELL']
            fig.add_trace(
                go.Scatter(
                    x=sell_trades['Time'],
                    y=sell_trades['Price'],
                    mode='markers',
                    name='Sell',
                    marker=config_module.SELL_MARKER
                ),
                row=1, col=1
            )

    # 거래량 차트
    if config_module.SHOW_VOLUME and 'Volume' in price_df.columns:
        colors = ['red' if close < open_ else 'green'
                  for close, open_ in zip(price_df['Close'], price_df['Open'])]

        fig.add_trace(
            go.Bar(
                x=price_df['Time'],
                y=price_df['Volume'],
                name='Volume',
                marker_color=colors,
                showlegend=False
            ),
            row=2, col=1
        )

    # 레이아웃 설정
    fig.update_layout(
        title='Backtest Result Visualization',
        template=config_module.CHART_THEME,
        height=config_module.CHART_HEIGHT,
        xaxis_rangeslider_visible=False,
        hovermode='x unified'
    )

    return fig


def main():
    """메인 실행 함수"""
    print("\n" + "="*80)
    print("📊 백테스트 결과 시각화")
    print("="*80 + "\n")

    # 결과 로드
    price_df, trade_df = load_backtest_results()
    if price_df is None:
        return

    print(f"✅ 가격 데이터 로드: {len(price_df)}개 캔들")
    if trade_df is not None:
        print(f"✅ 거래 로그 로드: {len(trade_df)}개 거래")

    # 차트 생성
    fig = create_candlestick_chart(price_df, trade_df)

    # HTML 저장
    output_path = Path(__file__).parent / config.OUTPUT_HTML
    fig.write_html(str(output_path))
    print(f"\n✅ 차트 생성 완료: {output_path}")

    # 브라우저 열기
    if config.AUTO_OPEN:
        webbrowser.open(f'file://{output_path.absolute()}')
        print("🌐 브라우저에서 차트를 여는 중...")

    print("\n" + "="*80)
    print("✅ 시각화 완료")
    print("="*80)


if __name__ == "__main__":
    main()

