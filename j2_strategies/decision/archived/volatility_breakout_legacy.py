"""
Legacy Volatility Breakout Strategy (변동성 돌파 전략 - 초기 버전)

전략 개요:
- Larry Williams의 변동성 돌파 전략을 코인 시장에 적용
- 전날의 고가-저가 범위(range)에 계수 k를 곱한 값을 돌파하면 매수
- 최적의 k값을 과거 데이터로부터 역산하여 찾는 방식

계산 방식:
1. 각 일자의 변동폭(range) = high - low
2. 목표 돌파가(target) = open + (전날 range × k)
3. 당일 고가가 목표가를 돌파하면 매수, 종가에 청산
4. 여러 k값(0.01~0.99)을 시도하여 최고 수익률을 내는 k 선택

특징:
- 기간별(5일, 10일 등) 최적 k값 계산
- 수익률 1.3 이상인 종목만 선택
- 초기 구현이라 현재 아키텍처(StrategyBase)와 맞지 않음

Note: 참고용 코드. validated/volatility/ 에 개선된 버전 구현 필요
"""

import pybithumb
import numpy
import pandas as pd
from copy import copy

# 기본 초기설정
fee_sale = 0.0025  # 팔 때 거래수수율
fee_buy = 0.0025  # 살 때 거래수수율
how_long = [5, 10]  # 며칠 단위로 k값을 구할지
how_long_ago = 1  # 어제까지의 데이터 사용 (1일 전)


def calculate_best_k_value(ticker: str, days: int) -> dict:
    """
    특정 종목의 최적 k값 계산

    Args:
        ticker: 종목 코드
        days: 분석 기간 (일 수)

    Returns:
        dict: {'k': 최적k값, 'benefit': 최대수익률, 'target_price': 목표가}
    """
    df = pybithumb.get_candlestick(ticker)
    # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 맞춰야 함 (pybithumb 원본은 소문자 반환)
    df = df.rename(columns={c: c.capitalize() for c in df.columns if c.lower() in ('open', 'high', 'low', 'close', 'volume')})
    df['range'] = df['High'] - df['Low']  # 일일 변동폭

    max_k = 0  # 최적 k값
    max_benefit = 0  # 최대 수익률

    # k값을 0.01부터 0.99까지 변화시키며 최적값 탐색
    for c in range(1, 100):
        k = c / 100
        df['variability'] = df['range'] * k
        df['target'] = df['Open'] + df['variability'].shift(1)  # 목표 돌파가

        # 목표가 돌파 시에만 수익 계산
        df['rate_of_returns'] = numpy.where(
            df['High'] > df['target'],
            ((df['Close'] - df['target']) / df['target'] - fee_sale + 1) * (1 - fee_buy),
            1  # 돌파 실패 시 수익률 1 (변화 없음)
        )

        # 전체 기간 누적 수익률 계산
        benefit = 1
        try:
            for j in range(how_long_ago + 1, days + how_long_ago):
                benefit = benefit * df['rate_of_returns'][-j]
        except:
            pass

        # 최고 수익률 갱신
        if benefit > max_benefit:
            max_benefit = copy(benefit)
            max_k = copy(k)

    # 최적 k값으로 다시 계산하여 목표가 산출
    df['variability'] = df['range'] * max_k
    df['target'] = df['Open'] + df['variability'].shift(1)

    return {
        'k': max_k,
        'benefit': max_benefit,
        'target_price': df['target'].iloc[-1]
    }


def get_top_tickers(min_benefit: float = 1.3, top_n: int = 5) -> dict:
    """
    수익률 조건을 만족하는 상위 종목 선정

    Args:
        min_benefit: 최소 수익률 기준 (1.3 = 30% 수익)
        top_n: 선정할 종목 수

    Returns:
        dict: {ticker: target_price} 형태의 사전
    """
    tickers = pybithumb.get_tickers()
    results = []

    for ticker in tickers:
        try:
            for days in how_long:
                result = calculate_best_k_value(ticker, days)
                if result['benefit'] > min_benefit:
                    results.append({
                        'ticker': ticker,
                        'days': days,
                        'k': result['k'],
                        'benefit': result['benefit'],
                        'target_price': result['target_price']
                    })
        except:
            continue

    # 수익률 기준 정렬
    df_results = pd.DataFrame(results)
    df_results = df_results.sort_values('benefit', ascending=False).head(top_n)

    # {ticker: target_price} 형태로 반환
    ticker_targets = {}
    for _, row in df_results.iterrows():
        ticker_targets[row['ticker']] = row['target_price']

    return ticker_targets


# 사용 예시 (주석 처리)
# if __name__ == '__main__':
#     # 최적 k값 및 목표 종목 찾기
#     targets = get_top_tickers(min_benefit=1.3, top_n=5)
#     print("매수 대상 종목 및 목표가:")
#     for ticker, target in targets.items():
#         print(f"{ticker}: {target:,.0f}원")

