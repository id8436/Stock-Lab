import os
from typing import Optional
import pandas as pd
import plotly.graph_objects as go


def plot_candlestick(df: pd.DataFrame, out_html: str, title: Optional[str] = None) -> str:
    """
    DataFrame을 받아 plotly 캔들차트를 그려 HTML로 저장합니다.

    기대하는 컬럼(AI_SPEC §3.1): datetime (또는 index), Open, High, Low, Close, Volume(선택)
    소문자 컬럼(open/high/low/close/volume)으로 입력해도 자동으로 정규화됩니다.

    반환값: 생성된 HTML 파일 경로 (절대경로)
    """
    # 컬럼 정리
    if 'datetime' in df.columns:
        df = df.copy()
        df['datetime'] = pd.to_datetime(df['datetime'])
        df = df.sort_values('datetime')
    else:
        # index가 datetime인 경우
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df.index):
            try:
                df.index = pd.to_datetime(df.index)
            except Exception:
                raise ValueError("DataFrame에 'datetime' 컬럼이 없고 index도 datetime 형식으로 변환할 수 없습니다.")
        df.reset_index(inplace=True)
        df.rename(columns={'index': 'datetime'}, inplace=True)

    # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 맞춰야 함 (소문자 입력 호환을 위해 정규화)
    df.rename(columns={c: c.capitalize() for c in df.columns if c.lower() in ('open', 'high', 'low', 'close', 'volume')}, inplace=True)

    required = {'Open', 'High', 'Low', 'Close'}
    if not required.issubset(set(df.columns)):
        raise ValueError(f"DataFrame에 필요한 컬럼이 없습니다. 필요: {required}. 현재: {set(df.columns)}")

    # 기본 캔들차트
    fig = go.Figure(
        data=[
            go.Candlestick(
                x=df['datetime'],
                open=df['Open'],
                high=df['High'],
                low=df['Low'],
                close=df['Close'],
                name='price',
            )
        ]
    )

    fig.update_layout(
        title=title or 'Candlestick',
        xaxis_title='datetime',
        yaxis_title='price',
        xaxis_rangeslider_visible=False,
        template='plotly_white',
        autosize=True,
    )

    # 거래량이 있으면 서브플롯으로 추가
    if 'Volume' in df.columns:
        from plotly.subplots import make_subplots

        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.02,
                            row_heights=[0.75, 0.25])
        fig.add_trace(go.Candlestick(x=df['datetime'], open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name='price'), row=1, col=1)
        fig.add_trace(go.Bar(x=df['datetime'], y=df['Volume'], name='volume'), row=2, col=1)
        fig.update_layout(title=title or 'Candlestick with Volume', template='plotly_white', xaxis_rangeslider_visible=False)

    out_dir = os.path.dirname(out_html)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    fig.write_html(out_html, include_plotlyjs='cdn')

    return os.path.abspath(out_html)


def read_csv_and_plot(csv_path: str, out_html: str, title: Optional[str] = None) -> str:
    df = pd.read_csv(csv_path)
    return plot_candlestick(df, out_html, title)


if __name__ == '__main__':
    # 간단한 로컬 실행용 예제
    import argparse

    parser = argparse.ArgumentParser(description='Plot candlestick from CSV')
    parser.add_argument('csv', help='input CSV path (cols: datetime,open,high,low,close[,volume])')
    parser.add_argument('--out', help='output HTML path', default=None)
    parser.add_argument('--title', help='chart title', default=None)

    args = parser.parse_args()
    out = args.out or os.path.join(os.path.dirname(__file__), 'tunning_results', 'candlestick.html')
    path = read_csv_and_plot(args.csv, out, args.title)
    print(f'Wrote: {path}')

