"""
SuperTrend Strategy

아이디어:
- ATR 기반 상단/하단 밴드를 계산해 추세를 따라감
- 종가가 하단선 위 → 상승 추세 (매수), 상단선 아래 → 하락 추세 (매도)

파라미터 (v2.0):
- atr_window: ATR 계산 기간 (기본 10)
- multiplier: ATR 배수 (기본 3.0)

필요 데이터 길이: atr_window + 3
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


def compute_atr(df: pd.DataFrame, window: int) -> pd.Series:
    high = df['High']
    low = df['Low']
    close = df['Close']
    prev_close = close.shift(1)
    tr = pd.DataFrame({
        'h_l': high - low,
        'h_pc': (high - prev_close).abs(),
        'l_pc': (low - prev_close).abs(),
    }).max(axis=1)
    return tr.rolling(window=window).mean()


class SuperTrendStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'atr_window': 10,
        'multiplier': 3.0,
    }

    PARAM_SCHEMA = {
        'atr_window': {'type': int, 'min': 5, 'max': 200},
        'multiplier': {'type': (int, float), 'min': 1.0, 'max': 10.0},
    }

    PARAM_MAP = {
        'param1': 'atr_window',
        'param2': 'multiplier',
    }

    PARAM_DESCRIPTIONS = {
        'atr_window': 'ATR 계산 기간',
        'multiplier': 'ATR 배수',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.atr_window + 3

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        atr = compute_atr(df, self.atr_window)
        mid_price = (df['High'] + df['Low']) / 2
        basic_upper = mid_price + self.multiplier * atr
        basic_lower = mid_price - self.multiplier * atr

        # SuperTrend 밴드 계산 (단순화 버전)
        upper = basic_upper.copy()
        lower = basic_lower.copy()
        for i in range(1, len(df)):
            upper.iat[i] = min(basic_upper.iat[i], upper.iat[i-1]) if df['Close'].iat[i-1] > upper.iat[i-1] else basic_upper.iat[i]
            lower.iat[i] = max(basic_lower.iat[i], lower.iat[i-1]) if df['Close'].iat[i-1] < lower.iat[i-1] else basic_lower.iat[i]

        df = df.assign(atr=atr, upper=upper, lower=lower)
        df.dropna(inplace=True)
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='SuperTrend 계산 불가')

        close = df['Close'].iloc[-1]
        upper_last = df['upper'].iloc[-1]
        lower_last = df['lower'].iloc[-1]

        # 상승 추세: 종가가 하단선보다 위
        if close > lower_last:
            confidence = min((close - lower_last) / max(df['atr'].iloc[-1], 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='상승 추세 (SuperTrend 하단선 지지)',
                metadata={'upper': float(upper_last), 'lower': float(lower_last), 'atr': float(df['atr'].iloc[-1])}
            )

        # 하락 추세: 종가가 상단선보다 아래
        if close < upper_last:
            confidence = min((upper_last - close) / max(df['atr'].iloc[-1], 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='하락 추세 (SuperTrend 상단선 저항)',
                metadata={'upper': float(upper_last), 'lower': float(lower_last), 'atr': float(df['atr'].iloc[-1])}
            )

        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason='추세 대기',
            metadata={'upper': float(upper_last), 'lower': float(lower_last), 'atr': float(df['atr'].iloc[-1])}
        )


if __name__ == '__main__':
    import numpy as np
    dates = pd.date_range('2024-01-01', periods=150, freq='D')
    prices = np.cumsum(np.random.randn(150)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=150)
    }, index=dates)

    strat = SuperTrendStrategy()
    print(strat.generate_signal(df))
