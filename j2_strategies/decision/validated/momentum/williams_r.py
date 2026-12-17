"""
Williams %R Strategy

아이디어 (Larry Williams):
- 일정 기간의 최고가/최저가 대비 현재 종가의 위치를 -100~0 범위로 표시
- 과매도(-80 이하)에서 반등 시 매수
- 과매수(-20 이상)에서 하락 시 매도
- Stochastic Oscillator와 유사하나 스케일이 반대

파라미터 (v2.0):
- window: 계산 기간 (기본 14)
- oversold: 과매도 기준 (기본 -80)
- overbought: 과매수 기준 (기본 -20)

필요 데이터 길이: window + 2
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class WilliamsRStrategy(StrategyBase):
    """
    Williams %R 전략

    Larry Williams가 개발한 모멘텀 오실레이터.
    스토캐스틱과 유사하지만 역 스케일(-100 ~ 0)을 사용.
    """
    DEFAULT_PARAMS = {
        'window': 14,
        'oversold': -80,
        'overbought': -20,
    }

    PARAM_SCHEMA = {
        'window': {'type': int, 'min': 5, 'max': 100},
        'oversold': {'type': (int, float), 'min': -99, 'max': -50},
        'overbought': {'type': (int, float), 'min': -50, 'max': -1},
    }

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'oversold',
        'param3': 'overbought',
    }

    PARAM_DESCRIPTIONS = {
        'window': '계산 기간 (일반적으로 14)',
        'oversold': '과매도 기준 (일반적으로 -80)',
        'overbought': '과매수 기준 (일반적으로 -20)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.window + 2

    def validate_params(self):
        if self.oversold >= self.overbought:
            raise ValueError('oversold는 overbought보다 작아야 합니다')

    def _compute_williams_r(self, df: pd.DataFrame) -> pd.Series:
        """Williams %R 계산"""
        highest_high = df['High'].rolling(window=self.window).max()
        lowest_low = df['Low'].rolling(window=self.window).min()
        wr = -100 * (highest_high - df['Close']) / (highest_high - lowest_low + 1e-8)
        return wr

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        wr = self._compute_williams_r(df)
        wr.dropna(inplace=True)
        if wr.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='Williams %R 계산 불가')

        current_wr = wr.iloc[-1]
        prev_wr = wr.iloc[-2]

        # 과매도 탈출: 과매도 구간에서 상승 전환 (매수)
        if prev_wr <= self.oversold and current_wr > self.oversold:
            confidence = min(abs(self.oversold - prev_wr) / 20, 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason=f'Williams %R 과매도 탈출 ({prev_wr:.1f} → {current_wr:.1f})',
                metadata={'williams_r': float(current_wr), 'prev': float(prev_wr)}
            )

        # 과매수 이탈: 과매수 구간에서 하락 전환 (매도)
        if prev_wr >= self.overbought and current_wr < self.overbought:
            confidence = min(abs(prev_wr - self.overbought) / 20, 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason=f'Williams %R 과매수 이탈 ({prev_wr:.1f} → {current_wr:.1f})',
                metadata={'williams_r': float(current_wr), 'prev': float(prev_wr)}
            )

        # 현재 위치
        if current_wr <= self.oversold:
            status = '과매도'
        elif current_wr >= self.overbought:
            status = '과매수'
        else:
            status = '중립'

        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason=f'Williams %R {status} ({current_wr:.1f})',
            metadata={'williams_r': float(current_wr)}
        )


if __name__ == '__main__':
    import numpy as np
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    prices = np.cumsum(np.random.randn(100)) + 100
    df = pd.DataFrame({
        'Close': prices, 'Open': prices * 0.995,
        'High': prices * 1.01, 'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=100)
    }, index=dates)
    strat = WilliamsRStrategy()
    print(strat.generate_signal(df))

