"""
Bollinger Band Breakout Strategy (Volatility Expansion)

아이디어:
- 변동성 확장 시 밴드 돌파를 추세 시그널로 활용
- 상단 밴드 돌파 → 매수, 하단 밴드 이탈 → 매도

파라미터 (v2.0):
- window: 밴드 계산 기간 (기본 20)
- num_std: 표준편차 배수 (기본 2.0)

필요 데이터 길이: window + 2
"""
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class BollingerBandBreakoutStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'window': 20,
        'num_std': 2.0,
    }

    PARAM_SCHEMA = {
        'window': {'type': int, 'min': 5, 'max': 200},
        'num_std': {'type': (int, float), 'min': 1.0, 'max': 4.0},
    }

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'num_std',
    }

    PARAM_DESCRIPTIONS = {
        'window': '밴드 계산 기간',
        'num_std': '표준편차 배수',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.window + 2

    def _bands(self, series: pd.Series):
        mid = series.rolling(window=self.window).mean()
        std = series.rolling(window=self.window).std(ddof=0)
        upper = mid + self.num_std * std
        lower = mid - self.num_std * std
        return mid, upper, lower

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        close = data_df['Close']
        mid, upper, lower = self._bands(close)
        # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Close'로 사용해야 함
        df = pd.DataFrame({'Close': close, 'mid': mid, 'upper': upper, 'lower': lower}).dropna()
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='밴드 계산 불가')

        c = df['Close'].iloc[-1]
        u = df['upper'].iloc[-1]
        l = df['lower'].iloc[-1]
        m = df['mid'].iloc[-1]

        # 매수: 상단 밴드 돌파
        if c > u:
            confidence = min((c - u) / max(u, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='볼린저 상단 돌파',
                metadata={'upper': float(u), 'mid': float(m), 'lower': float(l)}
            )

        # 매도: 하단 밴드 이탈
        if c < l:
            confidence = min((l - c) / max(l, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='볼린저 하단 이탈',
                metadata={'upper': float(u), 'mid': float(m), 'lower': float(l)}
            )

        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason='밴드 내 대기',
            metadata={'upper': float(u), 'mid': float(m), 'lower': float(l)}
        )


if __name__ == '__main__':
    dates = pd.date_range('2024-01-01', periods=120, freq='D')
    prices = np.cumsum(np.random.randn(120)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=120)
    }, index=dates)

    strat = BollingerBandBreakoutStrategy()
    print(strat.generate_signal(df))

