"""
Keltner Channel Breakout Strategy

아이디어:
- EMA 중심선과 ATR 기반 밴드를 사용한 추세 추종 / 돌파 전략
- 상단 밴드 돌파 시 매수, 하단 밴드 이탈 시 매도

파라미터 (v2.0):
- ema_window: 중심선 EMA 기간 (기본 20)
- atr_window: ATR 계산 기간 (기본 10)
- atr_mult: ATR 배수로 밴드 폭 설정 (기본 2.0)

필요 데이터 길이: max(ema_window, atr_window) + 2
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


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


class KeltnerChannelStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'ema_window': 20,
        'atr_window': 10,
        'atr_mult': 2.0,
    }

    PARAM_SCHEMA = {
        'ema_window': {'type': int, 'min': 5, 'max': 200},
        'atr_window': {'type': int, 'min': 5, 'max': 200},
        'atr_mult': {'type': (int, float), 'min': 0.5, 'max': 5.0},
    }

    PARAM_MAP = {
        'param1': 'ema_window',
        'param2': 'atr_window',
        'param3': 'atr_mult',
    }

    PARAM_DESCRIPTIONS = {
        'ema_window': 'EMA 중심선 기간',
        'atr_window': 'ATR 계산 기간',
        'atr_mult': 'ATR 배수 (밴드 폭)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return max(self.ema_window, self.atr_window) + 2

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        df['ema'] = ema(df['Close'], self.ema_window)
        df['atr'] = compute_atr(df, self.atr_window)
        df.dropna(inplace=True)
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='채널 계산 불가')

        close = df['Close'].iloc[-1]
        ema_last = df['ema'].iloc[-1]
        atr_last = df['atr'].iloc[-1]
        upper = ema_last + self.atr_mult * atr_last
        lower = ema_last - self.atr_mult * atr_last

        if close > upper:
            confidence = min((close - upper) / max(atr_last, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='상단 켈트너 밴드 돌파',
                metadata={'ema': float(ema_last), 'atr': float(atr_last), 'upper': float(upper), 'lower': float(lower)}
            )

        if close < lower:
            confidence = min((lower - close) / max(atr_last, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='하단 켈트너 밴드 이탈',
                metadata={'ema': float(ema_last), 'atr': float(atr_last), 'upper': float(upper), 'lower': float(lower)}
            )

        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason='밴드 내 대기',
            metadata={'ema': float(ema_last), 'atr': float(atr_last), 'upper': float(upper), 'lower': float(lower)}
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
    strat = KeltnerChannelStrategy()
    print(strat.generate_signal(df))
