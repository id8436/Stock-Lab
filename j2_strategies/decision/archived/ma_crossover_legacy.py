"""
Moving Average Crossover Strategy (이동평균선 돌파 전략 - 초기 버전)

전략 개요:
- 종가가 N일 이동평균선을 상향 돌파하면 매수
- 이동평균선 아래로 하향 돌파하면 매도
- 5일선 기준 골든크로스/데드크로스 전략

매수 조건:
- 전일: 종가 < 5일 이동평균선
- 당일: 종가 > 5일 이동평균선 (상향 돌파)

매도 조건:
- 전일: 종가 > 5일 이동평균선
- 당일: 종가 < 5일 이동평균선 (하향 돌파)

특징:
- numpy.where를 사용한 벡터화 계산
- 과거 데이터로 백테스팅 가능
- 초기 구현이라 현재 아키텍처와 맞지 않음

Note: 참고용 코드. validated/trend_following/moving_average.py 에 개선된 버전 있음
"""

import pandas as pd
import numpy as np


def calculate_moving_average_signals(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """
    이동평균선 기반 매매 신호 생성

    Args:
        df: OHLCV 데이터프레임 (columns: Open, High, Low, Close, Volume)
        window: 이동평균 기간 (기본 5일)

    Returns:
        pd.DataFrame: 신호가 추가된 데이터프레임
    """
    df = df.copy()
    # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 맞춰야 함 (구버전 소문자 입력 호환)
    df.rename(columns={c: c.capitalize() for c in df.columns if c.lower() in ('open', 'high', 'low', 'close', 'volume')}, inplace=True)

    # 이동평균선 계산
    ma_column = f'{window}ma'
    df[ma_column] = df['Close'].rolling(window=window).mean()

    # 종가가 이동평균선 위에 있는지 확인 (1: 위, 0: 아래)
    df['over_ma'] = np.where(df['Close'] > df[ma_column], 1, 0)

    # 이전 값 저장
    df['pre_over_ma'] = df['over_ma'].shift(1)

    # 돌파 신호 계산 (1: 상향돌파, -1: 하향돌파, 0: 변화없음)
    df['signal'] = df['over_ma'] - df['pre_over_ma']

    # 매수/매도 시점 표시
    df['buy_signal'] = np.where(df['signal'] == 1, df['Close'], np.nan)
    df['sell_signal'] = np.where(df['signal'] == -1, df['Close'], np.nan)

    return df


def backtest_ma_strategy(df: pd.DataFrame, window: int = 5) -> dict:
    """
    이동평균선 전략 백테스팅

    Args:
        df: OHLCV 데이터프레임
        window: 이동평균 기간

    Returns:
        dict: 백테스팅 결과 (수익률, 거래횟수 등)
    """
    df = calculate_moving_average_signals(df, window)

    initial_capital = 1000000  # 초기 자본 100만원
    cash = initial_capital
    position = 0  # 보유 코인 수
    trades = []  # 거래 기록

    for i in range(len(df)):
        # 매수 신호
        if df['signal'].iloc[i] == 1 and cash > 0:
            buy_price = df['Close'].iloc[i]
            position = cash / buy_price * 0.9975  # 수수료 0.25%
            cash = 0
            trades.append({
                'type': 'buy',
                'date': df.index[i],
                'price': buy_price,
                'position': position
            })

        # 매도 신호
        elif df['signal'].iloc[i] == -1 and position > 0:
            sell_price = df['Close'].iloc[i]
            cash = position * sell_price * 0.9975  # 수수료 0.25%
            position = 0
            trades.append({
                'type': 'sell',
                'date': df.index[i],
                'price': sell_price,
                'cash': cash
            })

    # 최종 평가
    final_value = cash if position == 0 else position * df['Close'].iloc[-1] * 0.9975
    total_return = (final_value - initial_capital) / initial_capital * 100

    return {
        'final_value': final_value,
        'total_return': total_return,
        'num_trades': len(trades),
        'trades': trades
    }


def find_best_ma_window(df: pd.DataFrame, windows: list = [5, 10, 20, 60]) -> dict:
    """
    여러 이동평균 기간 중 최적값 찾기

    Args:
        df: OHLCV 데이터프레임
        windows: 테스트할 이동평균 기간 리스트

    Returns:
        dict: 각 기간별 백테스팅 결과
    """
    results = {}

    for window in windows:
        try:
            result = backtest_ma_strategy(df, window)
            results[window] = result
        except Exception as e:
            print(f"Window {window} 분석 실패: {e}")
            continue

    # 수익률 기준 정렬
    sorted_results = sorted(
        results.items(),
        key=lambda x: x[1]['total_return'],
        reverse=True
    )

    return {
        'best_window': sorted_results[0][0] if sorted_results else None,
        'all_results': dict(sorted_results)
    }


# 사용 예시 (주석 처리)
# if __name__ == '__main__':
#     import pybithumb
#
#     # 비트코인 데이터 가져오기
#     df = pybithumb.get_candlestick('BTC')
#
#     # 5일 이동평균 전략 테스트
#     result = backtest_ma_strategy(df, window=5)
#     print(f"최종 자산: {result['final_value']:,.0f}원")
#     print(f"수익률: {result['total_return']:.2f}%")
#     print(f"거래 횟수: {result['num_trades']}회")
#
#     # 최적 기간 찾기
#     best = find_best_ma_window(df)
#     print(f"\n최적 이동평균 기간: {best['best_window']}일")

