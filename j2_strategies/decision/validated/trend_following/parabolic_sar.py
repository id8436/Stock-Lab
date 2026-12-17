"""
Parabolic SAR Strategy

아이디어 (J. Welles Wilder Jr.):
- 가격 차트 위/아래에 점(SAR)을 그려 추세 방향과 전환점을 포착
- SAR이 가격 아래 → 상승 추세 (매수)
- SAR이 가격 위 → 하락 추세 (매도)
- 가속 인자(AF)가 추세 진행 시 점진적으로 증가

파라미터 (v2.0):
- af_start: 가속 인자 초기값 (기본 0.02)
- af_step: 가속 인자 증가폭 (기본 0.02)
- af_max: 가속 인자 최대값 (기본 0.2)

필요 데이터 길이: 10
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class ParabolicSARStrategy(StrategyBase):
    """
    Parabolic SAR (Stop and Reverse) 전략

    Wilder가 개발한 추세 추종 / 전환점 탐지 지표.
    """
    DEFAULT_PARAMS = {
        'af_start': 0.02,
        'af_step': 0.02,
        'af_max': 0.2,
    }

    PARAM_SCHEMA = {
        'af_start': {'type': (int, float), 'min': 0.005, 'max': 0.1},
        'af_step': {'type': (int, float), 'min': 0.005, 'max': 0.1},
        'af_max': {'type': (int, float), 'min': 0.05, 'max': 0.5},
    }

    PARAM_MAP = {
        'param1': 'af_start',
        'param2': 'af_step',
        'param3': 'af_max',
    }

    PARAM_DESCRIPTIONS = {
        'af_start': '가속 인자 초기값 (일반적으로 0.02)',
        'af_step': '가속 인자 증가폭 (일반적으로 0.02)',
        'af_max': '가속 인자 최대값 (일반적으로 0.2)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return 10

    def _compute_sar(self, df: pd.DataFrame):
        """Parabolic SAR 계산"""
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        n = len(df)

        sar = [0.0] * n
        trend = [0] * n  # 1=up, -1=down
        af = self.af_start
        ep = 0.0  # extreme point

        # 초기화: 처음 2개 캔들로 추세 판단
        if close[1] > close[0]:
            trend[1] = 1
            sar[1] = low[0]
            ep = high[1]
        else:
            trend[1] = -1
            sar[1] = high[0]
            ep = low[1]

        for i in range(2, n):
            prev_sar = sar[i - 1]
            prev_trend = trend[i - 1]

            # SAR 계산
            new_sar = prev_sar + af * (ep - prev_sar)

            if prev_trend == 1:
                # 상승 추세: SAR은 이전 2개 low보다 낮아야 함
                new_sar = min(new_sar, low[i - 1], low[i - 2] if i >= 2 else low[i - 1])

                if low[i] < new_sar:
                    # 추세 전환: 상승 → 하락
                    trend[i] = -1
                    sar[i] = ep
                    ep = low[i]
                    af = self.af_start
                else:
                    trend[i] = 1
                    sar[i] = new_sar
                    if high[i] > ep:
                        ep = high[i]
                        af = min(af + self.af_step, self.af_max)
            else:
                # 하락 추세: SAR은 이전 2개 high보다 높아야 함
                new_sar = max(new_sar, high[i - 1], high[i - 2] if i >= 2 else high[i - 1])

                if high[i] > new_sar:
                    # 추세 전환: 하락 → 상승
                    trend[i] = 1
                    sar[i] = ep
                    ep = high[i]
                    af = self.af_start
                else:
                    trend[i] = -1
                    sar[i] = new_sar
                    if low[i] < ep:
                        ep = low[i]
                        af = min(af + self.af_step, self.af_max)

        return pd.Series(sar, index=df.index), pd.Series(trend, index=df.index)

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        sar, trend = self._compute_sar(df)

        close = df['Close'].iloc[-1]
        sar_last = sar.iloc[-1]
        trend_last = trend.iloc[-1]
        trend_prev = trend.iloc[-2]

        # 추세 전환: 하락 → 상승 (매수)
        if trend_last == 1 and trend_prev == -1:
            distance = abs(close - sar_last) / max(close, 1e-8)
            confidence = min(distance * 20, 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='Parabolic SAR 상향 전환 (매수)',
                metadata={'sar': float(sar_last), 'trend': 'up'}
            )

        # 추세 전환: 상승 → 하락 (매도)
        if trend_last == -1 and trend_prev == 1:
            distance = abs(close - sar_last) / max(close, 1e-8)
            confidence = min(distance * 20, 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='Parabolic SAR 하향 전환 (매도)',
                metadata={'sar': float(sar_last), 'trend': 'down'}
            )

        trend_str = '상승' if trend_last == 1 else '하락'
        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason=f'{trend_str} 추세 유지 (SAR: {sar_last:.2f})',
            metadata={'sar': float(sar_last), 'trend': trend_str}
        )


if __name__ == '__main__':
    import numpy as np
    dates = pd.date_range('2024-01-01', periods=150, freq='D')
    prices = np.cumsum(np.random.randn(150)) + 100
    df = pd.DataFrame({
        'Close': prices, 'Open': prices * 0.995,
        'High': prices * 1.01, 'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=150)
    }, index=dates)
    strat = ParabolicSARStrategy()
    print(strat.generate_signal(df))

