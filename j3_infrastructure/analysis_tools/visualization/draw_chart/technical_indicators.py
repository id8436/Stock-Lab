"""
기술적 지표 계산 및 차트 그리기 함수들

레거시 draw.py의 기능들을 모던한 형태로 통합
matplotlib 기반의 차트 그리기 함수들 포함
"""
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import pandas as pd
import numpy as np
from typing import List, Optional


def _normalize_ohlcv_columns(df: pd.DataFrame) -> None:
    """AI_SPEC §3.1: OHLCV 컬럼명을 표준(Open/High/Low/Close/Volume)으로 제자리 정규화.
    소문자 입력(레거시 pybithumb 등)도 자동으로 인식하여 대문자로 통일합니다.
    """
    rename_map = {c: c.capitalize() for c in df.columns if c.lower() in ('open', 'high', 'low', 'close', 'volume')}
    if rename_map:
        df.rename(columns=rename_map, inplace=True)


# ==================== 캔들차트 그리기 ====================

def candle_chart(canvas, df):
    """캔들차트 그리기 (matplotlib 기반)

    Args:
        canvas: matplotlib axes 객체
        df: OHLC 데이터프레임 (컬럼: start, High, Low, Close)
    """
    _normalize_ohlcv_columns(df)
    try:
        from mplfinance.original_flavor import candlestick2_ohlc
        candlestick2_ohlc(canvas, df['start'], df['High'], df['Low'], df['Close'],
                          width=0.5, colorup='r', colordown='b')
    except ImportError:
        try:
            import mpl_finance
            mpl_finance.candlestick2_ohlc(canvas, df['start'], df['High'], df['Low'], df['Close'],
                                          width=0.5, colorup='r', colordown='b')
        except ImportError:
            print("⚠️ mplfinance/mpl_finance를 사용할 수 없습니다. pip install mplfinance")
            # 대안: 간단한 막대 그래프로 표시
            canvas.bar(df.index, df['Close'], width=0.5, alpha=0.6)

    canvas.legend(loc='best')
    canvas.grid(True)
    canvas.xaxis.set_major_locator(ticker.MaxNLocator(10))


# ==================== 거래량 차트 ====================

def volume(canvas, df):
    """거래량 차트 그리기 (증가=빨강, 감소=파랑)

    Args:
        canvas: matplotlib axes 객체
        df: 데이터프레임 (컬럼: Volume)
    """
    _normalize_ohlcv_columns(df)
    color_func = lambda x: 'r' if x >= 0 else 'b'
    color_list = list(df['Volume'].diff().fillna(0).apply(color_func))
    canvas.bar(df.index, df['Volume'], width=0.5, align='center', color=color_list)


# ==================== 매물대 (Volume Profile) ====================

def prepare_volume_profile(df, unit_price=1):
    """매물대 데이터 준비

    Args:
        df: OHLC 데이터프레임 (컬럼: Close, Volume)
        unit_price: 가격 단위 (기본값: 1)

    Returns:
        DataFrame: 가격대별 거래량 집계
    """
    _normalize_ohlcv_columns(df)
    barrier = pd.DataFrame()

    # 가격대별 거래량 집계
    min_price = int(df['Close'].min())
    max_price = int(df['Close'].max())

    for price_range in range(min_price, max_price + unit_price, unit_price):
        barrier.loc[price_range + unit_price / 2, 'Volume'] = 0

    for price_range in range(min_price, max_price + unit_price, unit_price):
        # 해당 가격대에 속하는 데이터 필터링
        mask = (df['Close'] >= price_range) & (df['Close'] < price_range + unit_price)
        barrier.loc[price_range + unit_price / 2, 'Volume'] += df[mask]['Volume'].sum()

    return barrier


def volume_profile(canvas, df, unit_price=1):
    """매물대 그리기

    Args:
        canvas: matplotlib axes 객체
        df: OHLC 데이터프레임
        unit_price: 가격 단위
    """
    barrier = prepare_volume_profile(df, unit_price)
    max_volume = barrier['Volume'].max()

    for i in range(len(barrier)):
        y_pos = barrier.index[i]
        volume_ratio = barrier.iloc[i]['Volume'] / max_volume if max_volume > 0 else 0
        canvas.axhline(y=y_pos, color='Orange', linestyle='-', linewidth=5,
                      alpha=0.3, xmin=0, xmax=volume_ratio)

    canvas.axes.get_xaxis().set_visible(False)


# ==================== 이동평균선 (MA) ====================

def prepare_ma(df, window_list):
    """이동평균선 계산

    Args:
        df: 데이터프레임 (컬럼: Close)
        window_list: 이동평균 윈도우 리스트 (예: [5, 20, 60])
    """
    _normalize_ohlcv_columns(df)
    for window in window_list:
        ma = df['Close'].rolling(window=window).mean()
        col_name = f'{window}ma'
        df[col_name] = ma


def ma(canvas, df, window_list):
    """이동평균선 그리기

    Args:
        canvas: matplotlib axes 객체
        df: 데이터프레임 (이동평균선 컬럼 포함)
        window_list: 이동평균 윈도우 리스트
    """
    line_styles = ['solid', 'dashed', 'dotted', 'dashdot', 'solid']

    for i, window in enumerate(window_list):
        col_name = f'{window}ma'
        if col_name in df.columns:
            linestyle = line_styles[i % len(line_styles)]
            canvas.plot(df.index, df[col_name], label=col_name, linestyle=linestyle)

    canvas.legend(loc='best')


# ==================== MFI (Money Flow Index) ====================

def prepare_mfi(df, period=10):
    """MFI (자금흐름지수) 계산

    Args:
        df: OHLC 데이터프레임 (컬럼: High, Low, Close, Volume)
        period: 계산 기간 (기본값: 10)
    """
    _normalize_ohlcv_columns(df)
    # PB (Price Band) 계산
    df['PB'] = (df['Close'] - df['Low']) / (df['High'] - df['Low'])
    df['PB'] = df['PB'].fillna(0.5)  # 0으로 나누기 방지

    # TP (Typical Price) 계산
    df['TP'] = (df['High'] + df['Low'] + df['Close']) / 3

    # PMF/NMF 계산
    df['PMF'] = 0.0
    df['NMF'] = 0.0

    for i in range(len(df) - 1):
        if df['TP'].iloc[i] < df['TP'].iloc[i + 1]:
            df.loc[df.index[i + 1], 'PMF'] = df['TP'].iloc[i + 1] * df['Volume'].iloc[i + 1]
            df.loc[df.index[i + 1], 'NMF'] = 0
        else:
            df.loc[df.index[i + 1], 'NMF'] = df['TP'].iloc[i + 1] * df['Volume'].iloc[i + 1]
            df.loc[df.index[i + 1], 'PMF'] = 0

    # MFR 및 MFI 계산
    pmf_sum = df['PMF'].rolling(window=period).sum()
    nmf_sum = df['NMF'].rolling(window=period).sum()
    df['MFR'] = pmf_sum / nmf_sum.replace(0, 1)  # 0으로 나누기 방지
    df[f'MFI{period}'] = 100 - 100 / (1 + df['MFR'])


def mfi(canvas, df, period=10):
    """MFI 차트 그리기

    Args:
        canvas: matplotlib axes 객체
        df: 데이터프레임 (MFI 컬럼 포함)
        period: MFI 기간
    """
    col_name = f'MFI{period}'
    if col_name in df.columns:
        canvas.plot(df.index, df[col_name], label=col_name)
        canvas.axhline(y=80, color='r', linestyle='--', alpha=0.5)  # 과매수
        canvas.axhline(y=20, color='b', linestyle='--', alpha=0.5)  # 과매도
        canvas.legend(loc='best')
        canvas.grid(True)
        canvas.xaxis.set_major_locator(ticker.MaxNLocator(10))


# ==================== MACD ====================

def prepare_macd(df, fast=12, slow=26, signal=9):
    """MACD 계산

    Args:
        df: 데이터프레임 (컬럼: Close)
        fast: 빠른 이동평균 기간 (기본값: 12)
        slow: 느린 이동평균 기간 (기본값: 26)
        signal: 시그널 라인 기간 (기본값: 9)
    """
    _normalize_ohlcv_columns(df)
    df[f'ma{fast}'] = df['Close'].rolling(window=fast).mean()
    df[f'ma{slow}'] = df['Close'].rolling(window=slow).mean()
    df['MACD'] = df[f'ma{fast}'] - df[f'ma{slow}']
    df['MACD_Signal'] = df['MACD'].rolling(window=signal).mean()
    df['MACD_Oscil'] = df['MACD'] - df['MACD_Signal']


def macd(canvas, df):
    """MACD 차트 그리기

    Args:
        canvas: matplotlib axes 객체
        df: 데이터프레임 (MACD 컬럼 포함)
    """
    if 'MACD' in df.columns:
        canvas.plot(df.index, df['MACD'], label='MACD', color='r')
        canvas.plot(df.index, df['MACD_Signal'], label='MACD_Signal', color='g')
        canvas.bar(df.index, df['MACD_Oscil'], align='center',
                  label='MACD_Oscil', width=0.5, color='orange', alpha=0.6)
        canvas.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        canvas.legend(loc='best')
        canvas.grid(True)
        canvas.xaxis.set_major_locator(ticker.MaxNLocator(10))


# ==================== Sonar (커스텀 지표) ====================

def prepare_sonar(df, window=10, shift=9):
    """Sonar 지표 계산 (이동평균 기울기 기반)

    Args:
        df: 데이터프레임 (컬럼: Close)
        window: 이동평균 윈도우 (기본값: 10)
        shift: 비교 기간 (기본값: 9)
    """
    _normalize_ohlcv_columns(df)
    df['sonar_ma'] = df['Close'].rolling(window=window).mean()
    df['sonar_ma_ago'] = df['Close'].shift(shift).rolling(window=window).mean()
    df['sonar'] = df['sonar_ma'] - df['sonar_ma_ago']
    df['sonar_signal'] = df['sonar'].rolling(window=window).mean()


def sonar(canvas, df):
    """Sonar 차트 그리기

    Args:
        canvas: matplotlib axes 객체
        df: 데이터프레임 (sonar 컬럼 포함)
    """
    if 'sonar' in df.columns:
        canvas.plot(df.index, df['sonar'], label='sonar', color='r')
        canvas.plot(df.index, df['sonar_signal'], label='sonar_signal', color='b')
        canvas.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        canvas.legend(loc='best')
        canvas.grid(True)
        canvas.xaxis.set_major_locator(ticker.MaxNLocator(10))


# ==================== 통합 준비 함수 ====================

def prepare_all_indicators(df, window_list=[5, 20, 60], normalize=False):
    """모든 지표를 한 번에 계산

    Args:
        df: OHLC 데이터프레임
        window_list: 이동평균 윈도우 리스트
        normalize: 최종가 기준으로 정규화 여부

    Returns:
        DataFrame: 지표가 추가된 데이터프레임
    """
    df = df.copy()
    _normalize_ohlcv_columns(df)

    # 정규화 (선택적)
    if normalize:
        last_close = df['Close'].iloc[-1]
        for col in ['start', 'High', 'Low', 'Close']:
            if col in df.columns:
                df[col] = df[col] / last_close * 100

    # 각종 지표 계산
    prepare_ma(df, window_list)
    prepare_mfi(df)
    prepare_macd(df)
    prepare_sonar(df)

    return df


# ==================== 통합 차트 그리기 ====================

def plot_full_analysis(df, window_list=[5, 20, 60], save_path=None):
    """전체 분석 차트 그리기 (서브플롯으로 구성)

    Args:
        df: OHLC 데이터프레임
        window_list: 이동평균 윈도우 리스트
        save_path: 저장 경로 (None이면 화면에 표시)
    """
    # 지표 계산
    df = prepare_all_indicators(df, window_list)

    # 서브플롯 생성
    fig, axes = plt.subplots(5, 1, figsize=(14, 12), sharex=True)

    # 1. 캔들차트 + 이동평균
    candle_chart(axes[0], df)
    ma(axes[0], df, window_list)
    axes[0].set_title('Price & Moving Averages')
    axes[0].set_ylabel('Price')

    # 2. 거래량
    volume(axes[1], df)
    axes[1].set_title('Volume')
    axes[1].set_ylabel('Volume')

    # 3. MFI
    mfi(axes[2], df)
    axes[2].set_title('MFI (Money Flow Index)')
    axes[2].set_ylabel('MFI')

    # 4. MACD
    macd(axes[3], df)
    axes[3].set_title('MACD')
    axes[3].set_ylabel('MACD')

    # 5. Sonar
    sonar(axes[4], df)
    axes[4].set_title('Sonar')
    axes[4].set_ylabel('Sonar')
    axes[4].set_xlabel('Time')

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"✅ 차트 저장 완료: {save_path}")
    else:
        plt.show()

    plt.close()


if __name__ == '__main__':
    # 테스트 코드
    print("기술적 지표 모듈 - draw.py로부터 마이그레이션")
    print("사용 예시:")
    print("  from j3_infrastructure.analysis_tools.visualization.draw_chart.technical_indicators import prepare_all_indicators, plot_full_analysis")
    print("  df = prepare_all_indicators(price_df)")
    print("  plot_full_analysis(df, save_path='analysis.png')")

