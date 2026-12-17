"""
Mean Reversion with Fixed Profit Target (평균 회귀 + 고정 수익 전략 - 초기 버전)

전략 개요:
- 종가가 이동평균선 아래로 떨어지면 매수 (저점 포착)
- 매수가 대비 +2% 상승 시 매도 (고정 수익률 목표)
- 단순하지만 횡보장에서 효과적일 수 있는 전략

매수 조건:
- 전일: 종가 > 5일 이동평균선
- 당일: 종가 < 5일 이동평균선 (하향 돌파)
- → 평균 이하로 떨어진 시점을 저점으로 판단

매도 조건:
- 당일 고가가 매수가의 102% 도달 시
- → 고정 수익률 2% 달성

특징:
- 명확한 손익 구조 (고정 수익률)
- 빠른 청산으로 자금 회전율 높음
- 추세장에서는 비효율적일 수 있음

Note: 참고용 코드. validated/mean_reversion/ 에 개선된 버전 구현 가능
"""

import pandas as pd
import numpy as np
import random


def _resolve_fee_policy(broker=None, commission_rate=None, flat_fee=None, minimum_fee=None):
    """수수료 정책을 브로커 우선으로 해석한다."""
    if broker is not None:
        rules = {}
        if hasattr(broker, 'get_trading_rules') and callable(broker.get_trading_rules):
            try:
                rules = broker.get_trading_rules() or {}
            except Exception:
                rules = {}

        if commission_rate is None:
            commission_rate = rules.get('commission_rate', getattr(broker, 'commission_rate', None))
        if flat_fee is None:
            flat_fee = rules.get('flat_fee', getattr(broker, 'flat_fee', None))
        if minimum_fee is None:
            minimum_fee = rules.get('minimum_fee', getattr(broker, 'minimum_fee', None))

    if commission_rate is None:
        commission_rate = 0.0025
    if flat_fee is None:
        flat_fee = 0.0
    if minimum_fee is None:
        minimum_fee = 0.0

    return float(commission_rate), float(flat_fee), float(minimum_fee)


def _calc_fee(amount, commission_rate, flat_fee, minimum_fee):
    fee = amount * commission_rate + flat_fee
    return max(float(fee), float(minimum_fee))


def _calc_buy_gross_amount(cash, commission_rate, flat_fee, minimum_fee):
    """보유 현금으로 가능한 최대 매수 총액(gross)을 계산한다."""
    cash = float(cash)
    if cash <= 0:
        return 0.0

    # fee = gross*rate + flat(>= min_fee) 조건에서 cash = gross + fee를 만족하는 gross를 이분탐색으로 찾는다.
    left, right = 0.0, cash
    for _ in range(50):
        mid = (left + right) / 2.0
        need_cash = mid + _calc_fee(mid, commission_rate, flat_fee, minimum_fee)
        if need_cash <= cash:
            left = mid
        else:
            right = mid
    return left


def simulate_mean_reversion_strategy(
    df: pd.DataFrame,
    window: int = 5,
    profit_target: float = 1.02,
    broker=None,
    commission_rate: float = None,
    flat_fee: float = None,
    minimum_fee: float = None,
) -> dict:
    """
    평균 회귀 + 고정 수익 전략 시뮬레이션

    Args:
        df: OHLCV 데이터프레임 (columns: Open, High, Low, Close, Volume)
        window: 이동평균 기간 (기본 5일)
        profit_target: 목표 수익률 (1.02 = 2%)
        broker: 수수료 정책을 읽을 브로커 객체 (선택)
        commission_rate: 비율 수수료 (예: 0.0025 = 0.25%)
        flat_fee: 건당 고정 수수료
        minimum_fee: 최소 수수료

    Returns:
        dict: 시뮬레이션 결과
    """
    df = df.copy()
    # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 맞춰야 함 (구버전 소문자 입력 호환)
    df.rename(columns={c: c.capitalize() for c in df.columns if c.lower() in ('open', 'high', 'low', 'close', 'volume')}, inplace=True)

    # 이동평균선 계산
    ma_column = f'{window}unit'
    df[ma_column] = df['Close'].rolling(window=window).mean()

    # 이동평균선 위/아래 판단
    df['over_ma'] = np.where(df['Close'] > df[ma_column], 1, 0)

    # 수수료 정책 해석 (브로커 > 직접 인자 > 기본값)
    commission_rate, flat_fee, minimum_fee = _resolve_fee_policy(
        broker=broker,
        commission_rate=commission_rate,
        flat_fee=flat_fee,
        minimum_fee=minimum_fee,
    )

    # 시뮬레이션 변수
    initial_capital = 1000000  # 초기 자본 100만원
    cash = initial_capital
    position = 0  # 보유 코인 수
    purchase_price = 0  # 매수가
    is_holding = False

    trades = []  # 거래 기록
    pre_over_ma = 0  # 이전 상태

    for i in range(len(df)):
        current_over_ma = df['over_ma'].iloc[i]

        # 매수 신호: 이동평균선 하향 돌파 (1 -> 0)
        if pre_over_ma > current_over_ma and not is_holding and cash > 0:
            # 실제 체결가는 종가~고가 사이 (랜덤)
            buy_price = random.uniform(df['Close'].iloc[i], df['High'].iloc[i])

            # 전액 매수
            gross_buy_amount = _calc_buy_gross_amount(cash, commission_rate, flat_fee, minimum_fee)
            buy_fee = _calc_fee(gross_buy_amount, commission_rate, flat_fee, minimum_fee)
            position = gross_buy_amount / buy_price if buy_price > 0 else 0.0
            purchase_price = buy_price
            cash = max(0.0, cash - gross_buy_amount - buy_fee)
            is_holding = True

            trades.append({
                'type': 'buy',
                'date': df.index[i],
                'price': buy_price,
                'position': position
            })

        # 매도 조건: 목표가 도달 (매수가의 102%)
        if is_holding and df['High'].iloc[i] >= purchase_price * profit_target:
            sell_price = purchase_price * profit_target
            entry_cost = purchase_price * position + _calc_fee(
                purchase_price * position,
                commission_rate,
                flat_fee,
                minimum_fee,
            )

            # 전량 매도
            gross_sell_amount = position * sell_price
            sell_fee = _calc_fee(gross_sell_amount, commission_rate, flat_fee, minimum_fee)
            cash = gross_sell_amount - sell_fee
            position = 0
            is_holding = False

            profit = cash - entry_cost

            trades.append({
                'type': 'sell',
                'date': df.index[i],
                'price': sell_price,
                'cash': cash,
                'profit': profit
            })

        pre_over_ma = current_over_ma

    # 최종 평가
    if is_holding:
        gross_liquidation = position * df['Close'].iloc[-1]
        liquidation_fee = _calc_fee(gross_liquidation, commission_rate, flat_fee, minimum_fee)
        final_value = gross_liquidation - liquidation_fee
    else:
        final_value = cash

    total_return = (final_value - initial_capital) / initial_capital * 100

    # 승률 계산
    winning_trades = [t for t in trades if t['type'] == 'sell' and t.get('profit', 0) > 0]
    total_sell_trades = [t for t in trades if t['type'] == 'sell']
    win_rate = len(winning_trades) / len(total_sell_trades) * 100 if total_sell_trades else 0

    return {
        'final_value': final_value,
        'total_return': total_return,
        'num_trades': len(trades),
        'num_buy': len([t for t in trades if t['type'] == 'buy']),
        'num_sell': len(total_sell_trades),
        'win_rate': win_rate,
        'trades': trades
    }


def optimize_profit_target(
    df: pd.DataFrame,
    window: int = 5,
    targets: list = [1.01, 1.02, 1.03, 1.05],
    broker=None,
    commission_rate: float = None,
    flat_fee: float = None,
    minimum_fee: float = None,
) -> dict:
    """
    최적 수익 목표 찾기

    Args:
        df: OHLCV 데이터프레임
        window: 이동평균 기간
        targets: 테스트할 수익률 리스트
        broker: 수수료 정책을 읽을 브로커 객체 (선택)
        commission_rate: 비율 수수료 (선택)
        flat_fee: 건당 고정 수수료 (선택)
        minimum_fee: 최소 수수료 (선택)

    Returns:
        dict: 각 목표별 결과
    """
    results = {}

    for target in targets:
        try:
            result = simulate_mean_reversion_strategy(
                df=df,
                window=window,
                profit_target=target,
                broker=broker,
                commission_rate=commission_rate,
                flat_fee=flat_fee,
                minimum_fee=minimum_fee,
            )
            results[target] = result
        except Exception as e:
            print(f"목표 수익률 {target} 테스트 실패: {e}")
            continue

    # 총 수익률 기준 정렬
    sorted_results = sorted(
        results.items(),
        key=lambda x: x[1]['total_return'],
        reverse=True
    )

    return {
        'best_target': sorted_results[0][0] if sorted_results else None,
        'all_results': dict(sorted_results)
    }


# 사용 예시 (주석 처리)
# if __name__ == '__main__':
#     import pybithumb
#
#     # 비트코인 데이터 가져오기
#     df = pybithumb.get_candlestick('BTC')
#     df = df[-100:]  # 최근 100일
#
#     # 전략 시뮬레이션
#     result = simulate_mean_reversion_strategy(df, window=5, profit_target=1.02)
#     print(f"최종 자산: {result['final_value']:,.0f}원")
#     print(f"수익률: {result['total_return']:.2f}%")
#     print(f"거래 횟수: {result['num_trades']}회")
#     print(f"승률: {result['win_rate']:.1f}%")
#
#     # 최적 목표 수익률 찾기
#     best = optimize_profit_target(df)
#     print(f"\n최적 목표 수익률: {best['best_target']:.2%}")

